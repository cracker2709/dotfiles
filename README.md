# dotenv

## 1 Install Obsidian Iterm2

## 2 Prepare env

### Restore folders 
- ~/.ssh 
- ~/scripts
- ~/.config
- ~/.aws

### Restore files
- ~/.zprofile 
- ~/.zshrc 
- ~/.gitconfig 
- ~/.Brewfile.backup

---

## 3 Brew
Official install command:

copy password and paste it everytime it is asked

```zsh
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

It will install to:

```zsh
/opt/homebrew
```

Then follow the post-install instructions (usually adding to `.zprofile`):

```zsh
echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zprofile  
eval "$(/opt/homebrew/bin/brew shellenv)
```

Then restore brew
```zsh
brew bundle --file=~/Brewfile.backup
```

or 
```zsh
cd homebrew
./homebrew-restore.sh
```




## 4 - Install oh-my-zsh
```zsh
cd ./shell-init
./oh-my-zsh.sh
```

## 5 - Install plugins
```zsh
cd ./shell-init
./plugins.sh
```
