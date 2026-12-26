#!/usr/bin/env python3
"""私人助理的 Telegram 通知。

  notify.py clear                 刪掉舊的日曆快照（匯出前先跑，避免已刪事件還被提醒）
  notify.py import                從標準輸入讀日曆的 events（db_list 的結果：JSON 陣列或一行一筆），存成快照
  notify.py build [SNAPSHOT_DIR]  由日曆快照產生「待發通知清單」(queue.json)
  notify.py send                  發出已到時間的通知（launchd 每分鐘跑一次，不用 Claude）
  notify.py say "文字"            立刻傳一則訊息（給排程任務用：重排結果、每週回顧）
  notify.py chatid                把你的 chat id 存進設定檔（取自 Telegram 配對名單，或 bot 收到的訊息）
  notify.py preview [N]           印出接下來 N 則（預設 20）會發的通知，不發送

設定檔：~/.config/assistant/telegram.env
  TELEGRAM_BOT_TOKEN=...
  TELEGRAM_CHAT_ID=...
"""
import fcntl, json, os, sys, urllib.parse, urllib.request
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

# 資料放在 ~/.assistant：launchd 讀不到受 macOS 保護的「桌面」資料夾
DATA = Path.home() / ".assistant"
DATA.mkdir(exist_ok=True)
CONFIG = DATA / "config.json"   # install.sh 寫入：{"tz": "Asia/Taipei"}
try:
    TZ = ZoneInfo(json.loads(CONFIG.read_text()).get("tz") or "Asia/Taipei")
except (FileNotFoundError, json.JSONDecodeError):
    TZ = ZoneInfo("Asia/Taipei")
QUEUE = DATA / "queue.json"
LOCK = DATA / ".queue.lock"
SNAPSHOT = DATA / "snapshot"
ENV = Path.home() / ".config" / "assistant" / "telegram.env"
ACCESS = Path.home() / ".claude" / "channels" / "telegram" / "access.json"

DAYS_AHEAD = 8          # 只排未來 8 天的通知
STALE_MIN = 30          # 超過預定時間 30 分鐘還沒發（例如 Mac 在睡）就跳過
BLOCK_LEAD = 10         # 工作時段前 10 分鐘
FIXED_LEAD = 30         # 定時事件預設前 30 分鐘（事件可用 remindMin 覆寫）
DIGEST_AT = "08:00"
DDL_EVE_AT = "20:00"    # 截止前一天 20:00
DDL_LEAD_H = 3          # 截止前 3 小時
WD = "一二三四五六日"
CAT = {"course": "課程", "work": "工作", "project": "專題", "personal": "個人", "fun": "娛樂"}


# ---------- 基本工具 ----------
def now():
    return datetime.now(TZ)

def load_env():
    env = {}
    if ENV.exists():
        for line in ENV.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env

def save_env(env):
    ENV.parent.mkdir(parents=True, exist_ok=True)
    ENV.write_text("".join(f"{k}={v}\n" for k, v in env.items()))
    os.chmod(ENV, 0o600)

@contextmanager
def locked():
    with open(LOCK, "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)

def read_queue():
    try:
        return json.loads(QUEUE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return []

def write_queue(items):
    tmp = QUEUE.with_suffix(".tmp")
    tmp.write_text(json.dumps(items, ensure_ascii=False, indent=1))
    tmp.replace(QUEUE)

def tg(method, **params):
    env = load_env()
    token = env.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise SystemExit(f"找不到 bot token，請寫進 {ENV}")
    data = urllib.parse.urlencode(params).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{token}/{method}", data=data)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read())

def send_text(text):
    chat = load_env().get("TELEGRAM_CHAT_ID")
    if not chat:
        raise SystemExit("還沒有 chat id：先在 Telegram 傳任何訊息給你的 bot，再跑 notify.py chatid")
    return tg("sendMessage", chat_id=chat, text=text, disable_web_page_preview="true")


# ---------- 讀日曆快照 ----------
def load_events(snap_dir):
    """讀 notify.py import 存的 events/*.json。"""
    events = []
    for p in sorted((Path(snap_dir) / "events").glob("*.json")):
        raw = json.loads(p.read_text())
        doc = raw.get("data") if isinstance(raw.get("data"), dict) else raw
        doc = dict(doc)
        doc.setdefault("id", raw.get("id") or p.stem)
        events.append(doc)
    return events

def occurs_on(ev, d):
    ds = d.isoformat()
    if not ev.get("date"):
        return False
    rep = ev.get("repeat") or {}
    if not rep.get("weekly"):
        return ev["date"] == ds
    if ds < ev["date"] or (rep.get("until") and ds > rep["until"]) or ds in (rep.get("skip") or []):
        return False
    return date.fromisoformat(ev["date"]).weekday() == d.weekday()

def at(d, hhmm):
    h, m = map(int, hhmm.split(":"))
    return datetime(d.year, d.month, d.day, h, m, tzinfo=TZ)

def md(d):
    return f"{d.month}/{d.day}（{WD[d.weekday()]}）"

def items_on(events, d):
    out = [e for e in events if occurs_on(e, d)]
    return sorted(out, key=lambda e: (e.get("start") or "00:00", e.get("kind") != "deadline"))


# ---------- 產生通知 ----------
def line(e):
    t = e.get("start") or "整天"
    if e.get("end"):
        t += f"–{e['end']}"
    kind = e.get("kind")
    if kind == "deadline":
        return f"🔴 {t} 截止｜{e.get('title')}"
    if kind == "block":
        part = f"（第 {e['part']} 段）" if e.get("part") else ""
        return f"🛠 {t}｜{e.get('title')}{part}"
    return f"• {t}｜{e.get('title')}"

def digest(events, d):
    today = [e for e in items_on(events, d) if not (e.get("done") and e.get("kind") != "fixed")]
    soon = []
    for i in range(1, 4):
        dd = d + timedelta(days=i)
        soon += [(dd, e) for e in items_on(events, dd) if e.get("kind") == "deadline" and not e.get("done")]
    hours = sum(
        (at(d, e["end"]) - at(d, e["start"])).seconds / 3600
        for e in today if e.get("kind") == "block" and e.get("start") and e.get("end"))
    msg = [f"☀️ 早安！{md(d)} 的安排"]
    msg += [line(e) for e in today] or ["今天沒有安排。"]
    if hours:
        msg.append(f"任務時段共 {hours:g} 小時")
    if soon:
        msg.append("\n📅 3 天內截止")
        msg += [f"{md(dd)} {e.get('start') or ''} {e.get('title')}" for dd, e in soon]
    return "\n".join(msg)

def build_items(events, start=None):
    start = start or now()
    items = []
    def add(key, when, text):
        if when >= start - timedelta(minutes=STALE_MIN):
            items.append({"id": f"{key}@{when.isoformat()}", "at": when.isoformat(), "text": text})
    for i in range(DAYS_AHEAD):
        d = start.date() + timedelta(days=i)
        add(f"digest:{d}", at(d, DIGEST_AT), digest(events, d))
        for e in items_on(events, d):
            if e.get("done") and not (e.get("repeat") or {}).get("weekly"):
                continue
            kind, s = e.get("kind"), e.get("start")
            title = e.get("title") or "(未命名)"
            if kind == "block" and s:
                part = f"（第 {e['part']} 段）" if e.get("part") else ""
                add(f"{e['id']}:{d}:block", at(d, s) - timedelta(minutes=BLOCK_LEAD),
                    f"⏰ {BLOCK_LEAD} 分鐘後開始：{title}{part}\n{s}–{e.get('end') or ''}")
            elif kind == "deadline":
                due = at(d, s or "23:59")
                add(f"{e['id']}:{d}:eve", at(d - timedelta(days=1), DDL_EVE_AT),
                    f"📌 明天 {s or '23:59'} 截止：{title}")
                add(f"{e['id']}:{d}:3h", due - timedelta(hours=DDL_LEAD_H),
                    f"🚨 {DDL_LEAD_H} 小時後截止（{s or '23:59'}）：{title}")
            elif kind == "fixed" and s and e.get("cat") != "course":
                lead = int(e.get("remindMin") or FIXED_LEAD)
                if lead < 0:  # remindMin 負數 = 不提醒
                    continue
                place = f"\n📍 {e['place']}" if e.get("place") else ""
                add(f"{e['id']}:{d}:fixed", at(d, s) - timedelta(minutes=lead),
                    f"🔔 {lead} 分鐘後：{title}（{s}）{place}")
    return sorted(items, key=lambda x: x["at"])


# ---------- 指令 ----------
def cmd_build(snap_dir=SNAPSHOT):
    events = load_events(snap_dir)
    fresh = build_items(events)
    with locked():
        old = {x["id"]: x for x in read_queue()}
        for x in fresh:
            if x["id"] in old and old[x["id"]].get("status"):
                x["status"] = old[x["id"]]["status"]
        write_queue(fresh)
    pending = sum(1 for x in fresh if not x.get("status"))
    print(f"讀到 {len(events)} 筆事件，排了 {len(fresh)} 則通知（待發 {pending} 則）")

MISSED_MAX_H = 24       # 超過 24 小時的就不提了

def cmd_send():
    t = now()
    with locked():
        items = read_queue()
        changed = False
        missed = []
        for x in items:
            if x.get("status"):
                continue
            when = datetime.fromisoformat(x["at"])
            if when > t:
                continue
            late = t - when
            if late > timedelta(hours=MISSED_MAX_H):
                x["status"] = "skipped"
                changed = True
            elif late > timedelta(minutes=STALE_MIN):
                missed.append(x)  # 電腦睡著時錯過的，等一下合併成一則
            else:
                try:
                    send_text(x["text"])
                    x["status"] = "sent"
                    changed = True
                except Exception as err:  # 網路斷了就下一分鐘再試
                    print(f"{t:%m-%d %H:%M} 發送失敗：{err}", file=sys.stderr)
        if missed:
            lines = ["⚠️ 電腦剛才睡著，錯過了這些提醒："]
            for x in missed:
                when = datetime.fromisoformat(x["at"])
                lines.append(f"• {when:%m/%d %H:%M} {x['text'].splitlines()[0]}")
            try:
                send_text("\n".join(lines))
                for x in missed:
                    x["status"] = "missed"
                changed = True
            except Exception as err:
                print(f"{t:%m-%d %H:%M} 錯過通知摘要發送失敗：{err}", file=sys.stderr)
        if changed:
            write_queue(items)

def cmd_say(text):
    send_text(text)
    print("已送出")

def cmd_chatid():
    # 已經用 Telegram 外掛配對過：私訊的 chat id 就是配對的使用者 id
    try:
        allow = json.loads(ACCESS.read_text()).get("allowFrom") or []
    except (FileNotFoundError, json.JSONDecodeError):
        allow = []
    if len(allow) == 1:
        env = load_env()
        env["TELEGRAM_CHAT_ID"] = str(allow[0])
        save_env(env)
        print("chat id 已存好（取自 Telegram 配對名單）")
        return
    res = tg("getUpdates")
    chats = {u["message"]["chat"]["id"]: u["message"]["chat"].get("first_name", "")
             for u in res.get("result", []) if "message" in u}
    if not chats:
        raise SystemExit("bot 還沒收到訊息：先在 Telegram 傳一句話給你的 bot，再跑一次")
    if len(chats) > 1:
        raise SystemExit(f"bot 收到不只一個人的訊息，請手動選一個：{list(chats)}")
    env = load_env()
    env["TELEGRAM_CHAT_ID"] = str(next(iter(chats)))
    save_env(env)
    print("chat id 已存好")

def cmd_clear():
    n = 0
    for p in (SNAPSHOT / "events").glob("*.json"):
        p.unlink()
        n += 1
    print(f"清掉 {n} 個舊快照檔")

def cmd_import():
    """把 db_list 讀到的 events 存成快照檔。每筆可以是 {"id", "data": {...}}，也可以是帶 id 的事件本身。"""
    raw = sys.stdin.read().strip()
    if not raw:
        raise SystemExit("沒有收到資料：把 db_list 讀到的 events 用 <<'EOF' 傳進來")
    try:
        rows = json.loads(raw)
        rows = rows if isinstance(rows, list) else [rows]
    except json.JSONDecodeError:
        rows = [json.loads(line) for line in raw.splitlines() if line.strip().startswith("{")]
    out = SNAPSHOT / "events"
    out.mkdir(parents=True, exist_ok=True)
    n = 0
    for r in rows:
        doc = r.get("data") if isinstance(r.get("data"), dict) else r
        eid = r.get("id") or doc.get("id")
        if not eid or "/" in eid:
            continue
        (out / f"{eid}.json").write_text(json.dumps({"id": eid, "data": doc}, ensure_ascii=False))
        n += 1
    print(f"存了 {n} 筆事件快照")

def cmd_preview(n=20):
    for x in [x for x in read_queue() if not x.get("status")][: int(n)]:
        print(f"--- {x['at'][:16]}\n{x['text']}")

if __name__ == "__main__":
    args = sys.argv[1:] or ["help"]
    cmds = {"clear": cmd_clear, "import": cmd_import, "build": cmd_build, "send": cmd_send, "say": cmd_say, "chatid": cmd_chatid, "preview": cmd_preview}
    if args[0] not in cmds:
        print(__doc__)
        sys.exit(1)
    cmds[args[0]](*args[1:])
