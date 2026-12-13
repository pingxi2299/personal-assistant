# 在 Claude Duet 設定 routine

先在 claude.ai 的「設定 → 技能（Skills）」上傳 `{{HOME}}/.assistant/duet/private-assistant-calendar.zip`，Duet 會沿用你帳號的技能。
然後在 Duet 裡**一則一則**傳下面三段，請它設成 routine。

---

每天 07:30，用「private-assistant-calendar」技能做「早上摘要」：讀 {{CALENDAR_URL}} 的資料庫，傳今天的早安摘要，並把今天剩下的提醒設好。

---

每天 22:30，用「private-assistant-calendar」技能做「晚上檢查與重排」：今天沒完成的工作時段，照規則移到空檔，再傳一則「🌙 今晚檢查」。這個 routine 我同意不用等我確認就可以改日曆，但只限技能裡寫的動作。

---

每週日 21:00，用「private-assistant-calendar」技能做「每週回顧」：只讀日曆資料庫，傳這週的回顧，不要寫入任何東西。

---

## 測試提醒準不準

設好之後，先傳這則試試看，看 Duet 的提醒是不是準時到：

> 5 分鐘後提醒我「測試提醒」，看你準不準時。

準的話，就可以關掉電腦上的 Telegram 提醒和排程任務（見 README「改用 Claude Duet」）。
