from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


TEMPLATE = Path(__file__).resolve().parents[1] / "shell-init/.zshrc.template"


@unittest.skipUnless(shutil.which("zsh"), "Zsh is required.")
class ZshrcTests(unittest.TestCase):
    def test_banner_matches_platform_in_interactive_shells(self):
        with tempfile.TemporaryDirectory() as home:
            template = Path(home) / ".zshrc"
            (Path(home) / "cat").symlink_to("/bin/cat")
            (Path(home) / "custom-config/dotfiles").mkdir(parents=True)
            (Path(home) / "custom-config/dotfiles/banners").symlink_to(TEMPLATE.parent / "banners")
            template.write_text(
                TEMPLATE.read_text()
                .replace("/opt/homebrew/bin/brew", f"{home}/missing-brew")
                .replace("/usr/local/bin/brew", f"{home}/missing-brew")
                .replace("/etc/os-release", f"{home}/missing-os-release")
            )
            for platform in ("darwin", "linux-gnu", "freebsd"):
                for interactive in (False, True):
                    with self.subTest(platform=platform, interactive=interactive):
                        arguments = [shutil.which("zsh"), "-f"]
                        if interactive:
                            arguments.append("-i")
                        result = subprocess.run(
                            arguments + ["-c", f'OSTYPE={platform}; source "$1"', "zsh", str(template)],
                            cwd=home,
                            env={"HOME": home, "PATH": home, "TERM": "dumb",
                                 "XDG_CONFIG_HOME": f"{home}/custom-config"},
                            text=True, capture_output=True, timeout=20,
                        )
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertEqual(",ad8888ba," in result.stdout, interactive and platform == "darwin")
                        self.assertEqual("88888888888" in result.stdout, interactive and platform == "linux-gnu")
                        if interactive and platform != "freebsd":
                            color = "\033[1;36m" if platform == "darwin" else "\033[1;32m"
                            self.assertTrue(result.stdout.startswith(color))
                            self.assertIn("\033[0m\nOS: ", result.stdout)
                            self.assertIn("\nDate: ", result.stdout)
                            self.assertIn("\nUptime: ", result.stdout)
                            self.assertIn("\nCPU: ", result.stdout)
                        else:
                            self.assertEqual(result.stdout, "")

    def test_linux_banner_uses_os_release(self):
        with tempfile.TemporaryDirectory() as home:
            directory = Path(home)
            (directory / "cat").symlink_to("/bin/cat")
            (directory / ".config/dotfiles").mkdir(parents=True)
            (directory / ".config/dotfiles/banners").symlink_to(TEMPLATE.parent / "banners")
            release = directory / "os-release"
            template = directory / ".zshrc"
            template.write_text(TEMPLATE.read_text().replace("/etc/os-release", str(release)))
            for manager in ("apt", "apk"):
                executable = directory / manager
                executable.write_text("#!/bin/sh\nexit 0\n")
                executable.chmod(0o755)
            for os_release, banner, color in (
                ("ID=alpine\n", "   db     88        888888ba", "34"),
                ('ID="debian"\n', "888888ba   88888888  888888ba", "31"),
                ("ID='ubuntu'\n", "88    88  888888ba   88    88", "38;5;208"),
                ('ID=pop\nID_LIKE="ubuntu debian"\n', "888888ba     ,ad8888ba,", "33"),
                ("ID=fedora\n", "888888 888888 88888ba", "34"),
                ("ID=rhel\n", "88888ba  88  88 888888 88", "31"),
                ("ID=opensuse-tumbleweed\n", ",ad88ba,  88888ba  888888 88b  88", "32"),
                ("ID=opensuse-leap\n", ",ad88ba,  88888ba  888888 88b  88", "32"),
                ("ID=rocky\n", "88888ba   ,ad88ba,   ,ad888", "32"),
                ("ID=almalinux\n", "db   88     8b    d8   db", "34"),
                ("ID=other\n", "88888888888", "32"),
                ("NAME=unknown\n", "88888888888", "32"),
            ):
                with self.subTest(os_release=os_release):
                    release.write_text(os_release)
                    result = subprocess.run(
                        [shutil.which("zsh"), "-f", "-i", "-c",
                         'OSTYPE=linux-gnu; source "$1"', "zsh", str(template)],
                        cwd=home, env={"HOME": home, "PATH": home, "TERM": "dumb"},
                        text=True, capture_output=True, timeout=20,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertTrue(result.stdout.startswith(f"\033[1;{color}m"))
                    self.assertIn(banner, result.stdout)
                    self.assertIn("\033[0m\nOS: ", result.stdout)

    def test_missing_banner_does_not_break_interactive_shell(self):
        with tempfile.TemporaryDirectory() as home:
            result = subprocess.run(
                [shutil.which("zsh"), "-f", "-i", "-c",
                 'OSTYPE=linux-gnu; source "$1"; print ready', "zsh", str(TEMPLATE)],
                env={"HOME": home, "PATH": "/usr/bin:/bin", "TERM": "dumb"},
                text=True, capture_output=True, timeout=20,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("OS: Linux\n", result.stdout)
            self.assertTrue(result.stdout.endswith("ready\n"))

    def test_linux_spaceship_and_default_theme_fallback(self):
        with tempfile.TemporaryDirectory() as home:
            directory = Path(home)
            ohmyzsh = directory / ".oh-my-zsh"
            (ohmyzsh / "themes").mkdir(parents=True)
            (ohmyzsh / "oh-my-zsh.sh").write_text('source "$ZSH/themes/$ZSH_THEME.zsh-theme"\n')
            (ohmyzsh / "themes/robbyrussell.zsh-theme").write_text("PROMPT=default\n")
            spaceship = ohmyzsh / "custom/themes/spaceship-prompt/spaceship.zsh"
            spaceship.parent.mkdir(parents=True)
            for content, expected in ((None, "default"), ("PROMPT=spaceship\n", "spaceship"),
                                      ("PROMPT=broken\nreturn 1\n", "default")):
                with self.subTest(expected=expected, content=content):
                    if content is not None:
                        spaceship.write_text(content)
                    result = subprocess.run(
                        [shutil.which("zsh"), "-f", "-c",
                         'OSTYPE=linux-gnu; source "$1"; print -r -- "$PROMPT"', "zsh", str(TEMPLATE)],
                        env={"HOME": home, "PATH": "/usr/bin:/bin", "TERM": "dumb"},
                        text=True, capture_output=True, timeout=20,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stdout.strip(), expected)

    def test_personal_aliases_are_only_enabled_on_macos(self):
        with tempfile.TemporaryDirectory() as home:
            template = Path(home) / ".zshrc"
            template.write_text(
                TEMPLATE.read_text()
                .replace("/opt/homebrew/bin/brew", f"{home}/missing-brew")
                .replace("/usr/local/bin/brew", f"{home}/missing-brew")
            )
            for platform in ("darwin", "linux-gnu"):
                with self.subTest(platform=platform):
                    result = subprocess.run(
                        [shutil.which("zsh"), "-f", "-c",
                         f'OSTYPE={platform}; source "$1"; '
                         'print -r -- "$aliases[sso]" "$aliases[prodvault]" '
                         '"$aliases[cloud]" "$aliases[persogit]" "$aliases[workgit]"',
                         "zsh", str(template)],
                        env={"HOME": home, "PATH": "/usr/bin:/bin", "TERM": "dumb"},
                        text=True, capture_output=True, timeout=20,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    if platform == "darwin":
                        self.assertEqual(result.stdout.strip(), (
                            "~/scripts/aws-sso.sh ~/.local/bin/vaultprod ~/.local/bin/cloud.zsh "
                            "cp ~/.gitconfig_perso ~/.gitconfig && ssh-add -D  && ssh-add --apple-use-keychain ~/.ssh/id_ed25519_perso "
                            "cp ~/.gitconfig_work ~/.gitconfig && ssh-add -D  && ssh-add --apple-use-keychain ~/.ssh/id_ed25519"
                        ))
                    else:
                        self.assertEqual(result.stdout.strip(), (
                            "cp ~/.gitconfig_perso ~/.gitconfig cp ~/.gitconfig_work ~/.gitconfig"
                        ))

    def test_screenfetch_logo_is_cached_and_failure_uses_bundled_banner(self):
        with tempfile.TemporaryDirectory() as home:
            directory = Path(home)
            (directory / ".config/dotfiles").mkdir(parents=True)
            executable = directory / "screenfetch"
            calls = directory / "calls"
            cache = directory / ".cache/dotfiles/screenfetch-macos"
            template = directory / ".zshrc"
            template.write_text(
                TEMPLATE.read_text()
                .replace("/opt/homebrew/bin/brew", f"{home}/missing-brew")
                .replace("/usr/local/bin/brew", f"{home}/missing-brew")
            )
            for exit_code in (0, 1):
                with self.subTest(exit_code=exit_code):
                    cache.unlink(missing_ok=True)
                    calls.unlink(missing_ok=True)
                    if exit_code:
                        (directory / ".config/dotfiles/banners").symlink_to(TEMPLATE.parent / "banners")
                    executable.write_text(
                        '#!/bin/sh\n[ "$*" = "-L -N" ] || exit 2\n'
                        f'echo called >> "{calls}"\n'
                        f'[ {exit_code} -eq 0 ] && echo "screenfetch logo"\nexit {exit_code}\n'
                    )
                    executable.chmod(0o755)
                    for _ in range(2):
                        result = subprocess.run(
                            [shutil.which("zsh"), "-f", "-i", "-c",
                             'OSTYPE=darwin; source "$1"', "zsh", str(template)],
                            env={"HOME": home, "PATH": f"{home}:/usr/bin:/bin", "TERM": "dumb"},
                            text=True, capture_output=True, timeout=20,
                        )
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertIn("screenfetch logo" if exit_code == 0 else ",ad8888ba,", result.stdout)
                        self.assertIn("OS: macOS\nDate: ", result.stdout)
                        self.assertIn("\nUptime: ", result.stdout)
                        self.assertIn("\nCPU: ", result.stdout)
                    self.assertEqual(calls.read_text().count("called"), 1 if exit_code == 0 else 2)
                    self.assertEqual(cache.exists(), exit_code == 0)

    def test_linux_displays_current_system_information(self):
        with tempfile.TemporaryDirectory() as home:
            directory = Path(home)
            (directory / "os-release").write_text('ID=ubuntu\nPRETTY_NAME="Ubuntu Test"\n')
            (directory / "cpuinfo").write_text("model name\t: Test CPU\n")
            (directory / "uptime").write_text("90061.50 0.00\n")
            template = directory / ".zshrc"
            template.write_text(
                TEMPLATE.read_text()
                .replace("/etc/os-release", str(directory / "os-release"))
                .replace("/proc/cpuinfo", str(directory / "cpuinfo"))
                .replace("/proc/uptime", str(directory / "uptime"))
            )
            result = subprocess.run(
                [shutil.which("zsh"), "-f", "-i", "-c",
                 'OSTYPE=linux-gnu; source "$1"', "zsh", str(template)],
                env={"HOME": home, "PATH": "/usr/bin:/bin", "TERM": "dumb"},
                text=True, capture_output=True, timeout=20,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("OS: Ubuntu Test\n", result.stdout)
            self.assertIn("Uptime: 1d 1h 1m\n", result.stdout)
            self.assertIn("CPU: Test CPU\n", result.stdout)

    def test_template_loads_without_optional_tools_and_deduplicates_path(self):
        with tempfile.TemporaryDirectory() as home:
            template = Path(home) / ".zshrc"
            template.write_text(
                TEMPLATE.read_text()
                .replace("/opt/homebrew/bin/brew", f"{home}/brew")
                .replace("/usr/local/bin/brew", f"{home}/brew")
            )
            result = subprocess.run(
                [
                    shutil.which("zsh"),
                    "-f",
                    "-c",
                    'source "$1" || exit; source "$1" || exit; '
                    '[[ "$path[1]" == "$HOME/.local/bin" ]] || exit 1; '
                    '[[ ${#path} == ${#${(u)path}} ]] || exit 1; '
                    '(( ! $+aliases[t] && ! $+aliases[jt] && ! $+aliases[bu] ))',
                    "zsh",
                    str(template),
                ],
                cwd=home,
                env={"HOME": home, "PATH": "/usr/bin:/bin", "TERM": "dumb"},
                text=True,
                capture_output=True,
                timeout=20,
            )
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_aliases_are_enabled_when_tools_are_available(self):
        with tempfile.TemporaryDirectory() as home:
            directory = Path(home)
            template = directory / ".zshrc"
            template.write_text(
                TEMPLATE.read_text()
                .replace("/opt/homebrew/bin/brew", f"{home}/missing-brew")
                .replace("/usr/local/bin/brew", f"{home}/missing-brew")
            )
            for tool in (
                "apt", "bat", "kubectl", "kubecolor", "terraform",
                "terraform-compliance", "jirac", "brew",
            ):
                executable = directory / tool
                executable.write_text("#!/bin/sh\nexit 0\n")
                executable.chmod(0o755)
            result = subprocess.run(
                [
                    shutil.which("zsh"), "-f", "-c",
                    'OSTYPE=linux-gnu; source "$1" || exit; '
                    '[[ "$aliases[cat]" == bat && "$aliases[k]" == kubectl '
                    '&& "$aliases[kubectl]" == kubecolor '
                    '&& "$aliases[t]" == terraform '
                    '&& "$aliases[tc]" == terraform-compliance '
                    '&& "$aliases[sso]" == "~/scripts/aws-sso.sh" '
                    '&& "$aliases[prodvault]" == "~/.local/bin/vaultprod" '
                    '&& "$aliases[persogit]" == "cp ~/.gitconfig_perso ~/.gitconfig" '
                    '&& "$aliases[workgit]" == "cp ~/.gitconfig_work ~/.gitconfig" '
                    '&& "$aliases[cloud]" == "~/.local/bin/cloud.zsh" '
                    '&& "$aliases[jl]" == "jirac issue list" '
                    '&& "$aliases[jw]" == "jirac tui" '
                    '&& "$aliases[jt]" == *"assignee = currentUser()"* '
                    '&& "$aliases[bu]" == "brew update && brew upgrade -y" '
                    '&& "$aliases[upd]" == "sudo apt update && sudo apt upgrade -y" ]]',
                    "zsh", str(template),
                ],
                cwd=home,
                env={"HOME": home, "PATH": f"{home}:/usr/bin:/bin", "TERM": "dumb"},
                text=True,
                capture_output=True,
                timeout=20,
            )
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_linux_update_aliases(self):
        for manager, expected in (
            ("apk", "sudo apk update && sudo apk upgrade"),
            ("dnf", "sudo dnf upgrade --refresh -y"),
            ("zypper", "sudo zypper --non-interactive refresh && sudo zypper --non-interactive update"),
        ):
            with self.subTest(manager=manager), tempfile.TemporaryDirectory() as home:
                executable = Path(home) / manager
                executable.write_text("#!/bin/sh\nexit 0\n")
                executable.chmod(0o755)
                result = subprocess.run(
                    [
                        shutil.which("zsh"), "-f", "-c",
                        'OSTYPE=linux-gnu; source "$1" || exit; [[ "$aliases[upd]" == "$2" ]]',
                        "zsh", str(TEMPLATE), expected,
                    ],
                    cwd=home,
                    env={"HOME": home, "PATH": home, "TERM": "dumb"},
                    text=True, capture_output=True, timeout=20,
                )
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_optional_integrations_follow_existing_zshrc(self):
        with tempfile.TemporaryDirectory() as home:
            directory = Path(home)
            template = directory / ".zshrc"
            template.write_text(
                TEMPLATE.read_text()
                .replace("/opt/homebrew/bin/brew", f"{home}/missing-brew")
                .replace("/usr/local/bin/brew", f"{home}/missing-brew")
            )
            spaceship = directory / "opt/spaceship/spaceship.zsh"
            spaceship.parent.mkdir(parents=True)
            spaceship.write_text("export SPACESHIP_LOADED=1\n")
            fnox = directory / "fnox"
            fnox.write_text("#!/bin/sh\nprintf 'export FNOX_LOADED=1\\n'\n")
            fnox.chmod(0o755)
            certbot = directory / "certbot"
            certbot.write_text("#!/bin/sh\nprintf '%s\\n' \"$@\"\n")
            certbot.chmod(0o755)
            jirac = directory / "jirac"
            jirac.write_text("#!/bin/sh\nexit 0\n")
            jirac.chmod(0o755)
            security = directory / "security"
            security.write_text("#!/bin/sh\nprintf 'test-certificate\\n'\n")
            security.chmod(0o755)
            secrets = directory / ".config/secrets.env"
            secrets.parent.mkdir()
            secrets.write_text("export SECRETS_ENV_LOADED=1\n")
            result = subprocess.run(
                [
                    shutil.which("zsh"), "-f", "-c",
                    'OSTYPE=darwin; source "$1" || exit; '
                    '[[ "$SPACESHIP_LOADED" == 1 && "$FNOX_LOADED" == 1 ]] || exit 1; '
                    '[[ "$UV_SYSTEM_CERTS" == 1 && "$SECRETS_ENV_LOADED" == 1 '
                    '&& "$SSL_CERT_FILE" == "$HOME/.mac-ca-roots.pem" ]] || exit 1; '
                    '[[ "$(command cat "$SSL_CERT_FILE")" == $\'test-certificate\\ntest-certificate\' ]] || exit 1; '
                    '[[ "$aliases[jt]" == *"status != Done AND status != Discarded"* ]] || exit 1; '
                    'certbot renew',
                    "zsh", str(template),
                ],
                cwd=home,
                env={
                    "HOME": home, "HOMEBREW_PREFIX": home,
                    "PATH": f"{home}:/usr/bin:/bin", "TERM": "dumb",
                },
                text=True,
                capture_output=True,
                timeout=20,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                result.stdout.splitlines(),
                [
                    "--config-dir", f"{home}/.letsencrypt/config",
                    "--work-dir", f"{home}/.letsencrypt/work",
                    "--logs-dir", f"{home}/.letsencrypt/logs", "renew",
                ],
            )

    def test_platform_specific_paths_and_debian_batcat(self):
        with tempfile.TemporaryDirectory() as home:
            directory = Path(home)
            template = directory / ".zshrc"
            template.write_text(
                TEMPLATE.read_text()
                .replace("/opt/homebrew/bin/brew", f"{home}/brew")
                .replace("/usr/local/bin/brew", f"{home}/brew")
            )
            brew = directory / "brew"
            brew.write_text("#!/bin/sh\nprintf 'export BREW_LOADED=1\\n'\n")
            brew.chmod(0o755)
            batcat = directory / "batcat"
            batcat.write_text("#!/bin/sh\nexit 0\n")
            batcat.chmod(0o755)
            cloud_bin = directory / "share/google-cloud-sdk/bin"
            cloud_bin.mkdir(parents=True)
            for platform, checks in (
                ("darwin", '[[ "$BREW_LOADED" == 1 && "${path[(Ie)$HOME/share/google-cloud-sdk/bin]}" != 0 && -z "$aliases[cat]" ]]'),
                ("linux-gnu",
                 '[[ -z "$BREW_LOADED" && "${path[(Ie)$HOME/share/google-cloud-sdk/bin]}" == 0 '
                 '&& "$aliases[cat]" == batcat && "$UV_SYSTEM_CERTS" == 1 ]] && '
                 '[[ -z "$SSL_CERT_FILE" || "$SSL_CERT_FILE" == /etc/ssl/certs/ca-certificates.crt '
                 '|| "$SSL_CERT_FILE" == /etc/pki/tls/certs/ca-bundle.crt '
                 '|| "$SSL_CERT_FILE" == /etc/ssl/cert.pem ]]'),
            ):
                with self.subTest(platform=platform):
                    result = subprocess.run(
                        [shutil.which("zsh"), "-f", "-c",
                         f'OSTYPE={platform}; source "$1" || exit; {checks}',
                         "zsh", str(template)],
                        cwd=home,
                        env={"HOME": home, "HOMEBREW_PREFIX": home,
                             "PATH": f"{home}:/usr/bin:/bin", "TERM": "dumb"},
                        text=True, capture_output=True, timeout=20,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
