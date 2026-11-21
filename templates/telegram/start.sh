#!/bin/zsh
# Keeps the Telegram assistant running in a detached tmux session named "tg".
# launchd runs this at login and every 2 minutes; it does nothing if "tg" is already up.
export PATH="{{PATH}}"
export LANG=en_US.UTF-8
if ! tmux has-session -t tg 2>/dev/null; then
  tmux new-session -d -s tg -x 120 -y 40 -c "{{HOME}}/.assistant/telegram" \
    "claude --channels plugin:telegram@claude-plugins-official --permission-mode auto"
  echo "$(date '+%m-%d %H:%M') started tg" >> "{{HOME}}/.assistant/telegram/start.log"
fi
