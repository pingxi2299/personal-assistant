#!/usr/bin/env python3
"""記錄你用 Claude Code 開發專案的時間。

  track.py log            Claude Code 的 hook 呼叫：從 stdin 讀事件，記下「時間、資料夾、session」
  track.py export         把已經結束的工作時段整理成 JSON（給排程任務寫進日曆的 timelogs）
  track.py mark ID...     標記這些時段已經寫進日曆，下次 export 不再出現
  track.py preview        印出還沒寫進日曆的時段

只記時間點和資料夾，不記你打的內容。
時段的算法：從你送出訊息到 Claude 回完，算連續在做；同一個資料夾裡相隔不超過 20 分鐘的接成同一段；
最後一個事件過了 30 分鐘還沒有新事件，這段才算結束、可以匯出。
私人助理自己的排程任務、Telegram 助理、暫存資料夾都不算。
"""
import hashlib, json, os, sys, time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

DATA = Path(os.environ.get("ASSISTANT_DATA") or Path.home() / ".assistant")
LOG = DATA / "claude-activity.jsonl"
DONE = DATA / "track-exported.json"
CONFIG = DATA / "config.json"
GAP = 20 * 60          # 相隔超過 20 分鐘就分成兩段
CLOSED_AFTER = 30 * 60  # 最後一個事件 30 分鐘後，這段才算結束
KEEP_DAYS = 14
AUTOMATED = "你是私人助理的"  # 私人助理排程任務的開頭

try:
    TZ = ZoneInfo(json.loads(CONFIG.read_text()).get("tz") or "Asia/Taipei")
except (FileNotFoundError, json.JSONDecodeError):
    TZ = ZoneInfo("Asia/Taipei")

HOME = str(Path.home())
IGNORE = [HOME + "/.assistant", str(DATA), "/private/tmp", "/tmp", "/var/folders", HOME + "/Library"]


def ignored(cwd):
    if not cwd or cwd.rstrip("/") == HOME:
        return True
    return any(cwd == p or cwd.startswith(p + "/") for p in IGNORE)


def cmd_log():
    try:
        ev = json.load(sys.stdin)
    except Exception:
        return
    cwd = ev.get("cwd") or os.getcwd()
    rec = {"t": int(time.time()), "s": ev.get("session_id", ""), "cwd": cwd, "e": ev.get("hook_event_name", "")}
    # a scheduled task of the assistant itself is not your work: flag it, never store the prompt
    if rec["e"] == "UserPromptSubmit" and str(ev.get("prompt", "")).lstrip().startswith(AUTOMATED):
        rec["auto"] = True
    DATA.mkdir(exist_ok=True)
    with open(LOG, "a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def read_events():
    out = []
    try:
        for line in LOG.read_text().splitlines():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    except FileNotFoundError:
        pass
    return out


def sessions():
    """Closed work periods per folder, overlapping sessions merged.
    A request and the reply that finishes it (UserPromptSubmit -> Stop) count as one
    continuous stretch however long Claude worked; stretches less than 20 minutes apart join."""
    evs = read_events()
    now = time.time()
    auto = {e["s"] for e in evs if e.get("auto")}
    spans = {}   # cwd -> [(start, end)]
    open_at = {}  # session -> time of its unanswered prompt
    for e in sorted(evs, key=lambda e: e["t"]):
        if e["s"] in auto or ignored(e.get("cwd")) or e["t"] < now - KEEP_DAYS * 86400:
            continue
        key = (e["s"], e["cwd"])
        if e.get("e") == "UserPromptSubmit":
            open_at.setdefault(key, e["t"])
            spans.setdefault(e["cwd"], []).append((e["t"], e["t"]))
        elif e.get("e") == "Stop" and key in open_at:
            spans.setdefault(e["cwd"], []).append((open_at.pop(key), e["t"]))
        else:
            spans.setdefault(e["cwd"], []).append((e["t"], e["t"]))
    out = []
    for cwd, iv in spans.items():
        iv.sort()
        start, end = iv[0]
        merged = []
        for a, b in iv[1:]:
            if a - end <= GAP:
                end = max(end, b)
            else:
                merged.append((start, end)); start, end = a, b
        merged.append((start, end))
        # a prompt still waiting for its reply (less than 6 hours old) keeps its stretch open
        waiting = [t for (s, c), t in open_at.items() if c == cwd and now - t < 6 * 3600]
        for a, b in merged:
            if any(a <= t <= b for t in waiting):
                continue
            if now - b >= CLOSED_AFTER and b - a >= 60:
                out.append(period(cwd, a, b))
    return sorted(out, key=lambda x: (x["date"], x["start"]))


def period(cwd, a, b):
    da, db = datetime.fromtimestamp(a, TZ), datetime.fromtimestamp(b, TZ)
    if db.date() != da.date():  # crosses midnight: end the day at 23:59
        db = da.replace(hour=23, minute=59)
    pid = "cc-" + hashlib.sha1(f"{cwd}|{a}".encode()).hexdigest()[:12]
    return {"id": pid, "cwd": cwd, "date": da.strftime("%Y-%m-%d"), "start": da.strftime("%H:%M"),
            "end": db.strftime("%H:%M"), "hours": round((db - da).total_seconds() / 3600, 2)}


def exported():
    try:
        return set(json.loads(DONE.read_text()))
    except (FileNotFoundError, json.JSONDecodeError):
        return set()


def cmd_export():
    done = exported()
    print(json.dumps([p for p in sessions() if p["id"] not in done], ensure_ascii=False, indent=1))


def cmd_mark(*ids):
    done = exported() | set(ids)
    DONE.write_text(json.dumps(sorted(done)))
    # keep the activity log short
    cutoff = time.time() - KEEP_DAYS * 86400
    evs = [e for e in read_events() if e["t"] >= cutoff]
    LOG.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in evs))
    print(f"已標記 {len(ids)} 段")


def cmd_preview():
    done = exported()
    for p in sessions():
        flag = "（已寫入）" if p["id"] in done else ""
        print(f"{p['date']} {p['start']}–{p['end']}  {p['hours']:>5} 小時  {p['cwd']}{flag}")


if __name__ == "__main__":
    args = sys.argv[1:] or ["help"]
    cmds = {"log": cmd_log, "export": cmd_export, "mark": cmd_mark, "preview": cmd_preview}
    if args[0] not in cmds:
        print(__doc__)
        sys.exit(1)
    cmds[args[0]](*args[1:])
