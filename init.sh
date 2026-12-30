#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
DRY_RUN=false

usage() {
    printf 'Usage: bash %s [--dry-run | --help]\n' "$ROOT/init.sh"
}

fail() {
    printf 'Error: %s\n' "$*" >&2
    exit 1
}

case "${1:-}" in
    "") ;;
    --dry-run) DRY_RUN=true ;;
    --help|-h) usage; exit 0 ;;
    *) usage >&2; exit 1 ;;
esac
[[ $# -le 1 ]] || { usage >&2; exit 1; }

run() {
    printf '+'
    printf ' %q' "$@"
    printf '\n'
    if [[ "$DRY_RUN" == false ]]; then
        "$@"
    fi
}

case "$(uname -s)" in
    Darwin) PLATFORM=macos ;;
    Linux)
        [[ -r /etc/os-release ]] || fail "Cannot detect Linux distribution."
        DISTRIBUTION=""
        while IFS='=' read -r key value; do
            if [[ "$key" == ID ]]; then
                DISTRIBUTION="${value//\"/}"
                DISTRIBUTION="${DISTRIBUTION//\'/}"
            fi
        done < /etc/os-release
        case "$DISTRIBUTION" in
            ubuntu|debian) PLATFORM=linux ;;
            *) fail "Unsupported Linux distribution: ${DISTRIBUTION:-unknown}. Supported: Ubuntu and Debian." ;;
        esac
        ;;
    *) fail "Unsupported operating system. Supported: macOS, Ubuntu and Debian." ;;
esac

printf 'Detected: %s\n' "${DISTRIBUTION:-macOS}"
if [[ "$DRY_RUN" == false && "$EUID" -eq 0 ]]; then
    fail "Run as your normal user, not root. Package installation uses sudo."
fi

CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
ZSHRC="${ZDOTDIR:-$HOME}/.zshrc"
ZSHRC_HOME="$HOME/.zshrc"
ZSHRC_TEST="$HOME/.zshrc-test"
export PATH="$HOME/.local/bin:$PATH:/opt/homebrew/bin:/usr/local/bin"

check_link() {
    local source="$1" destination="$2"
    if [[ -e "$destination" || -L "$destination" ]]; then
        [[ -L "$destination" && "$(readlink "$destination")" == "$source" ]] ||
            fail "Existing configuration at $destination. Back it up and move it aside before retrying."
    fi
}

link_config() {
    local source="$1" destination="$2"
    if [[ ! -L "$destination" ]]; then
        run mkdir -p "$(dirname "$destination")"
        run ln -s "$source" "$destination"
    fi
}

append_line() {
    local line="$1" file="$2"
    if [[ ! -f "$file" ]] || ! sed 's/^[[:space:]]*//' "$file" | grep -Fx -- "$line" >/dev/null; then
        printf 'Append to %s: %s\n' "$file" "$line"
        if [[ "$DRY_RUN" == false ]]; then
            mkdir -p "$(dirname "$file")"
            printf '\n%s\n' "$line" >> "$file"
        fi
    fi
}

install_mise() {
    if [[ ! -x "$HOME/.local/bin/mise" ]]; then
        run bash -c 'set -euo pipefail; curl -fsSL "https://mise.run" | sh'
    fi
}

check_link "$ROOT/nvim" "$CONFIG_HOME/nvim"
check_link "$ROOT/mise/config.toml" "$CONFIG_HOME/mise/config.toml"
if [[ -L "$ZSHRC" && ! -e "$ZSHRC" ]] || [[ -e "$ZSHRC" && ! -f "$ZSHRC" ]]; then
    fail "Invalid Zsh configuration at $ZSHRC. Fix it before retrying."
fi
cd "$ROOT"

if [[ ! -e "$ZSHRC" && ! -L "$ZSHRC" ]]; then
    run mkdir -p "$(dirname "$ZSHRC")"
    run cp -n "$ROOT/shell-init/.zshrc.template" "$ZSHRC"
fi

if [[ "$PLATFORM" == macos ]]; then
    if ! command -v brew >/dev/null 2>&1; then
        run /bin/bash -c 'set -euo pipefail; installer="$(curl -fsSL "https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh")"; /bin/bash -c "$installer"'
    fi
    run brew install neovim git zsh ripgrep fd direnv
    install_mise
    if [[ "$DRY_RUN" == true ]] && ! command -v brew >/dev/null 2>&1; then
        case "$(uname -m)" in
            arm64) BREW=/opt/homebrew/bin/brew ;;
            *) BREW=/usr/local/bin/brew ;;
        esac
    else
        BREW="$(command -v brew)"
    fi
    append_line "if [[ \"\$OSTYPE\" == darwin* && -x \"$BREW\" ]]; then eval \"\$(\"$BREW\" shellenv)\"; fi" "$ZSHRC"
    NVIM=nvim
else
    run sudo apt-get update
    run sudo apt-get install -y git curl zsh ripgrep fd-find build-essential unzip direnv
    run mkdir -p "$HOME/.local/bin"
    if ! command -v fd >/dev/null 2>&1; then
        check_link /usr/bin/fdfind "$HOME/.local/bin/fd"
        link_config /usr/bin/fdfind "$HOME/.local/bin/fd"
    fi
    install_mise
    # Distribution packages can be too old for this LazyVim configuration.
    run mise install neovim@latest
    if [[ "$DRY_RUN" == true ]]; then
        NVIM="$HOME/.local/bin/nvim"
        printf 'Link %s to the Neovim binary returned by mise where neovim@latest.\n' "$NVIM"
    else
        NVIM="$(mise where neovim@latest)/bin/nvim"
        check_link "$NVIM" "$HOME/.local/bin/nvim"
        link_config "$NVIM" "$HOME/.local/bin/nvim"
    fi
fi

if [[ ! -d "$HOME/.oh-my-zsh" ]]; then
    run env RUNZSH=no CHSH=no KEEP_ZSHRC=yes sh -c 'installer="$(curl -fsSL "https://raw.githubusercontent.com/ohmyzsh/ohmyzsh/master/tools/install.sh")" || exit; sh -c "$installer"'
fi

CUSTOM="${ZSH_CUSTOM:-$HOME/.oh-my-zsh/custom}"
install_plugin() {
    local name="$1" repository="$2"
    if [[ ! -e "$CUSTOM/plugins/$name" ]]; then
        run mkdir -p "$CUSTOM/plugins"
        run git clone --depth 1 "$repository" "$CUSTOM/plugins/$name"
    fi
}

install_plugin you-should-use "https://github.com/MichaelAquilina/zsh-you-should-use.git"
install_plugin zsh-bat "https://github.com/fdellwing/zsh-bat.git"
install_plugin zsh-autosuggestions "https://github.com/zsh-users/zsh-autosuggestions.git"
install_plugin zsh-syntax-highlighting "https://github.com/zsh-users/zsh-syntax-highlighting.git"
install_plugin fast-syntax-highlighting "https://github.com/zdharma-continuum/fast-syntax-highlighting.git"
install_plugin zsh-autocomplete "https://github.com/marlonrichert/zsh-autocomplete.git"

# These expressions must expand in the future Zsh session, not during setup.
# shellcheck disable=SC2016
append_line 'export PATH="$HOME/.local/bin:$PATH"' "$ZSHRC"
# shellcheck disable=SC2016
append_line 'eval "$(mise activate zsh)"' "$ZSHRC"

link_config "$ROOT/mise/config.toml" "$CONFIG_HOME/mise/config.toml"
run mise trust "$CONFIG_HOME/mise/config.toml"
run mise install
link_config "$ROOT/nvim" "$CONFIG_HOME/nvim"
run "$NVIM" --headless "+Lazy! sync" +qa

if [[ ! -e "$ROOT/.zshrc" && ! -L "$ROOT/.zshrc" ]]; then
    run cp -n "$ROOT/shell-init/.zshrc.template" "$ROOT/.zshrc"
fi
if [[ -e "$ZSHRC_TEST" || -L "$ZSHRC_TEST" ]]; then
    [[ -L "$ZSHRC_TEST" && "$(readlink "$ZSHRC_TEST")" == "$ROOT/.zshrc" ]] ||
        fail "Existing file at $ZSHRC_TEST. Move it aside before retrying."
else
    run ln -s "$ROOT/.zshrc" "$ZSHRC_TEST"
fi

if [[ "$DRY_RUN" == true ]]; then
    printf 'Would prompt to replace %s with the tested dotfiles configuration.\n' "$ZSHRC_HOME"
    printf 'Preview complete. No installation or configuration changes were made.\n'
else
    if read -r -p "Replace $ZSHRC_HOME with the tested dotfiles configuration? [y/N] " answer &&
        [[ "$answer" =~ ^[Yy]$ ]]; then
        [[ ! -d "$ZSHRC_HOME" || -L "$ZSHRC_HOME" ]] ||
            fail "Cannot replace directory at $ZSHRC_HOME."
        run rm -f "$ZSHRC_HOME"
        run mv "$ZSHRC_TEST" "$ZSHRC_HOME"
        printf 'Promoted tested configuration to %s.\n' "$ZSHRC_HOME"
    else
        printf 'Keeping %s; test link remains at %s.\n' "$ZSHRC_HOME" "$ZSHRC_TEST"
    fi
    printf 'Initialization complete. Start a new Zsh session, open nvim, and run :checkhealth.\n'
fi
