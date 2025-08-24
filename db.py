import sqlite3, time, threading
from contextlib import contextmanager

DB_PATH = "perma_mail.db"
_lock = threading.RLock()

def init_db():
    with sqlite3.connect(DB_PATH) as con:
        c = con.cursor()
        c.execute('CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, created_at INTEGER, banned INTEGER DEFAULT 0, is_admin INTEGER DEFAULT 0)')
        c.execute('CREATE TABLE IF NOT EXISTS mailboxes (id INTEGER PRIMARY KEY AUTOINCREMENT, address TEXT UNIQUE, local TEXT, domain TEXT, owner_id INTEGER, created_at INTEGER, deleted_at INTEGER, last_uid TEXT)')
        c.execute('CREATE TABLE IF NOT EXISTS ratelimit (user_id INTEGER PRIMARY KEY, window_start INTEGER, tokens INTEGER)')
        c.execute('CREATE TABLE IF NOT EXISTS otp_daily (user_id INTEGER, ymd TEXT, count INTEGER, PRIMARY KEY(user_id, ymd))')
        con.commit()

@contextmanager
def db():
    with _lock:
        con = sqlite3.connect(DB_PATH)
        try:
            yield con
            con.commit()
        finally:
            con.close()

def ensure_user(uid:int):
    now = int(time.time())
    with db() as con:
        con.execute("INSERT OR IGNORE INTO users(user_id,created_at) VALUES(?,?)",(uid,now))

def is_banned(uid:int)->bool:
    with db() as con:
        r = con.execute("SELECT banned FROM users WHERE user_id=?",(uid,)).fetchone()
    return bool(r and r[0])

def set_ban(uid:int, banned:bool):
    ensure_user(uid)
    with db() as con:
        con.execute("UPDATE users SET banned=? WHERE user_id=?",(1 if banned else 0, uid))

def set_admin(uid:int, flag:bool):
    ensure_user(uid)
    with db() as con:
        con.execute("UPDATE users SET is_admin=? WHERE user_id=?",(1 if flag else 0, uid))

def is_admin(uid:int)->bool:
    with db() as con:
        r = con.execute("SELECT is_admin FROM users WHERE user_id=?",(uid,)).fetchone()
    return bool(r and r[0])

def ratelimit_take(uid:int, refill:int=20)->bool:
    now = int(time.time())
    win = now // 60
    with db() as con:
        r = con.execute("SELECT window_start,tokens FROM ratelimit WHERE user_id=?", (uid,)).fetchone()
        if not r or r[0] != win:
            con.execute("INSERT OR REPLACE INTO ratelimit(user_id,window_start,tokens) VALUES(?,?,?)",
                        (uid, win, max(0, refill-1)))
            return True
        if r[1] <= 0:
            return False
        con.execute("UPDATE ratelimit SET tokens=tokens-1 WHERE user_id=?", (uid,))
        return True

def make_address(local:str, domain:str)->str:
    return f"{local}@{domain}".lower()

def save_mailbox(local:str, domain:str, owner:int):
    address = make_address(local, domain)
    now = int(time.time())
    with db() as con:
        cur = con.cursor()
        cur.execute("INSERT INTO mailboxes(address,local,domain,owner_id,created_at,deleted_at,last_uid) VALUES(?,?,?,?,?,?,?)",
                    (address, local, domain, owner, now, None, None))
        return cur.lastrowid, address

def get_mailbox_by_id(mid:int):
    with db() as con:
        r = con.execute("SELECT id,address,local,domain,owner_id,created_at,deleted_at,last_uid FROM mailboxes WHERE id=?", (mid,)).fetchone()
    if not r: return None
    return {"id":r[0],"address":r[1],"local":r[2],"domain":r[3],"owner_id":r[4],"created_at":r[5],"deleted_at":r[6],"last_uid":r[7]}

def list_mailboxes(uid:int, limit:int=50):
    with db() as con:
        rows = con.execute("SELECT id,address,created_at FROM mailboxes WHERE owner_id=? AND deleted_at IS NULL ORDER BY created_at DESC LIMIT ?",(uid,limit)).fetchall()
    return [{"id":i,"address":a,"created_at":t} for i,a,t in rows]

def soft_delete(mid:int, uid:int)->tuple[bool,str]:
    m = get_mailbox_by_id(mid)
    if not m or m["owner_id"] != uid:
        return False, ""
    now = int(time.time())
    with db() as con:
        con.execute("UPDATE mailboxes SET owner_id=NULL, deleted_at=? WHERE id=?", (now, mid))
    return True, m["address"]

def set_last_uid(address:str, uidv:str):
    with db() as con:
        con.execute("UPDATE mailboxes SET last_uid=? WHERE address=?", (uidv, address.lower()))

def get_last_uid(address:str):
    with db() as con:
        r = con.execute("SELECT last_uid FROM mailboxes WHERE address=?", (address.lower(),)).fetchone()
    return r[0] if r else None

def log_otp(uid:int, n:int=1):
    ymd = time.strftime("%Y-%m-%d", time.gmtime())
    with db() as con:
        con.execute("INSERT OR IGNORE INTO otp_daily(user_id,ymd,count) VALUES(?,?,0)", (uid, ymd))
        con.execute("UPDATE otp_daily SET count=count+? WHERE user_id=? AND ymd=?", (n, uid, ymd))

def top_otp(ymd:str, limit:int=10):
    with db() as con:
        rows = con.execute("SELECT user_id,count FROM otp_daily WHERE ymd=? ORDER BY count DESC LIMIT ?", (ymd, limit)).fetchall()
    return rows
