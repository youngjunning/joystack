"""Local, scoped usage observations. Never store task text or infer success from silence."""
import hashlib
import json
import re
import sqlite3


def check(value, message):
    if not value:
        raise ValueError(message)


def token(text):
    check(isinstance(text, str) and re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", text), "Expected opaque ID")
    return text


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def connect(folder):
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = folder / "observations.sqlite3"
    check(not folder.is_symlink() and not path.is_symlink(), "Use private local storage")
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.executescript("""
    CREATE TABLE IF NOT EXISTS events(
      scope TEXT, uid TEXT, tree TEXT, version TEXT, passed INTEGER,
      correction INTEGER, rework INTEGER, failures INTEGER, veto INTEGER,
      PRIMARY KEY(scope,uid));
    CREATE TABLE IF NOT EXISTS late_corrections(
      scope TEXT, uid TEXT, PRIMARY KEY(scope,uid));
    CREATE TABLE IF NOT EXISTS releases(
      scope TEXT, tree TEXT, version TEXT, previous TEXT, change_id TEXT,
      PRIMARY KEY(scope,tree,version));
    CREATE TABLE IF NOT EXISTS peers(
      scope TEXT, tree TEXT, version TEXT, contributor TEXT, total INTEGER, issues INTEGER,
      PRIMARY KEY(scope,tree,version,contributor));
    CREATE TABLE IF NOT EXISTS runs(
      scope TEXT, tree TEXT, version TEXT, signature TEXT, folder TEXT, stage TEXT,
      PRIMARY KEY(scope,tree,version,signature));
    """)
    return db


def record(db, key, event):
    scope, tree, version = key
    check(set(event) == {"id","passed","corrected","revisions","failures","veto"},
          "Expected one complete outcome without task text")
    for k in ("passed","corrected","veto"):
        check(type(event[k]) is bool, "Expected observed booleans")
    for k in ("revisions","failures"):
        check(type(event[k]) is int and 0 <= event[k] <= 1000000, "Invalid counter")
    uid = digest(token(event["id"]))
    values = (scope, uid, tree, version, event["passed"], event["corrected"],
              event["revisions"] > 0, max(event["failures"], int(not event["passed"])), event["veto"])
    with db:
        db.execute("INSERT OR IGNORE INTO events VALUES (?,?,?,?,?,?,?,?,?)", values)
        saved = db.execute("SELECT * FROM events WHERE scope=? AND uid=?", (scope,uid)).fetchone()
        # Replaying the original receipt after correct() must not erase the correction.
        if tuple(saved) != values:
            late = db.execute("SELECT 1 FROM late_corrections WHERE scope=? AND uid=?",(scope,uid)).fetchone()
            check(late and tuple(saved) == (*values[:5],1,*values[6:]), "Conflicting event ID")


def ratio(n, d):
    return dict(numerator=n, denominator=d, value=round(n/d, 6) if d else None)


def correct(db, key, event_id):
    """Late user correction belongs to the original task, never a second denominator."""
    uid = digest(token(event_id))
    with db:
        db.execute("""INSERT OR IGNORE INTO late_corrections
                      SELECT scope,uid FROM events WHERE scope=? AND tree=? AND version=?
                      AND uid=? AND correction=0""", (*key,uid))
        changed = db.execute("""UPDATE events SET correction=1
                                WHERE scope=? AND tree=? AND version=? AND uid=?""",
                             (*key,uid))
        check(changed.rowcount==1,"Unknown observation for this release")


def counts(db, key):
    return db.execute("""SELECT count(*) total, total(passed) passed, total(correction) correction,
      total(rework) rework, total(failures) failures, total(veto) veto,
      total(NOT passed OR correction OR rework OR failures>0 OR veto) issues
      FROM events WHERE scope=? AND tree=? AND version=?""", key).fetchone()


def report(db, key):
    scope, tree, version = key
    stats = {k:int(v) for k,v in dict(counts(db,key)).items()}
    n, issues = stats["total"], stats["issues"]
    previous = db.execute("SELECT previous,change_id FROM releases WHERE scope=? AND tree=? AND version=?",
                          key).fetchone()
    peers, peer_tasks, peer_issues = db.execute("""SELECT count(*),coalesce(sum(total),0),coalesce(sum(issues),0)
        FROM peers WHERE scope=? AND tree=? AND version=?""", key).fetchone()
    signals = []
    if stats["correction"]:
        signals.append("correction")
    if stats["rework"]:
        signals.append("rework")
    if stats["failures"] >= 2:
        signals.append("repeated_failure")
    if peer_issues:
        signals.append("community")
    blockers = []
    if stats["veto"]:
        blockers.append("veto")
    if issues or peer_issues:
        blockers.append("observed_issue")
    prior = None
    effect = "unlinked"
    if previous:
        prior = json.loads(previous["previous"])
        effect = "insufficient"
        if n >= 5 and prior["total"] >= 5:
            delta = issues * prior["total"] - prior["issues"] * n
            effect = "lower" if delta < 0 else "higher" if delta > 0 else "unchanged"
        if issues or peer_issues:
            signals.append("recurrence")
        if n and issues * prior["total"] > prior["issues"] * n:
            signals.append("higher_issue_rate")
    if effect in ("unlinked","insufficient"):
        blockers.append("insufficient_followup")
    return dict(scope=scope, version=version, tree=tree, counts=stats, signals=signals,
                previous=prior, effect=effect, change=previous["change_id"] if previous else None,
                community=dict(contributors=peers, tasks=peer_tasks, issues=peer_issues),
                task_success=ratio(stats["passed"],n), L5=ratio(n-issues,n),
                correction_rate=ratio(stats["correction"],n), rework_rate=ratio(stats["rework"],n),
                recurrence=ratio(issues,n) if previous else ratio(0,0),
                veto=["field"] if stats["veto"] else [], blockers=blockers,
                eligible=False if issues or peer_issues else None)


def share(db, key):
    scoped = counts(db,key)
    check(scoped["total"] >= 5, "Require at least five local observations")
    return dict(scope=key[0], tree=key[1], version=key[2],
                total=scoped["total"], issues=int(scoped["issues"]))


def ingest(db, key, contributor, data):
    check(set(data)=={"scope","tree","version","total","issues"}
          and tuple(data[k] for k in ("scope","tree","version")) == key,
          "Wrong public cohort")
    n, i = data["total"], data["issues"]
    check(type(n) is type(i) is int and 5 <= n <= 1000000 and 0 <= i <= n, "Invalid totals")
    who = digest(token(contributor))
    with db:
        db.execute("BEGIN IMMEDIATE")
        old = db.execute("""SELECT total,issues FROM peers WHERE scope=? AND tree=? AND version=?
                            AND contributor=?""", (*key,who)).fetchone()
        # Earlier tasks can acquire a late correction without a new observation.
        check(not old or (n>=old["total"] and i>=old["issues"]), "Stale or conflicting summary")
        db.execute("INSERT OR REPLACE INTO peers VALUES (?,?,?,?,?,?)", (*key,who,n,i))
