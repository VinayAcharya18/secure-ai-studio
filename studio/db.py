"""Transactional SQL queue with SQLite evaluation and PostgreSQL deployment adapters."""
import os, sqlite3, time, uuid, json
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL, password TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'user');
CREATE TABLE IF NOT EXISTS accounts(owner TEXT PRIMARY KEY REFERENCES users(id), balance INTEGER NOT NULL CHECK(balance>=0), reserved INTEGER NOT NULL DEFAULT 0 CHECK(reserved>=0 AND reserved<=balance));
CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES users(id), expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES users(id), idem TEXT NOT NULL, prompt TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('queued','running','succeeded','failed')), attempt INTEGER NOT NULL DEFAULT 0, ready REAL NOT NULL, lease REAL, lease_token TEXT, created REAL NOT NULL, updated REAL NOT NULL, result TEXT, error TEXT, request_id TEXT NOT NULL, UNIQUE(owner,idem));
CREATE INDEX IF NOT EXISTS jobs_queue ON jobs(status,ready,created);
CREATE TABLE IF NOT EXISTS ledger(job_id TEXT NOT NULL REFERENCES jobs(id), owner TEXT NOT NULL REFERENCES users(id), event TEXT NOT NULL CHECK(event IN ('reserve','capture','release')), created REAL NOT NULL, PRIMARY KEY(job_id,event));
CREATE TABLE IF NOT EXISTS heartbeats(worker TEXT PRIMARY KEY, seen REAL NOT NULL);
"""
def sql(c, query, args=()):
    return c.execute(query.replace("?", "%s") if os.getenv("DATABASE_URL") else query, args)
def lock():
    return " FOR UPDATE" if os.getenv("DATABASE_URL") else ""
def now(): return time.time()
def uid(): return str(uuid.uuid4())
def db_path(): return Path(os.getenv("SQLITE_PATH","data/studio.db"))

@contextmanager
def tx(owner=None, write=True, observer=False):
    url=os.getenv("OBSERVER_DATABASE_URL") if observer else None
    url=url or os.getenv("DATABASE_URL")
    if url:
        import psycopg
        from psycopg.rows import dict_row
        c=psycopg.connect(url,row_factory=dict_row)
    else:
        path=db_path(); path.parent.mkdir(parents=True,exist_ok=True)
        c=sqlite3.connect(path,timeout=30,isolation_level=None)
        c.row_factory=sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("PRAGMA busy_timeout=30000")
    try:
        if not url: c.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        if url and owner: sql(c,"SELECT set_config('app.owner', ?, true)",(owner,))
        yield c
        c.commit()
    except BaseException:
        c.rollback(); raise
    finally: c.close()

def initialize():
    if os.getenv("DATABASE_URL"): return
    path=db_path(); path.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(path,timeout=30)
    try:
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript(SCHEMA)
    finally: c.close()

def register(email,password,role="user",credits=100):
    owner=uid()
    with tx(owner) as c:
        if role=="user":
            sql(c,"INSERT INTO users(id,email,password) VALUES(?,?,?)",(owner,email,password))
        else:
            if os.getenv("DATABASE_URL"):raise ValueError("Privileged roles must be assigned by database administrator")
            sql(c,"INSERT INTO users(id,email,password,role) VALUES(?,?,?,?)",(owner,email,password,role))
        sql(c,"INSERT INTO accounts(owner,balance,reserved) VALUES(?,?,0)",(owner,credits))
    return owner

def account(owner):
    with tx(owner,False) as c:
        row=sql(c,"SELECT balance,reserved FROM accounts WHERE owner=?",(owner,)).fetchone()
        return {"balance":row["balance"],"reserved":row["reserved"],"available":row["balance"]-row["reserved"]}

def submit(owner,idem,prompt,request_id):
    with tx(owner) as c:
        a=sql(c,"SELECT balance,reserved FROM accounts WHERE owner=?"+lock(),(owner,)).fetchone()
        existing=sql(c,"SELECT id,prompt,status FROM jobs WHERE owner=? AND idem=?",(owner,idem)).fetchone()
        if existing:
            if existing["prompt"]!=prompt: raise ValueError("Idempotency key already used for different input")
            return existing["id"],False
        if not a or a["balance"]-a["reserved"]<1: raise ValueError("Insufficient available credits")
        j,t=uid(),now()
        sql(c,"UPDATE accounts SET reserved=reserved+1 WHERE owner=?",(owner,))
        sql(c,"INSERT INTO jobs(id,owner,idem,prompt,status,ready,created,updated,request_id) VALUES(?,?,?,?,'queued',?,?,?,?)",(j,owner,idem,prompt,t,t,t,request_id))
        sql(c,"INSERT INTO ledger(job_id,owner,event,created) VALUES(?,?,'reserve',?)",(j,owner,t))
        return j,True

def lookup(owner,j):
    with tx(owner,False) as c:
        r=sql(c,"SELECT id,status,attempt,created,updated,error,result,request_id FROM jobs WHERE owner=? AND id=?",(owner,j)).fetchone()
        return dict(r) if r else None

def list_jobs(owner):
    with tx(owner,False) as c:
        return [dict(r) for r in sql(c,"SELECT id,status,attempt,created,updated FROM jobs WHERE owner=? ORDER BY created DESC LIMIT 50",(owner,)).fetchall()]

def heartbeat(worker):
    with tx() as c:
        sql(c,"INSERT INTO heartbeats(worker,seen) VALUES(?,?) ON CONFLICT(worker) DO UPDATE SET seen=excluded.seen",(worker,now()))

def claim():
    with tx() as c:
        suffix=" FOR UPDATE SKIP LOCKED" if os.getenv("DATABASE_URL") else ""
        r=sql(c,"SELECT * FROM jobs WHERE status='queued' AND ready<=? ORDER BY created LIMIT 1"+suffix,(now(),)).fetchone()
        if not r:return None
        token=uid()
        sql(c,"UPDATE jobs SET status='running',attempt=attempt+1,lease=?,lease_token=?,updated=? WHERE id=?",(now()+float(os.getenv("LEASE_SECONDS","120")),token,now(),r["id"]))
        return dict(r)|{"attempt":r["attempt"]+1,"lease_token":token}

def settle(c,r,success,result=None,error=None):
    t=now(); owner=r["owner"]; j=r["id"]
    sql(c,"UPDATE accounts SET balance=balance-?,reserved=reserved-1 WHERE owner=?",(int(success),owner))
    sql(c,"INSERT INTO ledger(job_id,owner,event,created) VALUES(?,?,?,?)",(j,owner,"capture" if success else "release",t))
    sql(c,"UPDATE jobs SET status=?,result=?,error=?,updated=?,lease=NULL,lease_token=NULL WHERE id=?",("succeeded" if success else "failed",result,error,t,j))

def complete(job,success,result=None,error=None):
    with tx() as c:
        r=sql(c,"SELECT * FROM jobs WHERE id=?"+lock(),(job["id"],)).fetchone()
        if not r or r["status"]!="running" or r["lease_token"]!=job["lease_token"]: return False
        if not success and r["attempt"]<3:
            sql(c,"UPDATE jobs SET status='queued',ready=?,updated=?,lease=NULL,lease_token=NULL,error=? WHERE id=?",(now()+float(os.getenv("RETRY_BASE_SECONDS","2"))*2**(r["attempt"]-1),now(),error,r["id"]))
        else:settle(c,r,success,result,error)
        return True

def reconcile():
    with tx() as c:
        t=now()
        suffix=" FOR UPDATE SKIP LOCKED" if os.getenv("DATABASE_URL") else ""
        rows=sql(c,"SELECT * FROM jobs WHERE (status='running' AND lease<?) OR (status='queued' AND created<?)"+suffix,(t,t-float(os.getenv("MAX_QUEUE_AGE_SECONDS","3600")))).fetchall()
        for r in rows:
            if r["attempt"]>=3 or (r["status"]=="queued"):
                settle(c,r,False,error="Job abandoned; reservation released")
            else:
                sql(c,"UPDATE jobs SET status='queued',ready=?,updated=?,lease=NULL,lease_token=NULL,error='Lease expired' WHERE id=?",(t,t,r["id"]))
        return len(rows)

def stats():
    with tx(write=False,observer=True) as c:
        counts={r["status"]:r["n"] for r in sql(c,"SELECT status,COUNT(*) AS n FROM jobs GROUP BY status")}
        workers=sql(c,"SELECT COUNT(*) AS n FROM heartbeats WHERE seen>?",(now()-15,)).fetchone()["n"]
        oldest=sql(c,"SELECT MIN(created) AS t FROM jobs WHERE status='queued'").fetchone()["t"]
    return {s:int(counts.get(s,0)) for s in ("queued","running","succeeded","failed")}|{"workers":int(workers),"oldest_seconds":round(now()-oldest,2) if oldest else 0}
