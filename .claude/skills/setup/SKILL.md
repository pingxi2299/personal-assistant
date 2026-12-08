---
name: setup
description: 安裝私人助理（日曆 Artifact、Telegram 通知與 Telegram 助理、排程任務）。使用者說「幫我安裝」「setup」「設定助理」，或 ~/.assistant/rules.md 還不存在時使用。
---

# 安裝私人助理

你要帶使用者一步一步裝好這套助理。全程用繁體中文、口語、一次只講一步。每一步做完先確認成功再往下。已經做過的步驟（例如重新安裝時）就跳過。

**安全規則（一定要遵守）**
- 絕對不要叫使用者把 Telegram bot token 貼進對話。token 一律由使用者在終端機執行 `scripts/save-token.sh` 輸入。如果使用者還是貼進對話了，提醒他到 BotFather 用 `/revoke` 換一個新的。
- 不要印出 `~/.config/assistant/telegram.env` 或 `~/.claude/channels/telegram/.env` 的內容。
- Telegram 配對（`/telegram:access pair`）必須由使用者自己在終端機輸入，你不能代打。
- 安裝 Homebrew 套件、外掛之前先跟使用者說要裝什麼。

## 0. 檢查環境
- 必須是 macOS。用 Bash 檢查 `python3`（3.9 以上）、`tmux`、`bun`、`claude` 是否存在。
- 缺 tmux 或 bun：說明用途（tmux 讓 Telegram 助理在背景跑；bun 是 Telegram 外掛需要的），經同意後執行 `brew install tmux oven-sh/bun/bun`。沒有 Homebrew 就請使用者先到 https://brew.sh 安裝。

## 1. 發布日曆
- 用 claude-artifacts 的 `publish_files` 發布這個資料夾的 `calendar.html`：`files` 為 `[{"as": "index.html", "path": "<這個資料夾>/calendar.html"}]`，`title` 用「私人助理日曆」，`icon` 用 `calendar`，不要帶 `slug`（要建一個新的、屬於使用者自己的日曆）。
- 記下結果裡的網址（`https://claude.ai/artifact/...`），之後都用它。告訴使用者：這個網址就是你的日曆，手機用 claude.ai 打開就能看，可以加到主畫面或 Dock。

## 2. 執行安裝程式
- 問使用者所在時區，建議答案 `Asia/Taipei`。
- 用 Bash 執行：`./install.sh --calendar-url <日曆網址> --tz <時區>`
- 問使用者要不要自動記錄用 Claude Code 開發專案的時間（建議要；只記時間和資料夾，不記內容）。要的話指令加上 `--track-claude`，它會在 `~/.claude/settings.json` 加兩個 hook。
- 它會把程式和規則裝到 `~/.assistant`、建立 `~/.assistant/personal.md`、設定每分鐘發通知和開機自動啟動 Telegram 助理（此時還沒 token，助理會等之後才真的連上）。

## 3. 建立 Telegram bot
請使用者在 Telegram：
1. 搜尋 **@BotFather**（有藍色勾勾的官方帳號），傳 `/newbot`
2. 照指示取名字和帳號（帳號要以 `bot` 結尾）
3. BotFather 會回一串 token，**先不要貼給任何人**

接著請使用者在終端機執行（給他完整路徑，放在 bash 區塊裡）：
```bash
<這個資料夾>/scripts/save-token.sh
```
它會檢查 token 並存好，顯示「✓ 已存好，你的 bot 是 @...」就成功了。

## 4. 安裝 Telegram 外掛
用 Bash 依序執行：
```bash
claude plugin install telegram@claude-plugins-official
claude plugin disable telegram@claude-plugins-official --scope user
```
第二行很重要：外掛只在 `~/.assistant/telegram` 這個資料夾啟用（安裝程式已經寫好設定）。如果每個 Claude 視窗都啟用，會有好幾個程式搶著收訊息，截圖會不見。

## 5. 啟動 Telegram 助理並配對
1. 用 Bash 執行 `tmux kill-session -t tg 2>/dev/null; zsh ~/.assistant/telegram/start.sh`，讓它用新 token 重開。
2. 請使用者在終端機執行 `tmux attach -t tg`。第一次會問「是否信任這個資料夾」，選信任。
3. 請使用者在 Telegram 傳任何一句話給自己的 bot，bot 會回一組配對碼。
4. 請使用者在剛剛 attach 的終端機裡輸入 `/telegram:access pair <配對碼>`，然後 `/telegram:access policy allowlist`（只讓已配對的人傳訊息進來）。
5. 教使用者離開：先按 Ctrl-B，放開再按 D。**不要按 Ctrl-C**（會關掉；不過 2 分鐘內也會自動重開）。

## 6. 設定通知
用 Bash 執行：
```bash
python3 ~/.assistant/notify.py chatid
python3 ~/.assistant/notify.py say "✅ 私人助理通知設定完成"
```
請使用者確認 Telegram 收到這則訊息。

## 7. 排程任務
`~/.assistant/scheduled/` 裡有三個已經填好網址的範本：`morning-sync.md`、`nightly-replan.md`、`weekly-review.md`。用排程任務工具（scheduled tasks）各建一個：
- 名稱用檔案 frontmatter 的 `name`，時間用 `schedule`（cron），內容用 frontmatter 下面的全文
- 工作資料夾設成這個資料夾
- 每天 07:30 的同步最重要：早安摘要和提醒都靠它更新

如果這個環境沒有排程任務工具，跟使用者說明：通知照樣會發，但在日曆頁面上做的修改要等下次跟助理說話才會同步到提醒；可以改用 Claude 桌面版的「排程任務」功能手動建立。

## 8. 第一次同步、收尾
1. 照 `~/.assistant/rules.md` 裡「同步通知」的三步做一次（clear → db_list 讀 events 再 import → build）。
2. 告訴使用者怎麼用：
   - 在 Telegram 傳截圖或文字給 bot，助理會問幾個問題再排進日曆
   - 也可以在這個資料夾開 Claude Code 直接講
   - 建議第一件事先傳課表
   - 個人習慣寫在 `~/.assistant/personal.md`，或直接跟助理說「記住：……」
3. 提醒：Mac 要保持開機、不要睡太久，通知才會準時。
