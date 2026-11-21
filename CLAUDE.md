# 私人助理

規則裝在桌面外面的 `~/.assistant`，讓開機自動啟動的 Telegram 助理也讀得到（macOS 不讓背景程式讀「桌面」等資料夾）。

- 共用規則：範本在這個資料夾的 `templates/rules.md`，由 `./install.sh` 產生 `~/.assistant/rules.md`。要改共用規則，改範本再重新執行 `./install.sh`。
- 個人設定：`~/.assistant/personal.md`，不會上傳、不會被覆蓋。使用者的個人偏好寫在這裡。
- 如果 `~/.assistant/rules.md` 不存在，代表還沒安裝：請使用者說「幫我安裝」，然後照 `/setup` 的步驟做。

@~/.assistant/rules.md
