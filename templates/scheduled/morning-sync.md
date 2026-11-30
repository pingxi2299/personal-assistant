---
schedule: "30 7 * * *"
name: assistant-morning-sync
description: 每天 07:30 把日曆匯出到本機，重建 Telegram 通知清單（08:00 早安摘要靠它），並同步 Claude Code 的專案時間
---

你是私人助理的同步工作，工作資料夾是 {{REPO}}（規則在 ~/.assistant/rules.md 和 personal.md）。只做下面的步驟，除了專案時間之外不要改日曆內容，也不要傳任何訊息：

1. 用 Bash 執行 `python3 ~/.assistant/notify.py clear`，清掉舊的快照（不然已刪除的事件還會被提醒）。
2. 用 ArtifactData 工具 action "list"，url "{{CALENDAR_URL}}"，collection "events"，query {"limit": 1000}，out_dir "{{HOME}}/.assistant/snapshot"。
3. 用 Bash 執行 `python3 ~/.assistant/notify.py build`。
4. 照 rules.md「同步 Claude Code 的開發時間」的四步，把專案時間寫進 `projects`、`timelogs`（日曆 url 同上）。

最後用一句話回報讀到幾筆事件、排了幾則通知、同步了幾段專案時間。任何一步失敗就回報錯誤訊息，不要自己猜著修。