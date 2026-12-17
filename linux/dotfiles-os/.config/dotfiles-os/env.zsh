# Linux-only environment, sourced at the top of common/zsh/.zshrc before
# plugins load.
export ANDROID_HOME=$HOME/Android/Sdk
export PATH="$ANDROID_HOME/platform-tools:$ANDROID_HOME/emulator:$PATH"
