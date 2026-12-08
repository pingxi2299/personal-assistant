---
schedule: "30 22 * * *"
name: assistant-nightly-replan
description: 每天 22:30 檢查今天沒完成的工作時段，自動挪到空檔，用 Telegram 回報，並重建通知清單
---

你是私人助理的晚間檢查，工作資料夾是 {{REPO}}。先讀 ~/.assistant/rules.md 和 ~/.assistant/personal.md，排程規則（可用時間、每天上限、優先順序、常翹的課等）一律以它為準。日曆 Artifact：{{CALENDAR_URL}}，照 rules.md 用 claude-artifacts 的資料庫工具讀寫（`db_list` 讀、`db_write` 寫）。時區為 {{TZ}}。

使用者已經事先同意：這個晚間檢查**不用等確認**，可以直接寫入，但只限下面描述的動作。

1. 讀 `events`（query limit 1000）。找出**今天**（以及昨天以前、還沒過截止日的）`kind: "block"` 且 `done` 不是 true 的工作時段。
2. 每一段沒完成的時段：
   - 依照 rules.md 和 personal.md 的排程規則，在「明天起到該任務截止日前一天」之間找空檔，要避開課程、定時事件和其他時段。**只用空檔，絕對不動其他已排好的事件。**如果截止日就是明天，可以排到截止當天、截止時間前。
   - 塞得下：用 `db_write` 的 `update`（帶 `ifVersion`）改那一筆的 `date`/`start`/`end`，並在 `note` 後面加上「（M/D 未完成，自動移過來）」。
   - 塞不下：不要動，記下「還缺幾小時」。
   - 如果該任務的截止日已過，不要動，只記下來。
   - 如果同一個 taskId 的 deadline 已經是 done: true，代表整個任務做完了：把這段也標成 done: true，不要重排。
3. 如果有任何移動或塞不下的情況，用 Bash 執行 `python3 ~/.assistant/notify.py say "<訊息>"` 傳一則繁體中文訊息，例如：
   「🌙 今晚檢查：\n✅ 移動：作業 HW5 第 2/2 段 → 11/21（六）13:00–16:00\n⚠️ 塞不下：期末報告 還缺 2 小時，明天找助理 session 討論」
   全部都完成就傳一則簡短的「🌙 今天的工作時段都完成了，辛苦了！」
4. 重建通知：`python3 ~/.assistant/notify.py clear`，再用 `db_list` 讀 events（`limit: 1000`），把文件傳給 `python3 ~/.assistant/notify.py import <<'EOF'` …每筆一行… `EOF`（今天以前的非重複事件可以省略），然後 `python3 ~/.assistant/notify.py build`。
5. 照 ~/.assistant/rules.md「同步 Claude Code 的開發時間」的四步，同步專案時間。

最後用兩三句話回報做了什麼。不要新增或刪除任何事件，也不要改 tasks 集合（專案時間的同步除外）。如果 `notify.py say` 回報找不到 token 或 chat id，就跳過傳訊，只做其他步驟。