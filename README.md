# 私人助理

把作業、報告、工作班表、搶票時間的**截圖或文字**丟給 Telegram bot，Claude 會問你幾個問題、估要花多少時間、自動排進日曆，時間到了再用 Telegram 提醒你。

- 📅 **日曆**：毛玻璃風格的網頁日曆（Claude Artifact），手機電腦都能看，可以自訂背景，視窗材質可選毛玻璃、微透、清透
- 🧠 **自動排程**：估時數、在空檔切出工作時段、DDL 前一天做完；做完記下實際時數，之後估得越來越準
- ⏱ **任務計時**：點開任務就能開始／暫停計時，完成時可以用計時的時間
- 🗂 **專案時間**：沒排進日曆的事（例如自己開發的 App）也能計時、補記；用 Claude Code 開發的時間可以自動記錄
- 🕒 **時間軸**：一天 24 小時、一格 10 分鐘的格子，依類別上色，一眼看出時間花在哪；點空格就能補記
- 📈 **復盤**：每天做了多少小時、排的工作有沒有做完
- 🔔 **Telegram 提醒**：早安摘要、工作時段開始前、截止前一天和前 3 小時
- 🌙 **每晚自動重排**：今天沒做完的時段自動挪到之後的空檔
- 📊 **每週回顧**：完成率和估時準度

## 需要準備

- 一台 **Mac**，盡量保持開機（通知和 Telegram 助理都在這台電腦上跑）
- **Claude 帳號**和 [Claude Code](https://claude.com/claude-code)（建議用 Claude 桌面版，才有排程任務功能）
- **Telegram** 帳號
- [Homebrew](https://brew.sh)（用來裝 tmux 和 bun）

## 安裝

1. 下載這個專案：
   ```bash
   git clone https://github.com/pingxi2299/personal-assistant.git ~/assistant
   ```
   > 建議不要放在「桌面」「文件」「下載」資料夾裡，macOS 會擋背景程式讀取那些地方。不過放了也沒關係，安裝程式會把要執行的東西複製到 `~/.assistant`。
2. 用 Claude Code 打開這個資料夾，說：**幫我安裝**

Claude 會帶你一步步完成：發布你自己的日曆 → 建立 Telegram bot → 配對 → 設定提醒和排程。大約 15 分鐘。

> Telegram bot token 只會在終端機輸入（`scripts/save-token.sh`），不會經過 Claude 的對話。

## 怎麼用

- **新增任務**：在 Telegram 傳截圖或文字給你的 bot。助理會問最多 3 個問題（都附建議答案），列出要排的時段，你回「好」才寫進日曆。
- **先傳課表**：助理會建每週重複的課程，之後排時段會自動避開。
- **看日曆**：打開安裝時拿到的日曆網址。手機可以加到主畫面，Mac 可以加到 Dock。
- **勾完成**：在日曆點開任務 → 標記完成，填實際時數（或用計時的時間）。
- **記錄專案時間**：在「專案」分頁新增專案，按「開始」計時或事後「補記」。專案設定資料夾、而且安裝時加了 `--track-claude` 的話，你用 Claude Code 在那個資料夾開發的時間每天會自動記進來（只記時間和資料夾，不記內容）。
- **看時間花在哪**：「時間軸」分頁一次看一天，左邊是總時數和各類別做了什麼、沒做完什麼，右邊是 24 小時的格子。計時過的任務畫在實際做的時間；點空格、或用手指（滑鼠）拖曳一段格子塗出時間，就能補記（掛在任務、專案，或直接填名稱和類別，例如讀英文），也可以在 Telegram 跟助理說「剛剛讀了一小時英文」。
- **個人習慣**：寫在 `~/.assistant/personal.md`，或直接跟助理說「記住：……」。

## 運作方式

```
Telegram ──► Telegram 助理（背景的 Claude Code，tmux session "tg"）
                 │ 讀截圖、追問、排時段
                 ▼
            日曆 Artifact（資料存在 Artifact 的資料庫）
                 │ 每天 07:30 / 每次修改後匯出
                 ▼
            ~/.assistant/queue.json ──► notify.py（launchd 每分鐘）──► Telegram 提醒
```

| 位置 | 內容 |
| --- | --- |
| `calendar.html` | 日曆頁面 |
| `notify/notify.py` | 產生並發送 Telegram 提醒（不經過 Claude，不耗 token） |
| `notify/track.py` | 記錄 Claude Code 的開發時間（選用，由 Claude Code 的 hook 呼叫） |
| `templates/` | 規則、Telegram 助理、launchd、排程任務的範本 |
| `install.sh` | 把範本填好裝到 `~/.assistant` 和 `~/Library/LaunchAgents` |
| `scripts/save-token.sh` | 安全地存 bot token |
| `.claude/skills/setup/` | 給 Claude 看的安裝步驟 |

## 更新

```bash
git pull
```
```bash
./install.sh
```
`install.sh` 會沿用上次的日曆網址和時區，不會動你的 `personal.md` 和 token。日曆頁面有更新時，請 Claude「把 calendar.html 發布到我的日曆」。

## 疑難排解

- **看 Telegram 助理在做什麼**：`tmux attach -t tg`，看完按 Ctrl-B 再按 D 離開（不要按 Ctrl-C）。
- **強制重開 Telegram 助理**：`tmux kill-session -t tg`，2 分鐘內會自動開回來。
- **傳了截圖但沒反應**：確認只有 `~/.assistant/telegram` 啟用了 Telegram 外掛（`claude plugin disable telegram@claude-plugins-official --scope user`），否則好幾個 Claude 會搶訊息。
- **預覽接下來的提醒**：`python3 ~/.assistant/notify.py preview`
- **通知錯誤紀錄**：`~/.assistant/send.err`、`~/.assistant/telegram/start.err`

## 授權

MIT License，見 [LICENSE](LICENSE)。
