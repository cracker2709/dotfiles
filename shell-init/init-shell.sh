#!/bin/bash

WORKDIR=~/.oh-my-zsh
CUSTOM="${WORKDIR}/custom"

echo "init oh-my-zsh"
echo $WORDIR
echo $CUSTOM

# install oh-my-zsh
if [ ! -d "$WORDIR" ]
then
	sh -c "$(curl -fsSL https://raw.github.com/robbyrussell/oh-my-zsh/master/tools/install.sh)"
else
	cd "$WORKDIR"
	git pull
	cd ~
fi

# Install plugins see https://github.com/ohmyzsh/ohmyzsh/wiki/Plugins


if [ ! -d "${ZSH_CUSTOM:-$CUSTOM}/plugins/you-should-use" ]
then
	git clone https://github.com/MichaelAquilina/zsh-you-should-use.git ${ZSH_CUSTOM:-$CUSTOM}/plugins/you-should-use
else
	cd ${ZSH_CUSTOM:-$CUSTOM}/plugins/you-should-use
	git pull 
	cd ~
fi

if [ ! -d "${ZSH_CUSTOM:-$CUSTOM}/plugins/zsh-bat" ]
then
	git clone https://github.com/fdellwing/zsh-bat.git ${ZSH_CUSTOM:-$CUSTOM}/plugins/zsh-bat
else
	cd ${ZSH_CUSTOM:-$CUSTOM}/plugins/you-should-use
	git pull 
	cd ~
fi

if [ ! -d "${ZSH_CUSTOM:-$CUSTOM}/plugins/zsh-autosuggestions" ]
then
	git clone https://github.com/zsh-users/zsh-autosuggestions ${ZSH_CUSTOM:-$CUSTOM}/plugins/zsh-autosuggestions
else
	cd ${ZSH_CUSTOM:-$CUSTOM}/plugins/zsh-autosuggestions
	git pull 
	cd ~
fi

if [ ! -d "${ZSH_CUSTOM:-$CUSTOM}/plugins/zsh-syntax-highlighting" ]
then
	git clone https://github.com/zsh-users/zsh-syntax-highlighting.git ${ZSH_CUSTOM:-$CUSTOM}/plugins/zsh-syntax-highlighting
else
	cd ${ZSH_CUSTOM:-$CUSTOM}/plugins/zsh-syntax-highlighting
	git pull 
	cd ~
fi

if [ ! -d "${ZSH_CUSTOM:-$CUSTOM}/plugins/fast-syntax-highlighting" ]
then
	git clone https://github.com/zdharma-continuum/fast-syntax-highlighting.git ${ZSH_CUSTOM:-$CUSTOM}/plugins/fast-syntax-highlighting
else
	cd ${ZSH_CUSTOM:-$CUSTOM}/plugins/fast-syntax-highlighting
	git pull 
	cd ~
fi

if [ ! -d "${ZSH_CUSTOM:-$CUSTOM}/plugins/zsh-autocomplete" ]
then
	git clone --depth 1 -- https://github.com/marlonrichert/zsh-autocomplete.git ${ZSH_CUSTOM:-$CUSTOM}/plugins/zsh-autocomplete
else
	cd ${ZSH_CUSTOM:-$CUSTOM}/plugins/zsh-autocomplete
	git pull 
	cd ~
fi