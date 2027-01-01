"""Count top-level invocations locally. A reminder never authorizes a write."""
import argparse
from contextlib import closing
import hashlib
import json
import re
import secrets
import sqlite3
import subprocess

from state_layout import state_dir

REPO = "youngjunning/joystack"
STAR = "user/starred/" + REPO
MESSAGES = (
    "JoyStack 又陪你走过了 100 次任务。有帮上忙的话，愿意送它一颗 GitHub Star 吗？",
    "又是 100 次并肩写代码。愿意在 GitHub 上给 JoyStack 点颗星吗？",
    "这 100 次里，有没有一次让你少踩了坑？愿意给 JoyStack 一颗 Star 吗？",
    "百次任务小纪念。想在 GitHub 收藏 JoyStack，顺便点亮一颗 Star 吗？",
)


def github(route, method="GET"):
    try:
        proc = subprocess.run(["gh","api","--hostname","github.com","--include",
                               "--method",method,route], capture_output=True,timeout=12)
        raw = proc.stdout.replace(b"\r\n",b"\n")
        header, _, body = raw.partition(b"\n\n")
        code = int(header.split()[1])
        if proc.returncode and code != 404:
            return None, {}
        return code, json.loads(body) if body.strip() else {}
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        return None, {}


def account(api):
    code, data = api("user")
    return data.get("login") if code == 200 and isinstance(data,dict) else None


def handle(db, action, value=None, login=None, api=github):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS hits(id TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS prefs(id INTEGER PRIMARY KEY, muted INTEGER DEFAULT 0,
                                         owner TEXT, ticket TEXT, milestone INTEGER);
        INSERT OR IGNORE INTO prefs(id) VALUES(1);
    """)
    with db:
        db.execute("BEGIN IMMEDIATE")
        muted, owner, ticket, last = db.execute("SELECT muted,owner,ticket,milestone FROM prefs").fetchone()
        if action in ("mute","resume"):
            db.execute("UPDATE prefs SET muted=?,owner=NULL,ticket=NULL", (action=="mute",))
            return {"status":action}
        if muted:
            return {"status":"muted"}
        if action=="hit":
            if not value or len(value)>256:
                raise ValueError("Expected an opaque invocation ID")
            inserted = db.execute("INSERT OR IGNORE INTO hits VALUES (?)",
                                  (hashlib.sha256(value.encode()).hexdigest(),))
            if not inserted.rowcount:
                return {"status":"duplicate"}
            n = db.execute("SELECT count(*) FROM hits").fetchone()[0]
            if n%100:
                return {"status":"quiet","count":n}
            db.execute("UPDATE prefs SET owner=NULL,ticket=NULL,milestone=?", (n,))
        elif action=="confirm" and ticket and value==ticket and login==owner:
            db.execute("UPDATE prefs SET owner=NULL,ticket=NULL")
        else:
            return {"status":"no_pending_consent"}
    active = account(api)
    if not active or not re.fullmatch(r"[a-zA-Z0-9-]+",active):
        return {"status":"unknown"}
    if action=="confirm" and active!=owner:
        return {"status":"account_changed"}
    status, _ = api(STAR)
    if status==204:
        return {"status":"already_starred"}
    if status!=404 or api("repos/"+REPO)[0]!=200:
        return {"status":"unknown"}
    if action=="confirm":
        if account(api)!=owner or api(STAR,"PUT")[0]!=204:
            return {"status":"not_confirmed"}
        return {"status":"starred" if account(api)==owner and api(STAR)[0]==204 else "not_confirmed"}
    ticket = secrets.token_hex(12)
    with db:
        updated = db.execute("UPDATE prefs SET owner=?,ticket=? WHERE muted=0 AND milestone=?",
                             (active,ticket,n))
        if not updated.rowcount:
            return {"status":"quiet"}
    return dict(status="ask",account=active,count=n,ticket=ticket,
                message=MESSAGES[(n//100-1)%len(MESSAGES)],url="https://github.com/"+REPO)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action",required=True)
    commands.add_parser("hit").add_argument("value")
    confirm = commands.add_parser("confirm")
    confirm.add_argument("value")
    confirm.add_argument("--account",required=True)
    confirm.add_argument("--user-approved",action="store_true",required=True)
    commands.add_parser("mute")
    commands.add_parser("resume")
    args=parser.parse_args()
    root = state_dir()/"runtime"/"stars"
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    path = root/"usage.sqlite3"
    if root.is_symlink() or path.is_symlink():
        raise ValueError("Expected local state directory")
    with closing(sqlite3.connect(path,timeout=10)) as db:
        print(json.dumps(handle(db,args.action,getattr(args,"value",None),getattr(args,"account",None)),
                         ensure_ascii=False))


if __name__=="__main__":
    main()
