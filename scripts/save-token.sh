#!/bin/zsh
# 存 Telegram bot token：輸入時不會顯示在畫面上，也不會進到 Claude 的對話裡。
# 會寫進兩個地方（權限 600，只有你自己讀得到）：
#   ~/.config/assistant/telegram.env       通知程式用
#   ~/.claude/channels/telegram/.env       Telegram 外掛（接收訊息）用
set -euo pipefail
print -n "貼上 BotFather 給你的 bot token，然後按 Enter（畫面上不會顯示）："
read -rs TOKEN; print
[[ "$TOKEN" == <->:* ]] || { print "✗ 看起來不像 bot token（格式應該是 數字:英數字）"; exit 1; }

check="$(curl -fsS "https://api.telegram.org/bot${TOKEN}/getMe" 2>/dev/null || true)"
name="$(print -r -- "$check" | python3 -c 'import json,sys
try: print(json.load(sys.stdin)["result"]["username"])
except Exception: pass')"
[[ -n "$name" ]] || { print "✗ Telegram 不認得這個 token，請到 BotFather 再確認一次"; exit 1; }

umask 077
save() {  # save 檔案：設定 TELEGRAM_BOT_TOKEN，保留檔案裡其他設定
  mkdir -p "${1:h}"
  touch "$1"
  grep -v '^TELEGRAM_BOT_TOKEN=' "$1" > "$1.tmp" || true
  print -r -- "TELEGRAM_BOT_TOKEN=$TOKEN" >> "$1.tmp"
  mv "$1.tmp" "$1"; chmod 600 "$1"
}
save "$HOME/.config/assistant/telegram.env"
save "$HOME/.claude/channels/telegram/.env"
print "✓ 已存好，你的 bot 是 @$name"
