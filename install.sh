#!/bin/zsh
# 私人助理安裝程式：把這個資料夾的程式和設定裝到 ~/.assistant，並設定開機自動執行。
# 可以重複執行（更新程式後再跑一次即可）。不會碰 Telegram token，也不會覆蓋 personal.md。
#
#   ./install.sh --calendar-url https://claude.ai/artifact/XXXX [--tz Asia/Taipei]
#   ./install.sh                  # 之後更新：沿用上次的設定
#
# 測試用：ASSISTANT_HOME=/tmp/fakehome ./install.sh --no-launchd ...
set -euo pipefail

REPO="${0:A:h}"
TARGET_HOME="${ASSISTANT_HOME:-$HOME}"
DATA="$TARGET_HOME/.assistant"
CONFIG="$DATA/config.json"
LOAD_LAUNCHD=1
URL=""
TZNAME=""

while (( $# )); do
  case "$1" in
    --calendar-url) URL="$2"; shift 2 ;;
    --tz) TZNAME="$2"; shift 2 ;;
    --no-launchd) LOAD_LAUNCHD=0; shift ;;
    -h|--help) sed -n '2,9p' "$0"; exit 0 ;;
    *) echo "看不懂的參數：$1" >&2; exit 1 ;;
  esac
done

say() { print -- "• $*"; }
die() { print -- "✗ $*" >&2; exit 1; }

# ---------- 檢查環境 ----------
[[ "$(uname)" == "Darwin" ]] || die "目前只支援 macOS（通知和自動啟動靠 launchd）。"
PYTHON="$(command -v python3 || true)"
[[ -n "$PYTHON" ]] || die "找不到 python3。"
"$PYTHON" -c 'import sys, zoneinfo; sys.exit(sys.version_info < (3, 9))' 2>/dev/null || die "python3 版本要 3.9 以上。"
missing=()
for cmd in claude tmux bun; do command -v "$cmd" >/dev/null || missing+=("$cmd"); done
if (( ${#missing} )); then
  print -- "⚠ 還沒安裝：${missing[*]}（Telegram 助理需要它們；可以先裝，之後再跑一次這個程式）"
  print -- "  tmux / bun：brew install tmux oven-sh/bun/bun"
fi

mkdir -p "$DATA/snapshot/events" "$DATA/telegram/.claude" "$DATA/scheduled"

# ---------- 設定：網址和時區（沒給就沿用上次） ----------
if [[ -f "$CONFIG" ]]; then
  [[ -n "$URL" ]] || URL="$("$PYTHON" -c 'import json,sys; print(json.load(open(sys.argv[1])).get("calendarUrl",""))' "$CONFIG")"
  [[ -n "$TZNAME" ]] || TZNAME="$("$PYTHON" -c 'import json,sys; print(json.load(open(sys.argv[1])).get("tz",""))' "$CONFIG")"
fi
[[ -n "$TZNAME" ]] || TZNAME="Asia/Taipei"
[[ "$URL" == https://claude.ai/* ]] || die "請用 --calendar-url 給日曆的 Artifact 網址（https://claude.ai/artifact/...）。"
"$PYTHON" -c 'import sys, zoneinfo; zoneinfo.ZoneInfo(sys.argv[1])' "$TZNAME" 2>/dev/null || die "看不懂的時區：$TZNAME（例如 Asia/Taipei）"
"$PYTHON" -c 'import json,sys; json.dump({"calendarUrl": sys.argv[2], "tz": sys.argv[3]}, open(sys.argv[1], "w"), indent=1)' "$CONFIG" "$URL" "$TZNAME"

# launchd 的 PATH：claude、tmux、bun 所在的資料夾
typeset -U pathdirs
pathdirs=()
for cmd in claude tmux bun; do p="$(command -v "$cmd" || true)"; [[ -n "$p" ]] && pathdirs+=("${p:h}"); done
pathdirs+=(/opt/homebrew/bin /usr/local/bin /usr/bin /bin /usr/sbin /sbin)
LAUNCH_PATH="${(j.:.)pathdirs}"
LABEL="com.$(id -un)"

# ---------- 產生檔案 ----------
# render 來源 目的地：把 {{...}} 換成這台電腦的值；內容沒變就不動
render() {
  R_REPO="$REPO" R_HOME="$TARGET_HOME" R_CALENDAR_URL="$URL" R_TZ="$TZNAME" R_LABEL="$LABEL" \
  R_PYTHON="$PYTHON" R_PATH="$LAUNCH_PATH" "$PYTHON" - "$1" "$2" <<'PY'
import os, sys, pathlib
src, dst = map(pathlib.Path, sys.argv[1:3])
text = src.read_text()
for k in ("REPO", "HOME", "CALENDAR_URL", "TZ", "LABEL", "PYTHON", "PATH"):
    text = text.replace("{{" + k + "}}", os.environ["R_" + k])
if not dst.exists() or dst.read_text() != text:
    if dst.exists() and dst.name == "rules.md":
        dst.with_suffix(".md.bak").write_text(dst.read_text())
    dst.write_text(text)
    print("changed")
PY
}
T="$REPO/templates"
render "$T/rules.md" "$DATA/rules.md" >/dev/null
if [[ ! -f "$DATA/personal.md" ]]; then cp "$T/personal.md" "$DATA/personal.md"; say "建立了 ~/.assistant/personal.md（你的個人設定）"; fi
cp "$REPO/notify/notify.py" "$DATA/notify.py"
render "$T/telegram/CLAUDE.md" "$DATA/telegram/CLAUDE.md" >/dev/null
render "$T/telegram/settings.json" "$DATA/telegram/.claude/settings.json" >/dev/null
render "$T/telegram/start.sh" "$DATA/telegram/start.sh" >/dev/null
chmod +x "$DATA/telegram/start.sh"
for f in "$T"/scheduled/*.md; do render "$f" "$DATA/scheduled/${f:t}" >/dev/null; done
say "程式和規則已裝到 $DATA"

# ---------- 開機自動執行 ----------
AGENTS="$TARGET_HOME/Library/LaunchAgents"
mkdir -p "$AGENTS"
for name in assistant-notify assistant-telegram; do
  plist="$AGENTS/$LABEL.$name.plist"
  changed="$(render "$T/launchd/$name.plist" "$plist")"
  (( LOAD_LAUNCHD )) || continue
  if [[ -n "$changed" ]] || ! launchctl print "gui/$(id -u)/$LABEL.$name" >/dev/null 2>&1; then
    launchctl bootout "gui/$(id -u)/$LABEL.$name" 2>/dev/null || true
    launchctl bootstrap "gui/$(id -u)" "$plist"
    say "已啟動 $LABEL.$name"
  fi
done

say "完成。日曆：$URL　時區：$TZNAME"
[[ -f "$TARGET_HOME/.config/assistant/telegram.env" ]] || print -- "  下一步：在終端機執行 $REPO/scripts/save-token.sh 存 Telegram bot token"
