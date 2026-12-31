export ZSH="$HOME/.oh-my-zsh"
zstyle ':omz:update' mode disabled
DISABLE_MAGIC_FUNCTIONS=true
DISABLE_UPDATE_PROMPT=true

if [[ "$OSTYPE" == darwin* ]]; then
  if [[ -x /opt/homebrew/bin/brew ]]; then
    eval "$(/opt/homebrew/bin/brew shellenv)"
  elif [[ -x /usr/local/bin/brew ]]; then
    eval "$(/usr/local/bin/brew shellenv)"
  fi
fi

typeset -U path
path=("$HOME/.local/bin" "$HOME/bin" $path)
if [[ "$OSTYPE" == darwin* && -n "$HOMEBREW_PREFIX" && -d "$HOMEBREW_PREFIX/share/google-cloud-sdk/bin" ]]; then
  path+=("$HOMEBREW_PREFIX/share/google-cloud-sdk/bin")
fi
export PATH

plugins=(git)
if [[ -d "${ZSH_CUSTOM:-$ZSH/custom}/plugins/you-should-use" ]]; then
  plugins+=(you-should-use)
fi
[[ -d "$HOME/.zsh_completions" ]] && fpath=("$HOME/.zsh_completions" $fpath)
[[ -f "$ZSH/oh-my-zsh.sh" ]] && source "$ZSH/oh-my-zsh.sh"

if [[ "$OSTYPE" == darwin* && -n "$HOMEBREW_PREFIX" && -f "$HOMEBREW_PREFIX/opt/spaceship/spaceship.zsh" ]]; then
  source "$HOMEBREW_PREFIX/opt/spaceship/spaceship.zsh"
fi

if (( $+commands[mise] )); then
  eval "$(mise activate zsh)"
fi
if (( $+commands[direnv] )); then
  eval "$(direnv hook zsh)"
fi
if (( $+commands[fnox] )); then
  eval "$(fnox activate zsh)"
fi

if (( $+commands[bat] )); then
  alias cat=bat
elif [[ "$OSTYPE" == linux* ]] && (( $+commands[batcat] )); then
  alias cat=batcat
fi
(( $+commands[kubectl] )) && alias k=kubectl
(( $+commands[kubecolor] )) && alias kubectl=kubecolor
(( $+commands[terraform] )) && alias t=terraform
(( $+commands[terraform-compliance] )) && alias tc=terraform-compliance
if (( $+commands[jirac] )); then
  alias jt="jirac issue list --jql 'assignee = currentUser() AND status != Done AND status != Discarded'"
  alias jl="jirac issue list"
  alias jw="jirac tui"
fi
(( $+commands[brew] )) && alias bu="brew update && brew upgrade"

if (( $+commands[certbot] )); then
  certbot() {
    command certbot --config-dir "$HOME/.letsencrypt/config" \
      --work-dir "$HOME/.letsencrypt/work" --logs-dir "$HOME/.letsencrypt/logs" "$@"
  }
fi

# Keep syntax highlighting after other shell hooks.
if [[ -f "${ZSH_CUSTOM:-$ZSH/custom}/plugins/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh" ]]; then
  source "${ZSH_CUSTOM:-$ZSH/custom}/plugins/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh"
fi

if [[ -o interactive && ( "$OSTYPE" == darwin* || "$OSTYPE" == linux* ) ]]; then
  if [[ "$OSTYPE" == darwin* ]]; then
    _banner_os_id=macos
    _banner_color='1;36'
  else
    _banner_os_id=""
    if [[ -r /etc/os-release ]]; then
      while IFS='=' read -r _banner_os_key _banner_os_value; do
        if [[ "$_banner_os_key" == ID ]]; then
          _banner_os_id="${_banner_os_value//\"/}"
          _banner_os_id="${_banner_os_id//\'/}"
          break
        fi
      done < /etc/os-release
    fi
    case "$_banner_os_id" in
      alpine|fedora|almalinux) _banner_color='1;34' ;;
      debian|rhel) _banner_color='1;31' ;;
      ubuntu) _banner_color='1;38;5;208' ;;
      pop) _banner_color='1;33' ;;
      *) _banner_color='1;32' ;;
    esac
    case "$_banner_os_id" in
      alpine|debian|ubuntu|pop|fedora|rhel|rocky|almalinux) ;;
      opensuse|opensuse-*) _banner_os_id=opensuse ;;
      *) _banner_os_id=linux ;;
    esac
  fi
  _banner_file="${XDG_CONFIG_HOME:-$HOME/.config}/dotfiles/banners/$_banner_os_id.txt"
  if [[ -r "$_banner_file" ]]; then
    printf '\033[%sm' "$_banner_color"
    if (( $+commands[fastfetch] )); then
      command fastfetch --logo "$_banner_file" || command cat "$_banner_file"
    else
      command cat "$_banner_file"
    fi
    printf '\033[0m'
  fi
  unset _banner_os_id _banner_os_key _banner_os_value _banner_color _banner_file
fi
