"""SQLite storage. One connection per request, short write transactions."""
import hashlib
import hmac
import secrets
import sqlite3
import time
from pathlib import Path


def connect(path):
    db = sqlite3.connect(path, timeout=8, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db


def initialize(path):
    Path(path).parent.mkdir(exist_ok=True, parents=True)
    db = connect(path)
    try:
        db.executescript(Path(__file__).with_name("schema.sql").read_text("utf8"))
    finally:
        db.close()


def rows(db, query, *params):
    return [dict(x) for x in db.execute(query, params)]


def now():
    return int(time.time())


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    key = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**15, r=8,
                         p=1, maxmem=64*1024*1024, dklen=32)
    return salt + "." + key.hex()


def verify(password, stored):
    return hmac.compare_digest(password_hash(password, stored.split(".")[0]), stored)


def save_fact(db, uid, label, value):
    with db:
        db.execute("UPDATE facts SET active=0 WHERE uid=? AND label=? AND active=1", (uid, label))
        db.execute("INSERT INTO facts(uid,label,value,created) VALUES(?,?,?,?)",
                   (uid, label, value, now()))


def tasks(db, uid):
    return rows(db, "SELECT id,title,kind,due,done,repeat,zone FROM tasks WHERE uid=? "
                "ORDER BY done,due IS NULL,due,id", uid)


def facts(db, uid):
    return rows(db, "SELECT id,label,value,active,created FROM facts WHERE uid=? ORDER BY id DESC", uid)
