import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class InitTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name).resolve()
        self.home = self.directory / "home"
        self.home.mkdir()
        self.repository = self.directory / "dotfiles"
        self.repository.mkdir()
        (self.repository / "nvim").mkdir()
        (self.repository / "mise").mkdir()
        (self.repository / "mise/config.toml").write_text("[tools]\n")
        (self.repository / "shell-init").mkdir()
        shutil.copy2(
            ROOT / "shell-init/.zshrc.template",
            self.repository / "shell-init/.zshrc.template",
        )
        shutil.copytree(ROOT / "shell-init/banners", self.repository / "shell-init/banners")
        self.release = self.directory / "os-release"
        self.release.write_text('ID="ubuntu"\n')
        script = (
            (ROOT / "init.sh").read_text()
            .replace("/etc/os-release", str(self.release))
            .replace(":/opt/homebrew/bin:/usr/local/bin", "")
        )
        self.script = self.repository / "init.sh"
        self.script.write_text(script)
        self.bin = self.directory / "bin"
        self.bin.mkdir()
        self.log = self.directory / "commands"
        dispatcher = f"""#!{sys.executable}
import os
from pathlib import Path
import sys
name = Path(sys.argv[0]).name
args = sys.argv[1:]
if name == "uname":
    print(os.environ["TEST_OS"] if args == ["-s"] else "arm64")
    sys.exit(0)
with open(os.environ["TEST_LOG"], "a") as log:
    log.write(name + " " + " ".join(args) + "\\n")
if name == "mise" and args[:1] == ["where"]:
    print(os.environ["TEST_NVIM"])
elif name == "git" and args[:1] == ["clone"]:
    if args[-1].endswith("/themes/spaceship-prompt") and os.environ.get("FAIL_SPACESHIP"):
        sys.exit(1)
    Path(args[-1]).mkdir(parents=True)
elif name == "curl":
    if args[-1] == "https://mise.run" and os.environ.get("TEST_MISE_BINARY"):
        print('mkdir -p "$HOME/.local/bin"')
        print('cp "$TEST_MISE_BINARY" "$HOME/.local/bin/mise"')
    else:
        sys.exit(73)
elif name == "mise" and args == ["install"] and os.environ.get("FAIL_INSTALL"):
    sys.exit(42)
elif name in ("sudo", "brew") and args[-1:] == ["screenfetch"] and os.environ.get("FAIL_SCREENFETCH"):
    sys.exit(1)
"""
        for name in ("uname", "brew", "sudo", "mise", "git", "curl", "nvim", "fd"):
            executable = self.bin / name
            executable.write_text(dispatcher)
            executable.chmod(0o755)
        self.neovim = self.directory / "neovim"
        (self.neovim / "bin").mkdir(parents=True)
        shutil.copy2(self.bin / "nvim", self.neovim / "bin/nvim")
        self.environment = {
            **os.environ,
            "HOME": str(self.home),
            "PATH": f"{self.bin}:/usr/bin:/bin",
            "XDG_CONFIG_HOME": str(self.home / ".config"),
            "ZDOTDIR": str(self.home),
            "ZSH_CUSTOM": str(self.home / ".oh-my-zsh/custom"),
            "TEST_OS": "Darwin",
            "TEST_LOG": str(self.log),
            "TEST_NVIM": str(self.neovim),
            "TEST_MISE_BINARY": str(self.bin / "mise"),
        }

    def launch(self, *arguments, input=None):
        return subprocess.run(
            ["/bin/bash", str(self.script), *arguments],
            cwd=self.directory,
            env=self.environment,
            input=input,
            text=True,
            capture_output=True,
            timeout=20,
        )

    def commands(self):
        return self.log.read_text() if self.log.exists() else ""

    @unittest.skipIf(os.geteuid() == 0, "The initializer intentionally rejects root.")
    def test_banner_directory_is_linked_and_installation_is_idempotent(self):
        (self.home / ".oh-my-zsh").mkdir()
        self.environment["XDG_CONFIG_HOME"] = str(self.home / "custom-config")
        for _ in range(2):
            result = self.launch(input="n\n")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                (self.home / "custom-config/dotfiles/banners").resolve(),
                self.repository / "shell-init/banners",
            )

    @unittest.skipIf(os.geteuid() == 0, "The initializer intentionally rejects root.")
    def test_unavailable_screenfetch_does_not_stop_initialization(self):
        (self.home / ".oh-my-zsh").mkdir()
        self.environment["FAIL_SCREENFETCH"] = "1"
        result = self.launch(input="n\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Screenfetch is unavailable", result.stderr)
        self.assertIn("Initialization complete with skipped steps", result.stdout)

    def test_dry_run_detects_both_platforms_without_changes(self):
        for operating_system in ("Darwin", "Linux"):
            with self.subTest(operating_system=operating_system):
                self.environment["TEST_OS"] = operating_system
                result = self.launch("--dry-run")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("Preview complete", result.stdout)
                self.assertEqual(self.commands(), "")
                self.assertEqual(list(self.home.iterdir()), [])
                expected = "brew install" if operating_system == "Darwin" else "apt-get"
                self.assertIn(expected, result.stdout)
                self.assertIn("direnv", result.stdout)
                self.assertIn("https://mise.run", result.stdout)
                self.assertNotIn("brew install mise", result.stdout)
                self.assertIn(str(self.repository / "shell-init/.zshrc.template"), result.stdout)
                self.assertIn("brew install screenfetch" if operating_system == "Darwin"
                              else "sudo apt-get install -y screenfetch", result.stdout)

    def test_debian_is_supported_but_unsupported_distributions_are_rejected(self):
        self.environment["TEST_OS"] = "Linux"
        self.release.write_text("ID=debian\n")
        self.assertEqual(self.launch("--dry-run").returncode, 0)
        self.release.write_text("ID=fedora\n")
        result = self.launch("--dry-run")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Unsupported Linux distribution", result.stderr)
        self.assertEqual(self.commands(), "")

    def test_pop_os_uses_apt(self):
        self.environment["TEST_OS"] = "Linux"
        self.release.write_text('ID=pop\nID_LIKE="ubuntu debian"\n')
        result = self.launch("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Detected: pop", result.stdout)
        self.assertIn("sudo apt-get install -y screenfetch", result.stdout)
        self.assertIn("https://github.com/spaceship-prompt/spaceship-prompt.git", result.stdout)

    @unittest.skipIf(os.geteuid() == 0, "The initializer intentionally rejects root.")
    def test_unavailable_spaceship_does_not_stop_initialization(self):
        self.environment["TEST_OS"] = "Linux"
        self.environment["FAIL_SPACESHIP"] = "1"
        (self.home / ".oh-my-zsh").mkdir()
        result = self.launch(input="n\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Spaceship is unavailable", result.stderr)
        self.assertIn("Initialization complete with skipped steps", result.stdout)

    @unittest.skipIf(os.geteuid() == 0, "The initializer intentionally rejects root.")
    def test_changed_generated_zshrc_requires_confirmation_to_regenerate(self):
        (self.home / ".oh-my-zsh").mkdir()
        generated = self.repository / ".zshrc"
        generated.write_text("# existing custom configuration\n")
        result = self.launch(input="n\nn\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(generated.read_text(), "# existing custom configuration\n")
        result = self.launch(input="y\nn\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(generated.read_text(), (self.repository / "shell-init/.zshrc.template").read_text())
        self.assertEqual(
            next(self.repository.glob(".zshrc.backup.*")).joinpath(".zshrc").read_text(),
            "# existing custom configuration\n",
        )

    def test_rpm_distributions_use_available_package_manager_in_dry_run(self):
        self.environment["TEST_OS"] = "Linux"
        for distribution, manager, command in (
            ("fedora", "dnf", "sudo dnf install -y git curl zsh ripgrep fd-find"),
            ("opensuse-tumbleweed", "zypper", "sudo zypper --non-interactive install git curl zsh ripgrep fd"),
            ("custom", "dnf", "sudo dnf install -y git curl zsh ripgrep fd-find"),
        ):
            with self.subTest(distribution=distribution):
                self.release.write_text(f"ID={distribution}\n")
                executable = self.bin / manager
                shutil.copy2(self.bin / "uname", executable)
                try:
                    result = self.launch("--dry-run")
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn(command, result.stdout)
                    self.assertIn(
                        "sudo dnf install -y screenfetch" if manager == "dnf"
                        else "sudo zypper --non-interactive install screenfetch",
                        result.stdout,
                    )
                    self.assertIn("mise install neovim@latest", result.stdout)
                    self.assertNotIn("apt-get", result.stdout)
                    self.assertNotIn("fdfind", result.stdout)
                    self.assertEqual(self.commands(), "")
                    self.assertEqual(list(self.home.iterdir()), [])
                finally:
                    executable.unlink()

    @unittest.skipIf(os.geteuid() == 0, "The initializer intentionally rejects root.")
    def test_rpm_initialization_uses_detected_package_manager(self):
        self.environment["TEST_OS"] = "Linux"
        (self.home / ".oh-my-zsh").mkdir()
        for manager in ("dnf", "zypper"):
            with self.subTest(manager=manager):
                self.release.write_text("ID=custom-rpm\n")
                executable = self.bin / manager
                shutil.copy2(self.bin / "uname", executable)
                try:
                    self.log.write_text("")
                    result = self.launch()
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn(f"sudo {manager} ", self.commands())
                    self.assertIn("mise install neovim@latest", self.commands())
                    self.assertIn("--headless +Lazy! sync +qa", self.commands())
                finally:
                    executable.unlink()

    def test_alpine_dry_run_uses_apk_and_distribution_neovim(self):
        self.environment["TEST_OS"] = "Linux"
        self.release.write_text("ID=alpine\n")
        (self.bin / "fd").unlink()
        result = self.launch("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("sudo apk add git curl zsh ripgrep fd build-base unzip direnv neovim", result.stdout)
        self.assertNotIn("apt-get", result.stdout)
        self.assertNotIn("fdfind", result.stdout)
        self.assertNotIn("mise install neovim@latest", result.stdout)
        self.assertEqual(self.commands(), "")
        self.assertEqual(list(self.home.iterdir()), [])

    @unittest.skipIf(os.geteuid() == 0, "The initializer intentionally rejects root.")
    def test_alpine_initialization_uses_apk_and_neovim(self):
        self.environment["TEST_OS"] = "Linux"
        self.release.write_text("ID=alpine\n")
        (self.home / ".oh-my-zsh").mkdir()
        result = self.launch()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("sudo apk add git curl zsh ripgrep fd build-base unzip direnv neovim", self.commands())
        self.assertIn("nvim --headless +Lazy! sync +qa", self.commands())
        self.assertNotIn("mise install neovim@latest", self.commands())

    def test_unsupported_os_and_bad_arguments_do_not_install(self):
        self.environment["TEST_OS"] = "FreeBSD"
        self.assertNotEqual(self.launch("--dry-run").returncode, 0)
        self.assertEqual(self.launch("--help").returncode, 0)
        self.assertNotEqual(self.launch("--unknown").returncode, 0)
        self.assertNotEqual(self.launch("--dry-run", "extra").returncode, 0)
        self.assertEqual(self.commands(), "")

    def test_existing_configuration_is_preserved_before_installation(self):
        existing = self.home / ".config/nvim"
        existing.mkdir(parents=True)
        (existing / "init.lua").write_text("-- keep me\n")
        result = self.launch("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"Would prompt to back up and replace {existing}", result.stdout)
        self.assertEqual((existing / "init.lua").read_text(), "-- keep me\n")
        self.assertEqual(self.commands(), "")

    @unittest.skipIf(os.geteuid() == 0, "The initializer intentionally rejects root.")
    def test_conflicts_require_confirmation_and_preserve_backups(self):
        (self.home / ".oh-my-zsh").mkdir()
        nvim = self.home / ".config/nvim"
        nvim.mkdir(parents=True)
        (nvim / "init.lua").write_text("-- keep me\n")
        mise = self.home / ".config/mise/config.toml"
        mise.parent.mkdir()
        mise.write_text("old config\n")
        zshrc = self.home / ".zshrc"
        zshrc.symlink_to(self.home / "missing")
        test_link = self.home / ".zshrc-test"
        test_link.write_text("old test\n")
        (self.repository / ".zshrc").mkdir()

        result = self.launch(input="y\ny\ny\ny\ny\ny\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(nvim.resolve(), self.repository / "nvim")
        self.assertEqual(mise.resolve(), self.repository / "mise/config.toml")
        self.assertEqual(zshrc.resolve(), self.repository / ".zshrc")
        self.assertEqual(next(nvim.parent.glob("nvim.backup.*")).joinpath("nvim/init.lua").read_text(), "-- keep me\n")
        self.assertEqual(next(mise.parent.glob("config.toml.backup.*")).joinpath("config.toml").read_text(), "old config\n")
        backups = list(self.home.glob(".zshrc.backup.*"))
        self.assertEqual(len(backups), 2)
        self.assertTrue(any((backup / ".zshrc").is_symlink() for backup in backups))
        self.assertEqual(next(self.home.glob(".zshrc-test.backup.*")).joinpath(".zshrc-test").read_text(), "old test\n")
        self.assertTrue(next(self.repository.glob(".zshrc.backup.*")).joinpath(".zshrc").is_dir())

    @unittest.skipIf(os.geteuid() == 0, "The initializer intentionally rejects root.")
    def test_refusing_neovim_replacement_preserves_it_and_continues(self):
        (self.home / ".oh-my-zsh").mkdir()
        nvim = self.home / ".config/nvim"
        nvim.mkdir(parents=True)
        (nvim / "init.lua").write_text("-- keep me\n")
        result = self.launch(input="n\nn\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((nvim / "init.lua").read_text(), "-- keep me\n")
        self.assertTrue((self.home / ".config/mise/config.toml").is_symlink())
        self.assertIn("mise install", self.commands())
        self.assertNotIn("--headless", self.commands())
        self.assertIn("Initialization complete with skipped steps", result.stdout)

    @unittest.skipIf(os.geteuid() == 0, "The initializer intentionally rejects root.")
    def test_refusing_mise_and_test_link_preserves_them_and_continues(self):
        (self.home / ".oh-my-zsh").mkdir()
        mise = self.home / ".config/mise/config.toml"
        mise.parent.mkdir(parents=True)
        mise.write_text("old config\n")
        test_link = self.home / ".zshrc-test"
        test_link.write_text("keep test\n")
        result = self.launch(input="n\nn\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(mise.read_text(), "old config\n")
        self.assertEqual(test_link.read_text(), "keep test\n")
        self.assertNotIn("mise trust", self.commands())
        self.assertNotIn("mise install", self.commands())
        self.assertIn("--headless +Lazy! sync +qa", self.commands())
        self.assertFalse((self.home / ".zshrc").is_symlink())
        self.assertIn("Initialization complete with skipped steps", result.stdout)

    @unittest.skipIf(os.geteuid() == 0, "The initializer intentionally rejects root.")
    def test_refusing_invalid_zsh_configurations_preserves_them(self):
        (self.home / ".oh-my-zsh").mkdir()
        zshrc = self.home / ".zshrc"
        zshrc.symlink_to(self.home / "missing")
        (self.repository / ".zshrc").mkdir()
        result = self.launch(input="n\nn\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(zshrc.is_symlink())
        self.assertFalse((self.home / "missing").exists())
        self.assertTrue((self.repository / ".zshrc").is_dir())
        self.assertFalse((self.home / ".zshrc-test").exists())
        self.assertIn("--headless +Lazy! sync +qa", self.commands())
        self.assertIn("Initialization complete with skipped steps", result.stdout)

    @unittest.skipIf(os.geteuid() == 0, "The initializer intentionally rejects root.")
    def test_zshrc_template_is_copied_to_zdotdir_without_duplicate_activation(self):
        (self.home / ".oh-my-zsh").mkdir()
        destination = self.home / "zsh"
        self.environment["ZDOTDIR"] = str(destination)
        result = self.launch()
        self.assertEqual(result.returncode, 0, result.stderr)
        config = (destination / ".zshrc").read_text()
        self.assertTrue(config.startswith((ROOT / "shell-init/.zshrc.template").read_text()))
        self.assertEqual(config.count('eval "$(mise activate zsh)"'), 1)
        self.assertFalse((self.home / ".zshrc").exists())
        self.assertEqual(self.launch().returncode, 0)
        self.assertEqual((destination / ".zshrc").read_text(), config)

    @unittest.skipIf(os.geteuid() == 0, "The initializer intentionally rejects root.")
    def test_zshrc_test_link_is_promoted_only_after_confirmation(self):
        (self.home / ".oh-my-zsh").mkdir()
        zdotdir = self.home / "zsh"
        self.environment["ZDOTDIR"] = str(zdotdir)
        result = self.launch(input="n\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        test_link = self.home / ".zshrc-test"
        zshrc = self.home / ".zshrc"
        dotfiles_zshrc = self.repository / ".zshrc"
        self.assertTrue(test_link.is_symlink())
        self.assertEqual(test_link.resolve(), dotfiles_zshrc)
        self.assertTrue((zdotdir / ".zshrc").is_file())

        result = self.launch(input="y\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(test_link.exists())
        self.assertTrue(zshrc.is_symlink())
        self.assertEqual(zshrc.resolve(), dotfiles_zshrc)
        self.assertTrue((zdotdir / ".zshrc").is_file())

    @unittest.skipIf(os.geteuid() == 0, "The initializer intentionally rejects root.")
    def test_existing_zshrc_is_not_replaced(self):
        (self.home / ".oh-my-zsh").mkdir()
        zshrc = self.home / ".zshrc"
        zshrc.write_text("# existing settings\nalias hello='echo hello'\n")
        result = self.launch()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(zshrc.read_text().startswith("# existing settings\nalias hello='echo hello'\n"))
        self.assertNotIn("plugins=(git)", zshrc.read_text())

    def test_broken_zshrc_symlink_is_previewed_without_writing(self):
        (self.home / ".zshrc").symlink_to(self.home / "missing")
        result = self.launch("--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Would prompt to back up and replace", result.stdout)
        self.assertFalse((self.home / "missing").exists())
        self.assertEqual(self.commands(), "")

    @unittest.skipIf(os.geteuid() == 0, "The initializer intentionally rejects root.")
    def test_full_run_and_rerun_preserve_configs_and_skip_plugin_reclones(self):
        (self.home / ".oh-my-zsh").mkdir()
        for operating_system in ("Darwin", "Linux"):
            with self.subTest(operating_system=operating_system):
                self.environment["TEST_OS"] = operating_system
                result = self.launch()
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(
                    (self.home / ".config/nvim").resolve(),
                    self.repository / "nvim",
                )
                self.assertEqual(
                    (self.home / ".config/mise/config.toml").resolve(),
                    self.repository / "mise/config.toml",
                )
                before = (self.home / ".zshrc").read_text()
                self.log.write_text("")
                result = self.launch()
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual((self.home / ".zshrc").read_text(), before)
                self.assertNotIn("git clone", self.commands())
                self.assertIn("--headless +Lazy! sync +qa", self.commands())

    @unittest.skipIf(os.geteuid() == 0, "The initializer intentionally rejects root.")
    def test_macos_installs_standalone_mise_and_reuses_it_on_rerun(self):
        (self.home / ".oh-my-zsh").mkdir()
        result = self.launch()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.home / ".local/bin/mise").is_file())
        self.assertIn("curl -fsSL https://mise.run", self.commands())
        self.assertIn("brew install neovim", self.commands())
        self.assertNotIn("brew install mise", self.commands())
        self.log.write_text("")
        self.assertEqual(self.launch().returncode, 0)
        self.assertNotIn("https://mise.run", self.commands())

    @unittest.skipIf(os.geteuid() == 0, "The initializer intentionally rejects root.")
    def test_mise_download_failure_stops_initialization(self):
        self.environment.pop("TEST_MISE_BINARY")
        result = self.launch()
        self.assertEqual(result.returncode, 73)
        self.assertNotIn("git clone", self.commands())
        self.assertNotIn("Initialization complete", result.stdout)

    @unittest.skipIf(os.geteuid() == 0, "The initializer intentionally rejects root.")
    def test_installer_download_failure_does_not_report_success(self):
        result = self.launch()
        self.assertEqual(result.returncode, 73)
        self.assertNotIn("git clone", self.commands())
        self.assertNotIn("Initialization complete", result.stdout)

    @unittest.skipIf(os.geteuid() == 0, "The initializer intentionally rejects root.")
    def test_install_failure_stops_before_neovim_bootstrap(self):
        (self.home / ".oh-my-zsh").mkdir()
        self.environment["FAIL_INSTALL"] = "1"
        result = self.launch()
        self.assertEqual(result.returncode, 42)
        self.assertNotIn("--headless", self.commands())
        self.assertNotIn("Initialization complete", result.stdout)


if __name__ == "__main__":
    unittest.main()
