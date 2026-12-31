from pathlib import Path
import os
import pty
import re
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
                        output = re.sub(r"\x1b\[[0-9;]*m", "", result.stdout)
                        self.assertEqual("macOS" in result.stdout, interactive and platform == "darwin")
                        self.assertEqual("Linux" in result.stdout, interactive and platform == "linux-gnu")
                        if interactive and platform != "freebsd":
                            color = "\033[1;36m" if platform == "darwin" else "\033[1;32m"
                            self.assertTrue(result.stdout.startswith(color))
                            for label in ("User: ", "OS: ", "Date: ", "Uptime: ", "CPU: ", "RAM: ", "Disk (/): "):
                                self.assertIn(f"\033[33m{label}", result.stdout)
                            columns = [next(line.index(label) for line in output.splitlines() if label in line)
                                       for label in ("User: ", "OS: ", "Date: ", "Uptime: ", "CPU: ", "RAM: ", "Disk (/): ")]
                            self.assertEqual(len(set(columns)), 1)
                            self.assertGreater(columns[0], 0)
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
                ("ID=alpine\n", "alpine", "34"),
                ('ID="debian"\n', "debian", "31"),
                ("ID='ubuntu'\n", "ubuntu", "38;5;208"),
                ('ID=pop\nID_LIKE="ubuntu debian"\n', "pop", "38;5;51"),
                ("ID=fedora\n", "fedora", "34"),
                ("ID=rhel\n", "rhel", "31"),
                ("ID=opensuse-tumbleweed\n", "opensuse", "32"),
                ("ID=opensuse-leap\n", "opensuse", "32"),
                ("ID=rocky\n", "rocky", "31"),
                ("ID=almalinux\n", "almalinux", "31"),
                ("ID=gentoo\n", "gentoo", "35"),
                ("ID=linuxmint\n", "linuxmint", "32"),
                ("ID=elementary\n", "elemenrtary", "36"),
                ("ID=other\n", "linux", "32"),
                ("NAME=unknown\n", "linux", "32"),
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
                    contents = (TEMPLATE.parent / "banners" / f"{banner}.txt").read_text()
                    if contents.startswith("print -P "):
                        contents = "\n".join(contents.splitlines()[2:-1]) + "\n"
                    output = re.sub(r"\x1b\[[0-9;]*m", "", result.stdout)
                    for actual, expected in zip(output.splitlines(), contents.splitlines()):
                        self.assertTrue(actual.startswith(expected))
                    self.assertNotIn("cat << 'EOF'", result.stdout)
                    self.assertIn("\033[33mUser: ", result.stdout)

    def test_missing_banner_does_not_break_interactive_shell(self):
        with tempfile.TemporaryDirectory() as home:
            result = subprocess.run(
                [shutil.which("zsh"), "-f", "-i", "-c",
                 'OSTYPE=linux-gnu; source "$1"; print ready', "zsh", str(TEMPLATE)],
                env={"HOME": home, "PATH": "/usr/bin:/bin", "TERM": "dumb"},
                text=True, capture_output=True, timeout=20,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("OS: Linux", result.stdout)
            self.assertTrue(result.stdout.endswith("ready\n"))

    def test_narrow_terminal_stacks_information_below_logo(self):
        with tempfile.TemporaryDirectory() as home:
            directory = Path(home)
            banners = directory / ".config/dotfiles/banners"
            banners.mkdir(parents=True)
            (banners / "macos.txt").write_text("LOGO\n")
            template = directory / ".zshrc"
            template.write_text(
                TEMPLATE.read_text()
                .replace("/opt/homebrew/bin/brew", f"{home}/missing-brew")
                .replace("/usr/local/bin/brew", f"{home}/missing-brew")
            )
            master, slave = pty.openpty()
            try:
                result = subprocess.run(
                    [shutil.which("zsh"), "-f", "-i", "-c",
                     'COLUMNS=20; OSTYPE=darwin; source "$1"', "zsh", str(template)],
                    stdin=subprocess.DEVNULL, stdout=slave, stderr=subprocess.PIPE,
                    env={"HOME": home, "PATH": "/usr/bin:/bin", "TERM": "dumb"},
                    timeout=20,
                )
                output = os.read(master, 16384).decode().replace("\r\n", "\n")
            finally:
                os.close(master)
                os.close(slave)
            self.assertEqual(result.returncode, 0, result.stderr)
            output = re.sub(r"\x1b\[[0-9;]*m", "", output)
            self.assertIn("LOGO\n\nUser: ", output)

    def test_information_is_right_aligned_and_vertically_centered(self):
        with tempfile.TemporaryDirectory() as home:
            directory = Path(home)
            banners = directory / ".config/dotfiles/banners"
            banners.mkdir(parents=True)
            template = directory / ".zshrc"
            template.write_text(
                TEMPLATE.read_text()
                .replace("/opt/homebrew/bin/brew", f"{home}/missing-brew")
                .replace("/usr/local/bin/brew", f"{home}/missing-brew")
            )
            for logo_height in (3, 11):
                with self.subTest(logo_height=logo_height):
                    (banners / "macos.txt").write_text("LOGO\n" * logo_height)
                    result = subprocess.run(
                        [shutil.which("zsh"), "-f", "-i", "-c",
                         'COLUMNS=120; OSTYPE=darwin; source "$1"', "zsh", str(template)],
                        env={"HOME": home, "PATH": "/usr/bin:/bin", "TERM": "dumb"},
                        text=True, capture_output=True, timeout=20,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    output = re.sub(r"\x1b\[[0-9;]*m", "", result.stdout).splitlines()
                    logo_rows = [i for i, line in enumerate(output) if line.startswith("LOGO")]
                    info_labels = ("User: ", "OS: ", "Date: ", "Uptime: ", "CPU: ", "RAM: ", "Disk (/): ")
                    info_rows = [next(i for i, line in enumerate(output) if label in line)
                                 for label in info_labels]
                    self.assertEqual(len(logo_rows), logo_height)
                    self.assertLessEqual(abs((logo_rows[0] + logo_rows[-1]) -
                                             (info_rows[0] + info_rows[-1])), 1)
                    starts = [output[row].index(label) for row, label in zip(info_rows, info_labels)]
                    self.assertEqual(len(set(starts)), 1)
                    self.assertEqual(max(len(output[row]) for row in info_rows), 120)

    def test_linux_information_stays_right_of_banner(self):
        with tempfile.TemporaryDirectory() as home:
            directory = Path(home)
            banners = directory / ".config/dotfiles/banners"
            banners.mkdir(parents=True)
            (banners / "linux.txt").write_text(("L" * 62 + "\n") * 7)
            template = directory / ".zshrc"
            template.write_text(TEMPLATE.read_text())
            master, slave = pty.openpty()
            try:
                result = subprocess.run(
                    [shutil.which("zsh"), "-f", "-i", "-c",
                     'COLUMNS=120; OSTYPE=linux-gnu; source "$1"', "zsh", str(template)],
                    stdin=subprocess.DEVNULL, stdout=slave, stderr=subprocess.PIPE,
                    env={"HOME": home, "PATH": "/usr/bin:/bin", "TERM": "dumb"},
                    timeout=20,
                )
                output = os.read(master, 16384).decode().replace("\r\n", "\n")
            finally:
                os.close(master)
                os.close(slave)
            self.assertEqual(result.returncode, 0, result.stderr)
            output = re.sub(r"\x1b\[[0-9;]*m", "", output).splitlines()
            info_lines = [line for line in output if any(
                label in line for label in ("User: ", "OS: ", "Date: ", "Uptime: ",
                                             "CPU: ", "RAM: ", "Disk (/): ")
            )]
            self.assertEqual(len(info_lines), 7)
            labels = ("User: ", "OS: ", "Date: ", "Uptime: ", "CPU: ", "RAM: ", "Disk (/): ")
            starts = [line.index(label) for line, label in zip(info_lines, labels)]
            self.assertEqual(len(set(starts)), 1)
            self.assertTrue(all(line[:start].strip() for line, start in zip(info_lines, starts)))
            self.assertEqual(max(map(len, info_lines)), 120)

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

    def test_bundled_banner_takes_priority_over_screenfetch_and_its_cache(self):
        with tempfile.TemporaryDirectory() as home:
            directory = Path(home)
            (directory / ".config/dotfiles").mkdir(parents=True)
            (directory / ".config/dotfiles/banners").symlink_to(TEMPLATE.parent / "banners")
            executable = directory / "screenfetch"
            calls = directory / "calls"
            cache = directory / ".cache/dotfiles/screenfetch-macos"
            cache.parent.mkdir(parents=True)
            cache.write_text("stale screenfetch logo\n")
            template = directory / ".zshrc"
            template.write_text(
                TEMPLATE.read_text()
                .replace("/opt/homebrew/bin/brew", f"{home}/missing-brew")
                .replace("/usr/local/bin/brew", f"{home}/missing-brew")
            )
            executable.write_text(f'#!/bin/sh\necho called >> "{calls}"\n')
            executable.chmod(0o755)
            result = subprocess.run(
                [shutil.which("zsh"), "-f", "-i", "-c",
                 'OSTYPE=darwin; source "$1"', "zsh", str(template)],
                env={"HOME": home, "PATH": f"{home}:/usr/bin:/bin", "TERM": "dumb"},
                text=True, capture_output=True, timeout=20,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            output = re.sub(r"\x1b\[[0-9;]*m", "", result.stdout)
            for actual, expected in zip(output.splitlines(), (TEMPLATE.parent / "banners/macos.txt").read_text().splitlines()):
                self.assertTrue(actual.startswith(expected))
            self.assertNotIn("stale screenfetch logo", result.stdout)
            self.assertFalse(calls.exists())
            for label in ("OS: macOS", "Date: ", "Uptime: ", "CPU: ", "RAM: "):
                self.assertIn(label, output)

    def test_linux_displays_current_system_information(self):
        with tempfile.TemporaryDirectory() as home:
            directory = Path(home)
            (directory / "os-release").write_text('ID=ubuntu\nPRETTY_NAME="Ubuntu Test"\n')
            (directory / "cpuinfo").write_text("model name\t: Test CPU\n")
            (directory / "uptime").write_text("90061.50 0.00\n")
            (directory / "meminfo").write_text("MemTotal: 8388608 kB\nMemAvailable: 3145728 kB\n")
            template = directory / ".zshrc"
            template.write_text(
                TEMPLATE.read_text()
                .replace("/etc/os-release", str(directory / "os-release"))
                .replace("/proc/cpuinfo", str(directory / "cpuinfo"))
                .replace("/proc/uptime", str(directory / "uptime"))
                .replace("/proc/meminfo", str(directory / "meminfo"))
            )
            result = subprocess.run(
                [shutil.which("zsh"), "-f", "-i", "-c",
                 'OSTYPE=linux-gnu; source "$1"', "zsh", str(template)],
                env={"HOME": home, "PATH": "/usr/bin:/bin", "TERM": "dumb"},
                text=True, capture_output=True, timeout=20,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            output = re.sub(r"\x1b\[[0-9;]*m", "", result.stdout)
            self.assertIn("OS: Ubuntu Test\n", output)
            self.assertIn("Uptime: 1d 1h 1m\n", output)
            self.assertIn("CPU: Test CPU\n", output)
            self.assertIn("RAM: 5.0 / 8.0 GiB\n", output)

    def test_wrapped_banner_is_displayed_without_executing_shell_commands(self):
        with tempfile.TemporaryDirectory() as home:
            directory = Path(home)
            banners = directory / ".config/dotfiles/banners"
            banners.mkdir(parents=True)
            (banners / "macos.txt").write_text(
                'print -P "%F{cyan}"\n'
                "cat << 'EOF'\n"
                '$(touch "$HOME/executed")\n'
                "EOF\n"
            )
            template = directory / ".zshrc"
            template.write_text(
                TEMPLATE.read_text()
                .replace("/opt/homebrew/bin/brew", f"{home}/missing-brew")
                .replace("/usr/local/bin/brew", f"{home}/missing-brew")
            )
            result = subprocess.run(
                [shutil.which("zsh"), "-f", "-i", "-c",
                 'OSTYPE=darwin; source "$1"', "zsh", str(template)],
                env={"HOME": home, "PATH": "/usr/bin:/bin", "TERM": "dumb"},
                text=True, capture_output=True, timeout=20,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('$(touch "$HOME/executed")', result.stdout)
            self.assertFalse((directory / "executed").exists())

    def test_root_disk_usage_and_unavailable_disk(self):
        with tempfile.TemporaryDirectory() as home:
            directory = Path(home)
            template = directory / ".zshrc"
            template.write_text(
                TEMPLATE.read_text()
                .replace("/opt/homebrew/bin/brew", f"{home}/missing-brew")
                .replace("/usr/local/bin/brew", f"{home}/missing-brew")
            )
            df = directory / "df"
            for content, expected in (
                ("Filesystem 1024-blocks Used Available Capacity Mounted\\n"
                 "/dev/disk 8388608 3145728 5242880 38% /\\n",
                 "3.0 / 8.0 GiB used (5.0 GiB available)"),
                ("", "Unknown"),
            ):
                with self.subTest(expected=expected):
                    df.write_text(f"#!/bin/sh\n[ \"$*\" = '-Pk /' ] || exit 1\nprintf '{content}'\n")
                    df.chmod(0o755)
                    result = subprocess.run(
                        [shutil.which("zsh"), "-f", "-i", "-c",
                         'OSTYPE=linux-gnu; source "$1"; print ready', "zsh", str(template)],
                        env={"HOME": home, "PATH": f"{home}:/usr/bin:/bin", "TERM": "dumb"},
                        text=True, capture_output=True, timeout=20,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn(f"Disk (/): {expected}\033[0m\nready\n", result.stdout)
                    self.assertIn("\033[33mUser: ", result.stdout)

    def test_macos_memory_usage_and_unavailable_statistics(self):
        with tempfile.TemporaryDirectory() as home:
            directory = Path(home)
            template = directory / ".zshrc"
            template.write_text(
                TEMPLATE.read_text()
                .replace("/opt/homebrew/bin/brew", f"{home}/missing-brew")
                .replace("/usr/local/bin/brew", f"{home}/missing-brew")
            )
            vm_stat = directory / "vm_stat"
            for statistics, expected in (
                ("Mach Virtual Memory Statistics: (page size of 4096 bytes)\\n"
                 "Pages active: 262144.\\nPages wired down: 131072.\\n"
                 "Pages occupied by compressor: 65536.\\n", "1.8 GiB used"),
                ("unavailable\\n", "Unknown"),
            ):
                with self.subTest(expected=expected):
                    vm_stat.write_text(f"#!/bin/sh\nprintf '{statistics}'\n")
                    vm_stat.chmod(0o755)
                    result = subprocess.run(
                        [shutil.which("zsh"), "-f", "-i", "-c",
                         'OSTYPE=darwin; source "$1"', "zsh", str(template)],
                        env={"HOME": home, "PATH": f"{home}:/usr/bin:/bin", "TERM": "dumb"},
                        text=True, capture_output=True, timeout=20,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn(f"RAM: {expected}\033[0m\n", result.stdout)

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
