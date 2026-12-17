#!/bin/bash
set -euo pipefail

[[ $OSTYPE == linux* ]] || { echo "android-emulator.sh: Arch Linux only" >&2; exit 1; }

if [[ ! -e /dev/kvm ]]; then
  echo "android-emulator.sh: /dev/kvm is missing. Turn on virtualisation (Intel VT-x or AMD-V) in the firmware, then run this again." >&2
  exit 1
fi
if [[ ! -r /dev/kvm || ! -w /dev/kvm ]]; then
  echo "android-emulator.sh: $USER can't read and write /dev/kvm. Run 'sudo usermod -aG kvm $USER', log out and back in, then run this again." >&2
  exit 1
fi

sudo pacman -S --needed jdk17-openjdk imagemagick python
yay -S --needed android-sdk-cmdline-tools-latest

emu=~/.claude/skills/mobile-emulators/emu
[[ -x $emu ]] || { echo "android-emulator.sh: $emu is missing. Run ./stow-dotfiles.sh first." >&2; exit 1; }

export ANDROID_HOME=$HOME/Android/Sdk
export JAVA_HOME=${JAVA_HOME:-/usr/lib/jvm/java-17-openjdk}
export PATH=/opt/android-sdk/cmdline-tools/latest/bin:$JAVA_HOME/bin:$PATH
mkdir -p "$ANDROID_HOME"
"$emu" setup
