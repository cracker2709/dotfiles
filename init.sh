#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
DRY_RUN=false
SKIPPED=false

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
            ubuntu|debian|pop) PACKAGE_MANAGER=apt ;;
            alpine) PACKAGE_MANAGER=apk ;;
            *)
                if command -v zypper >/dev/null 2>&1; then
                    PACKAGE_MANAGER=zypper
                elif command -v dnf >/dev/null 2>&1; then
                    PACKAGE_MANAGER=dnf
                else
                    fail "Unsupported Linux distribution: ${DISTRIBUTION:-unknown}. No supported package manager found."
                fi
                ;;
        esac
        PLATFORM=linux
        ;;
    *) fail "Unsupported operating system. Supported: macOS and Linux." ;;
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

resolve_conflict() {
    local destination="$1" answer backup
    if [[ "$DRY_RUN" == true ]]; then
        printf 'Would prompt to back up and replace %s.\n' "$destination"
    elif read -r -p "Back up and replace $destination? [y/N] " answer &&
        [[ "$answer" =~ ^[Yy]$ ]]; then
        backup="$(mktemp -d "${destination}.backup.XXXXXXXX")" || fail "Could not create backup for $destination."
        mv "$destination" "$backup/" || fail "Could not back up $destination."
        printf 'Backed up %s to %s/\n' "$destination" "$backup"
    else
        printf 'Keeping %s; skipping related setup.\n' "$destination"
        SKIPPED=true
        return 1
    fi
}

check_link() {
    local source="$1" destination="$2"
    if [[ -e "$destination" || -L "$destination" ]]; then
        [[ -L "$destination" && "$(readlink "$destination")" == "$source" ]] ||
            resolve_conflict "$destination"
    fi
}

link_config() {
    local source="$1" destination="$2"
    if [[ ! -L "$destination" || "$(readlink "$destination")" != "$source" ]]; then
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

NVIM_CONFIG=true
MISE_CONFIG=true
BANNERS_CONFIG=true
ZSHRC_AVAILABLE=true
ZSH_TEST_READY=true
check_link "$ROOT/nvim" "$CONFIG_HOME/nvim" || NVIM_CONFIG=false
check_link "$ROOT/mise/config.toml" "$CONFIG_HOME/mise/config.toml" || MISE_CONFIG=false
check_link "$ROOT/shell-init/banners" "$CONFIG_HOME/dotfiles/banners" || BANNERS_CONFIG=false
if [[ -L "$ZSHRC" && ! -e "$ZSHRC" ]] || [[ -e "$ZSHRC" && ! -f "$ZSHRC" ]]; then
    resolve_conflict "$ZSHRC" || ZSHRC_AVAILABLE=false
fi
cd "$ROOT"

if [[ "$BANNERS_CONFIG" == true ]]; then
    link_config "$ROOT/shell-init/banners" "$CONFIG_HOME/dotfiles/banners"
fi

if [[ ! -e "$ZSHRC" && ! -L "$ZSHRC" ]]; then
    run mkdir -p "$(dirname "$ZSHRC")"
    run cp -n "$ROOT/shell-init/.zshrc.template" "$ZSHRC"
fi

if [[ "$PLATFORM" == macos ]]; then
    if ! command -v brew >/dev/null 2>&1; then
        run /bin/bash -c 'set -euo pipefail; installer="$(curl -fsSL "https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh")"; /bin/bash -c "$installer"'
    fi
    run brew install neovim git zsh ripgrep fd direnv
    if ! command -v screenfetch >/dev/null 2>&1 && ! run brew install screenfetch; then
        printf 'Screenfetch is unavailable; banners will be displayed without system information.\n' >&2
        SKIPPED=true
    fi
    install_mise
    if [[ "$DRY_RUN" == true ]] && ! command -v brew >/dev/null 2>&1; then
        case "$(uname -m)" in
            arm64) BREW=/opt/homebrew/bin/brew ;;
            *) BREW=/usr/local/bin/brew ;;
        esac
    else
        BREW="$(command -v brew)"
    fi
    if [[ "$ZSHRC_AVAILABLE" == true ]]; then
        append_line "if [[ \"\$OSTYPE\" == darwin* && -x \"$BREW\" ]]; then eval \"\$(\"$BREW\" shellenv)\"; fi" "$ZSHRC"
    fi
    NVIM=nvim
else
    case "$PACKAGE_MANAGER" in
        apk)
            run sudo apk add git curl zsh ripgrep fd build-base unzip direnv neovim
            ;;
        apt)
            run sudo apt-get update
            run sudo apt-get install -y git curl zsh ripgrep fd-find build-essential unzip direnv
            run mkdir -p "$HOME/.local/bin"
            if ! command -v fd >/dev/null 2>&1; then
                if check_link /usr/bin/fdfind "$HOME/.local/bin/fd"; then
                    link_config /usr/bin/fdfind "$HOME/.local/bin/fd"
                fi
            fi
            ;;
        dnf)
            run sudo dnf install -y git curl zsh ripgrep fd-find gcc gcc-c++ make unzip direnv
            ;;
        zypper)
            run sudo zypper --non-interactive install git curl zsh ripgrep fd gcc gcc-c++ make unzip direnv
            ;;
    esac
    install_mise
    if [[ "$PACKAGE_MANAGER" == apk ]]; then
        NVIM=nvim
    else
        # Distribution packages can be too old for this LazyVim configuration.
        run mise install neovim@latest
        if [[ "$DRY_RUN" == true ]]; then
            NVIM="$HOME/.local/bin/nvim"
            printf 'Link %s to the Neovim binary returned by mise where neovim@latest.\n' "$NVIM"
        else
            NVIM="$(mise where neovim@latest)/bin/nvim"
            if check_link "$NVIM" "$HOME/.local/bin/nvim"; then
                link_config "$NVIM" "$HOME/.local/bin/nvim"
            fi
        fi
    fi
fi

if [[ "$PLATFORM" == linux ]] && ! command -v screenfetch >/dev/null 2>&1; then
    case "$PACKAGE_MANAGER" in
        apk) SCREENFETCH_INSTALL=(sudo apk add screenfetch) ;;
        apt) SCREENFETCH_INSTALL=(sudo apt-get install -y screenfetch) ;;
        dnf) SCREENFETCH_INSTALL=(sudo dnf install -y screenfetch) ;;
        zypper) SCREENFETCH_INSTALL=(sudo zypper --non-interactive install screenfetch) ;;
    esac
    if ! run "${SCREENFETCH_INSTALL[@]}"; then
        printf 'Screenfetch is unavailable; banners will be displayed without system information.\n' >&2
        SKIPPED=true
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

if [[ "$PLATFORM" == linux && ! -e "$CUSTOM/themes/spaceship-prompt" ]]; then
    run mkdir -p "$CUSTOM/themes"
    if ! run git clone --depth 1 "https://github.com/spaceship-prompt/spaceship-prompt.git" "$CUSTOM/themes/spaceship-prompt"; then
        printf 'Spaceship is unavailable; the default Oh My Zsh theme will be used.\n' >&2
        SKIPPED=true
    fi
fi

if [[ "$ZSHRC_AVAILABLE" == true ]]; then
    # These expressions must expand in the future Zsh session, not during setup.
    # shellcheck disable=SC2016
    append_line 'export PATH="$HOME/.local/bin:$PATH"' "$ZSHRC"
    # shellcheck disable=SC2016
    append_line 'eval "$(mise activate zsh)"' "$ZSHRC"
fi

if [[ "$MISE_CONFIG" == true ]]; then
    link_config "$ROOT/mise/config.toml" "$CONFIG_HOME/mise/config.toml"
    run mise trust "$CONFIG_HOME/mise/config.toml"
    run mise install
fi
if [[ "$NVIM_CONFIG" == true ]]; then
    link_config "$ROOT/nvim" "$CONFIG_HOME/nvim"
    run "$NVIM" --headless "+Lazy! sync" +qa
fi

if [[ -L "$ROOT/.zshrc" && ! -e "$ROOT/.zshrc" ]] || [[ -e "$ROOT/.zshrc" && ! -f "$ROOT/.zshrc" ]]; then
    resolve_conflict "$ROOT/.zshrc" || ZSH_TEST_READY=false
elif [[ -f "$ROOT/.zshrc" ]] && ! cmp -s "$ROOT/.zshrc" "$ROOT/shell-init/.zshrc.template"; then
    resolve_conflict "$ROOT/.zshrc" || true
fi
if [[ "$ZSH_TEST_READY" == true ]]; then
    if [[ ! -e "$ROOT/.zshrc" && ! -L "$ROOT/.zshrc" ]]; then
        run cp -n "$ROOT/shell-init/.zshrc.template" "$ROOT/.zshrc"
    fi
    if check_link "$ROOT/.zshrc" "$ZSHRC_TEST"; then
        link_config "$ROOT/.zshrc" "$ZSHRC_TEST"
    else
        ZSH_TEST_READY=false
    fi
fi

if [[ "$DRY_RUN" == true ]]; then
    printf 'Would prompt to replace %s with the tested dotfiles configuration.\n' "$ZSHRC_HOME"
    printf 'Preview complete. No installation or configuration changes were made.\n'
else
    if [[ "$ZSH_TEST_READY" == true && ( "$ZSHRC_AVAILABLE" == true || "$ZSHRC" != "$ZSHRC_HOME" ) ]]; then
        if read -r -p "Replace $ZSHRC_HOME with the tested dotfiles configuration? [y/N] " answer &&
            [[ "$answer" =~ ^[Yy]$ ]]; then
            if [[ -e "$ZSHRC_HOME" || -L "$ZSHRC_HOME" ]]; then
                backup="$(mktemp -d "${ZSHRC_HOME}.backup.XXXXXXXX")"
                run mv "$ZSHRC_HOME" "$backup/"
                printf 'Backed up %s to %s/\n' "$ZSHRC_HOME" "$backup"
            fi
            run mv "$ZSHRC_TEST" "$ZSHRC_HOME"
            printf 'Promoted tested configuration to %s.\n' "$ZSHRC_HOME"
        else
            printf 'Keeping %s; test link remains at %s.\n' "$ZSHRC_HOME" "$ZSHRC_TEST"
        fi
    fi
    if [[ "$SKIPPED" == true ]]; then
        printf 'Initialization complete with skipped steps.\n'
    else
        printf 'Initialization complete. Start a new Zsh session, open nvim, and run :checkhealth.\n'
    fi
fi
