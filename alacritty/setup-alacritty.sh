#!/bin/bash

sudo apt update && sudo apt install -y alacritty wget
wget https://github.com/ryanoasis/nerd-fonts/releases/latest/download/FiraCode.zip
if [ ! -d ~/.local/share/fonts ]; then
    mkdir -p ~/.local/share/fonts
fi
if [ ! -d ~/.config/alacritty ]; then
    mkdir -p ~/.config/alacritty
fi
unzip -f FiraCode.zip -d ~/.local/share/fonts/
rm FiraCode.zip

ALACRITTY_DIR=~/.config/alacritty
mkdir -p ~/.config/alacritty
ALACRITTY_CONFIG_FILE="$ALACRITTY_DIR/alacritty.toml"
touch "$ALACRITTY_CONFIG_FILE"

cat <<EOT > "$ALACRITTY_CONFIG_FILE"
# Configuration for Alacritty, the GPU enhanced terminal emulator
[cursor]
style = { shape = "Beam", blinking = "On" }
blink_interval = 750

[colors.cursor]
text = "#000000"
cursor = "#00FF00"

[window]
opacity = 0.95

[font]
size = 12.0

[font.normal]
family = "FiraCode Nerd Font"
style = "Regular"

[font.bold]
family = "FiraCode Nerd Font"
style = "Bold"

[font.italic]
family = "FiraCode Nerd Font"
style = "Italic"
EOT
