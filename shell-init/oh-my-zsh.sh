#!/bin/bash

WORKDIR=~/.oh-my-zsh

echo "init oh-my-zsh"

# install oh-my-zsh
if [ ! -d "$WORDIR" ]
then
	sh -c "$(curl -fsSL https://raw.github.com/robbyrussell/oh-my-zsh/master/tools/install.sh)"
else
	cd "$WORKDIR"
	git pull
	cd ~
fi