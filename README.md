# dotenv

## Prerequisites

- macOS; Ubuntu, Debian, Alpine, or Linux with `dnf` or `zypper`
- `bash` and `sudo` (install and configure them first on Alpine)
- `git`
- `zsh`

The automated initializer installs Git and Zsh if needed. The manual steps below
assume they are already available.

## Automated initialization

Run these commands from the repository root as your normal user, not with
`sudo`:

```sh
bash init.sh --dry-run
bash init.sh
```

The script detects macOS using `uname` and Linux using `/etc/os-release`.
It supports Ubuntu/Debian, Alpine, and Linux distributions with `dnf` or
`zypper`. Other operating systems and unsupported distributions are rejected
before installation. `--dry-run` prints the planned actions without installing
packages, downloading files, or modifying configuration.

On macOS, it installs Homebrew if needed, then Neovim and shell prerequisites
through Homebrew. On Ubuntu/Debian, it installs prerequisites with `apt-get`
and the latest Neovim through mise to avoid outdated distribution packages.
On Alpine, it uses `apk` for prerequisites and Neovim. Use an Alpine release
with a Neovim version compatible with the LazyVim configuration. Tools installed
by mise may require additional compatibility work on Alpine's musl libc.
On RPM-based distributions, it uses `dnf` or `zypper` for prerequisites and
mise for Neovim. Required packages must be available in configured repositories;
some RHEL-compatible systems may require EPEL.
On all platforms, mise is installed as a standalone binary in
`~/.local/bin/mise` using `https://mise.run`, not Homebrew. An existing binary
at that location is reused; an existing Homebrew installation is not removed.

All paths install direnv, Oh My Zsh and the repository's plugins, add mise activation
to `~/.zshrc`, link the mise and Neovim configurations, install the tools in
`mise/config.toml`, and synchronize Lazy.nvim plugins. Review that file before
running: its configuration is explicitly trusted and all listed tools are
installed. Internet access and administrator privileges for package installation
are required.

When an existing configuration conflicts, the script asks before backing it up
and replacing it. Answering `N` preserves it and continues with independent
steps. For example, refusing the Neovim configuration skips its plugin sync;
refusing the mise configuration skips trusting it and installing its configured
tools. The final message reports whether steps were skipped. Keep the repository
in place because the configurations are symlinked. `XDG_CONFIG_HOME`,
`ZDOTDIR`, and `ZSH_CUSTOM` are respected.

If `${ZDOTDIR:-$HOME}/.zshrc` does not exist, the script copies
`shell-init/.zshrc.template` there. Existing files are not replaced automatically;
only missing Homebrew, PATH, and mise activation lines are appended. At the end,
the script creates the ignored repository `.zshrc` from the template if needed.
If that file differs from the template, it asks before backing it up and
regenerating it. It then links `$HOME/.zshrc-test` to the repository file and
asks whether to promote that tested link over `$HOME/.zshrc`; `Y` replaces it,
while `N` keeps the current configuration
and leaves the test link in place. A custom `ZDOTDIR` configuration is not changed
by this promotion. The template includes
generic aliases and optional tool integrations (including Spaceship and fnox
when installed), without personal settings or secrets. The script does not
change your login shell or existing plugin selection.
The Zsh template loads Homebrew, its Spaceship theme, and its Google Cloud SDK
path on macOS when present. On Linux, the installer tries to clone Spaceship;
the template falls back to the Oh My Zsh `robbyrussell` theme if it is unavailable.
On Ubuntu/Debian, it also recognizes `batcat` as
the distribution's `bat` command. The `upd` alias uses `apt`, `apk`, `zypper`,
or `dnf` when available. Interactive shells display a macOS banner or, based on
`/etc/os-release`, an Alpine, Debian, Ubuntu, Pop!_OS, Fedora, RHEL, openSUSE,
Rocky Linux, or AlmaLinux banner; other distributions use a generic Linux banner.
Banners are cyan for macOS, blue for Alpine/Fedora/AlmaLinux, red for Debian/RHEL,
orange for Ubuntu, yellow for Pop!_OS, and green for openSUSE/Rocky Linux and
other Linux distributions. Ubuntu orange requires 256-color terminal support.
When available, Screenfetch generates the logo once, cached in
`${XDG_CACHE_HOME:-$HOME/.cache}/dotfiles/`. Delete the cached file to refresh it.
If Screenfetch is unavailable or fails, the bundled banner is used instead;
Pop!_OS always uses its bundled banner because Screenfetch does not support it.
Bundled banners are linked to `${XDG_CONFIG_HOME:-$HOME/.config}/dotfiles/banners`.
Interactive shells display the OS name, current date, uptime, and CPU separately.
The installer tries to install Screenfetch using the system package manager
without blocking other setup if the package is unavailable.
The Pop!_OS banner does not imply support for running `init.sh` on Pop!_OS.
System certificate settings remain unchanged. Start a new Zsh session after
initialization.
Personal backup restoration, terminal/font installation, the full Brewfile
restore, and gcloud remain manual steps below.

## Manual Zsh configuration

From the repository root, generate a Git-ignored `.zshrc` and copy it without
overwriting an existing file:

```sh
cp -n shell-init/.zshrc.template .zshrc
mkdir -p "${ZDOTDIR:-$HOME}"
cp -n .zshrc "${ZDOTDIR:-$HOME}/.zshrc"
mkdir -p "${XDG_CONFIG_HOME:-$HOME/.config}/dotfiles"
ln -s "$PWD/shell-init/banners" "${XDG_CONFIG_HOME:-$HOME/.config}/dotfiles/banners"
```

Install Oh My Zsh and the desired optional tools separately, then start a new
Zsh session. If `.zshrc` already exists, back it up or merge the changes
manually. The versioned template is the source for `init.sh`; regenerate the
ignored repository copy after changing the template.

## macOS setup

- [ ] Restore `~/.ssh`, `~/scripts`, `~/.config`, `~/.aws`
- [ ] Restore `~/.zprofile`, `~/.zshrc`, `~/.gitconfig`, `~/.Brewfile.backup`
- [ ] Install Homebrew
- [ ] Restore Homebrew packages
- [ ] Install iTerm2 or Alacritty
- [ ] Install Oh My Zsh
- [ ] Install Zsh plugins
- [ ] Install mise and its configured tools
- [ ] Install Neovim and synchronize its plugins
- [ ] Restore Neovim configuration
- [ ] Configure mise, gcloud, and Alacritty

Install Homebrew:

```zsh
/bin/bash -c "$(curl -fsSL "https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh")"
```

Add Homebrew to the shell:

```zsh
echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zprofile
eval "$(/opt/homebrew/bin/brew shellenv)"
```

Restore packages:

```zsh
brew bundle --file="$HOME/Brewfile.backup"
```

Alternatively, run the repository helper:

```zsh
./homebrew/homebrew-restore.sh
```

For mise, follow the [shared installation steps](#install-mise-macos-and-linux).

Install Neovim:

```zsh
brew install neovim
```

## Linux setup

- [ ] Restore `~/.ssh`, `~/scripts`, `~/.config`, `~/.aws`
- [ ] Restore `~/.zprofile`, `~/.zshrc`, `~/.gitconfig`
- [ ] Install packages and fonts
- [ ] Install Oh My Zsh
- [ ] Install Zsh plugins
- [ ] Install mise and its configured tools
- [ ] Install Neovim and synchronize its plugins
- [ ] Restore Neovim configuration
- [ ] Configure mise, gcloud, and Alacritty

Install and configure Alacritty on Ubuntu/Debian (the helper uses `apt`):

```sh
./alacritty/setup-alacritty.sh
```

For mise, follow the [shared installation steps](#install-mise-macos-and-linux).

Install Neovim on Ubuntu/Debian:

```sh
sudo apt update
sudo apt install -y neovim git ripgrep fd-find
```

On Alpine:

```sh
sudo apk add neovim git ripgrep fd
```

## Shared setup

Install Oh My Zsh:

```zsh
./shell-init/oh-my-zsh.sh
```

Install plugins:

```zsh
./shell-init/plugins.sh
```

### Install mise (macOS and Linux)

Install the standalone binary without Homebrew:

```sh
curl -fsSL "https://mise.run" | sh
export PATH="$HOME/.local/bin:$PATH"
```

Activate it for your shell. Run only the matching block.

For Zsh on macOS or Linux:

```zsh
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.zshrc
echo 'eval "$(mise activate zsh)"' >> ~/.zshrc
eval "$(mise activate zsh)"
```

For Bash on Linux:

```bash
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
echo 'eval "$(mise activate bash)"' >> ~/.bashrc
eval "$(mise activate bash)"
```

Restore the configuration and install the configured tools:

```sh
mkdir -p ~/.config/mise
ln -sfn "$PWD/mise/config.toml" ~/.config/mise/config.toml
mise trust ~/.config/mise/config.toml
mise install
```

Reapply automatic self-update in the global mise configuration:

```sh
mise settings set self_update.auto true
```

Without `--local`, this writes to `~/.config/mise/config.toml`. The repository
configuration already enables it; this command reapplies it after restoration.

### Neovim configuration

Restore Neovim configuration:

```zsh
ln -sfn "$PWD/nvim" ~/.config/nvim
nvim --headless "+Lazy! sync" +qa
```

### Google Cloud components

Install Google Cloud components:

```zsh
./gcloud/gcloud-component.sh
```
