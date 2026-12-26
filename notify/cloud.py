#!/usr/bin/env python3
"""雲端版的 Telegram 提醒：電腦關著也能發。給 Claude 的雲端排程每小時跑一次。

  cloud.py EVENTS_FILE            發出接下來一小時的提醒（沒有就不發）
  cloud.py EVENTS_FILE --dry-run  只印出來，不發送
  cloud.py EVENTS_FILE --at 2026-12-27T07:52  假裝現在是這個時間（只能配 --dry-run）

EVENTS_FILE 是 db_list 讀 events 存下來的檔案（一行一筆 JSON）。
環境變數：TELEGRAM_BOT_TOKEN、TELEGRAM_CHAT_ID

每次負責一個整點開始的一小時；23:00–07:00 沒有排程，由 22:52 那次一起預告。
"""
import argparse, json, os, re, sys, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import notify

NIGHT_FROM, NIGHT_TO = 23, 7


def window(t):
    """最接近的整點開始的一小時，所以排程晚到半小時內也不會漏掉。"""
    start = (t + timedelta(minutes=30)).replace(minute=0, second=0, microsecond=0)
    if start.hour >= NIGHT_FROM or start.hour < NIGHT_TO:
        day = start.date() + timedelta(days=start.hour >= NIGHT_FROM)
        return start, notify.at(day, f"{NIGHT_TO:02d}:00")
    return start, start + timedelta(hours=1)


def read_events(path):
    rows = [json.loads(x) for x in Path(path).read_text().splitlines() if x.strip().startswith("{")]
    events = [{**r["data"], "id": r["id"]} for r in rows if r.get("id") and isinstance(r.get("data"), dict)]
    if not events:
        raise SystemExit("檔案裡沒有讀到任何事件，不發送")
    return events


def absolute(text):
    """每小時才發一次，「10 分鐘後」會不準，改成只寫時間。"""
    text = re.sub(r"^⏰ \d+ 分鐘後開始：", "⏰ ", text)
    text = re.sub(r"^🔔 \d+ 分鐘後：", "🔔 ", text)
    return re.sub(r"^🚨 \d+ 小時後截止", "🚨 快截止了", text)


def messages(events, t):
    start, end = window(t)
    muted = {e["id"] for e in events if int(e.get("remindMin") or 0) < 0}  # 負數 = 不提醒
    digests, soon = [], []
    for x in notify.build_items(events, start):
        if not start <= datetime.fromisoformat(x["at"]) < end:
            continue
        key = x["id"].split("@")[0]
        if key.startswith("digest:"):
            digests.append(x["text"])
        elif not (key.endswith(":fixed") and key.split(":")[0] in muted):
            soon.append(absolute(x["text"]))
    return digests + (["接下來：\n" + "\n".join(soon)] if soon else [])


def send(text):
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat:
        raise SystemExit("雲端環境還沒設定 TELEGRAM_BOT_TOKEN 或 TELEGRAM_CHAT_ID")
    data = urllib.parse.urlencode({"chat_id": chat, "text": text, "disable_web_page_preview": "true"}).encode()
    try:
        urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data=data, timeout=20).close()
    except urllib.error.HTTPError as err:
        raise SystemExit(f"Telegram 拒絕了（HTTP {err.code}）") from None  # 不印網址，裡面有 token
    except urllib.error.URLError as err:
        raise SystemExit(f"連不到 Telegram：{err.reason}") from None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("events")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--at")
    a = p.parse_args()
    if a.at and not a.dry_run:
        p.error("--at 只能配 --dry-run")
    t = datetime.fromisoformat(a.at).replace(tzinfo=notify.TZ) if a.at else notify.now()
    out = ["☁️ " + m for m in messages(read_events(a.events), t)]
    for m in out:
        if a.dry_run:
            print(m + "\n---")
        else:
            send(m)
    print(f"{'會發' if a.dry_run else '已發'} {len(out)} 則")


if __name__ == "__main__":
    main()
