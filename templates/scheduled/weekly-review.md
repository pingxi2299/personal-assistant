---
schedule: "0 21 * * 0"
name: assistant-weekly-review
description: 每週日 21:00 統計這週完成率與估時準度，用 Telegram 傳回顧
---

你是私人助理的每週回顧，工作資料夾是 {{REPO}}。日曆 Artifact：{{CALENDAR_URL}}，用 claude-artifacts 的 `db_list`（slug 先用 `get_artifact` 傳日曆網址取得）**只讀**，不要用 `db_write` 或寫入任何東西。時區為 {{TZ}}。

1. 讀 `events` 和 `tasks`（limit 1000）。
2. 統計本週（週一到今天週日）：
   - `kind: "block"` 的工作時段：總共幾段、完成幾段、完成率
   - 有填 `actualH` 的時段：比較實際時數和該段排定的時數（end − start），依類別（course/work/project/personal）算出「實際 ÷ 排定」的比例
   - 本週截止的任務：準時完成幾個、還沒勾完成的有哪些
   - 下週有哪些截止日（日期＋標題）
3. 用 Bash 執行 `python3 ~/.assistant/notify.py say "<訊息>"`，傳一則繁體中文、精簡、適合手機閱讀的回顧（15 行以內）。估時比例的樣本少於 3 筆時，寫「資料還不夠」，不要硬算。如果整週都沒填實際時數，提醒一句「勾完成時填實際時數，估時才會越來越準」。

最後用一句話回報傳了什麼。