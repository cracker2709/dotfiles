from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


TEMPLATE = Path(__file__).resolve().parents[1] / "shell-init/.zshrc.template"


@unittest.skipUnless(shutil.which("zsh"), "Zsh is required.")
class ZshrcTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
