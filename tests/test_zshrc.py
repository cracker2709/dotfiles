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
            template.write_text(
                TEMPLATE.read_text()
                .replace("/opt/homebrew/bin/brew", f"{home}/missing-brew")
                .replace("/usr/local/bin/brew", f"{home}/missing-brew")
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
                            env={"HOME": home, "PATH": "/usr/bin:/bin", "TERM": "dumb"},
                            text=True, capture_output=True, timeout=20,
                        )
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertEqual(",ad8888ba," in result.stdout, interactive and platform == "darwin")
                        self.assertEqual("88888888888" in result.stdout, interactive and platform == "linux-gnu")
                        if interactive and platform != "freebsd":
                            color = "\033[1;36m" if platform == "darwin" else "\033[1;32m"
                            self.assertTrue(result.stdout.startswith(color))
                            self.assertTrue(result.stdout.endswith("\033[0m"))
                        else:
                            self.assertEqual(result.stdout, "")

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
                "bat", "kubectl", "kubecolor", "terraform",
                "terraform-compliance", "jirac", "brew",
            ):
                executable = directory / tool
                executable.write_text("#!/bin/sh\nexit 0\n")
                executable.chmod(0o755)
            result = subprocess.run(
                [
                    shutil.which("zsh"), "-f", "-c",
                    'source "$1" || exit; '
                    '[[ "$aliases[cat]" == bat && "$aliases[k]" == kubectl '
                    '&& "$aliases[kubectl]" == kubecolor '
                    '&& "$aliases[t]" == terraform '
                    '&& "$aliases[tc]" == terraform-compliance '
                    '&& "$aliases[jl]" == "jirac issue list" '
                    '&& "$aliases[jw]" == "jirac tui" '
                    '&& "$aliases[jt]" == *"assignee = currentUser()"* '
                    '&& "$aliases[bu]" == "brew update && brew upgrade" ]]',
                    "zsh", str(template),
                ],
                cwd=home,
                env={"HOME": home, "PATH": f"{home}:/usr/bin:/bin", "TERM": "dumb"},
                text=True,
                capture_output=True,
                timeout=20,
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
            result = subprocess.run(
                [
                    shutil.which("zsh"), "-f", "-c",
                    'OSTYPE=darwin; source "$1" || exit; '
                    '[[ "$SPACESHIP_LOADED" == 1 && "$FNOX_LOADED" == 1 ]] || exit 1; '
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
                ("linux-gnu", '[[ -z "$BREW_LOADED" && "${path[(Ie)$HOME/share/google-cloud-sdk/bin]}" == 0 && "$aliases[cat]" == batcat ]]'),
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
