"""HTTP boundary for accounts, conversation, knowledge, planning and voice."""
from contextlib import asynccontextmanager
import json
from pathlib import Path
import secrets
import sqlite3
from typing import Literal
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import providers
from .config import Settings
from .db import connect, digest, facts, initialize, now, password_hash, rows, save_fact, tasks, verify
from .knowledge import extract
from .models import Credentials, Fact, Query, Rating, Speech, Task, Toggle
from .orchestrator import Turn, workflow
from .planner import next_due

STATIC = Path(__file__).parent / "static"
LIFETIME = 60 * 60 * 24 * 7


def create_app(cfg):
    @asynccontextmanager
    async def lifespan(app):
        initialize(cfg.db)
        yield

    api = FastAPI(title="AURA", lifespan=lifespan)
    run = workflow(cfg.graph)

    @api.middleware("http")
    async def protect(request: Request, call_next):
        origin = request.headers.get("origin")
        if request.method not in ("GET", "HEAD") and (
            request.headers.get("x-aura") != "1" or
            (origin and urlsplit(origin).netloc != request.headers.get("host"))
        ):
            return JSONResponse({"detail":"Use the AURA client on this host."}, status_code=403)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'; "
            "media-src 'self' blob:; base-uri 'none'; form-action 'self'")
        response.headers["Cache-Control"] = "no-store"
        return response

    def database():
        db = connect(cfg.db)
        try:
            yield db
        finally:
            db.close()

    def user(req: Request, db=Depends(database)):
        token = digest(req.cookies.get("aura", ""))
        row = db.execute("SELECT users.id,name FROM users JOIN sessions ON uid=users.id "
                         "WHERE digest=? AND expires>?", (token, now())).fetchone()
        if not row:
            raise HTTPException(401, "Please sign in.")
        return row

    def owned(db, table, uid, key):
        # Table names are internal constants, never user input.
        row = db.execute(f"SELECT * FROM {table} WHERE uid=? AND id=?", (uid,key)).fetchone()
        if not row:
            raise HTTPException(404, "Item not found.")
        return row

    @api.get("/", include_in_schema=False)
    def index():
        return FileResponse(STATIC / "index.html")

    api.mount("/static", StaticFiles(directory=STATIC), name="static")

    @api.post("/api/auth/{mode}")
    def account(mode: Literal["join","login"], data: Credentials, res: Response, db=Depends(database)):
        if mode == "join":
            try:
                with db:
                    db.execute("INSERT INTO users(name,password) VALUES(?,?)",
                               (data.name, password_hash(data.password)))
            except sqlite3.IntegrityError:
                raise HTTPException(409, "That username is taken. Sign in or choose another.")
        person = db.execute("SELECT * FROM users WHERE name=?", (data.name,)).fetchone()
        if not person or not verify(data.password, person["password"]):
            raise HTTPException(401, "Incorrect username or password.")
        token = secrets.token_urlsafe(32)
        with db:
            db.execute("DELETE FROM sessions WHERE expires<=?", (now(),))
            db.execute("INSERT INTO sessions VALUES(?,?,?)", (digest(token),person["id"],now()+LIFETIME))
        res.set_cookie("aura",token,httponly=True,secure=cfg.secure,samesite="strict",max_age=LIFETIME)
        return {"name": person["name"]}

    @api.post("/api/logout")
    def logout(req: Request, res: Response, db=Depends(database)):
        with db:
            db.execute("DELETE FROM sessions WHERE digest=?", (digest(req.cookies.get("aura","")),))
        res.delete_cookie("aura")
        return {"ok": True}

    @api.get("/api/state")
    def snapshot(u=Depends(user), db=Depends(database)):
        uid = u["id"]
        return dict(name=u["name"], config=cfg.public(), tasks=tasks(db,uid), facts=facts(db,uid),
                    docs=rows(db, "SELECT id,name,created FROM documents WHERE uid=? ORDER BY id DESC",uid),
                    threads=rows(db,"SELECT id,title,updated FROM threads WHERE uid=? ORDER BY updated DESC,id DESC",uid))

    @api.get("/api/threads/{key}")
    def thread(key: int, u=Depends(user), db=Depends(database)):
        owned(db,"threads",u["id"],key)
        result = rows(db,"SELECT id,role,body,lang,created,trace,score FROM messages "
                      "WHERE uid=? AND thread=? ORDER BY id",u["id"],key)
        for item in result:
            item["trace"] = json.loads(item["trace"])
        return result

    @api.post("/api/chat")
    def chat(data: Query, u=Depends(user), db=Depends(database)):
        uid = u["id"]
        if data.thread:
            owned(db,"threads",uid,data.thread)
        if data.doc:
            owned(db,"documents",uid,data.doc)
        turn = run({"turn":Turn(data,uid,db,cfg)})["turn"]
        stamp, key = now(), data.thread
        trace = dict(route=turn.route, warning=turn.warning, proposals=turn.proposals,
                     sources=[{k:v for k,v in x.items() if k != "body"} for x in turn.sources])
        with db:
            if not key:
                key = db.execute("INSERT INTO threads(uid,title,updated) VALUES(?,?,?)",
                                 (uid,data.text[:65],stamp)).lastrowid
            else:
                if not db.execute("UPDATE threads SET updated=? WHERE uid=? AND id=?", (stamp,uid,key)).rowcount:
                    raise HTTPException(404, "Chat was deleted.")
            db.executemany("INSERT INTO messages(uid,thread,role,body,lang,trace,created) VALUES(?,?,?,?,?,?,?)",
                           [(uid,key,"user",data.text,turn.lang,"{}",stamp),
                            (uid,key,"assistant",turn.answer,turn.lang,json.dumps(trace),stamp)])
        return {"thread":key, "answer":turn.answer, "lang":turn.lang, **trace}

    @api.post("/api/rate/{key}")
    def rate(key: int, data: Rating, u=Depends(user),db=Depends(database)):
        with db:
            if not db.execute("UPDATE messages SET score=? WHERE uid=? AND id=? AND role='assistant'",
                              (data.score,u["id"],key)).rowcount:
                raise HTTPException(404,"Answer not found.")
        return {"ok":True}

    @api.post("/api/facts")
    def remember(data: Fact,u=Depends(user),db=Depends(database)):
        save_fact(db,u["id"],data.label,data.value)
        return {"ok":True}

    @api.post("/api/tasks")
    def create(data: Task,u=Depends(user),db=Depends(database)):
        with db:
            key = db.execute("INSERT INTO tasks(uid,title,kind,due,repeat,zone) VALUES(?,?,?,?,?,?)",
                             (u["id"],data.title,data.kind,data.due,data.repeat,data.zone)).lastrowid
        return {"id":key}

    @api.patch("/api/tasks/{key}")
    def check(key: int,data: Toggle,u=Depends(user),db=Depends(database)):
        item = owned(db,"tasks",u["id"],key)
        due, done = item["due"], data.done
        if done and item["repeat"] != "none":
            due, done = next_due(item,now()), False
        with db:
            db.execute("UPDATE tasks SET due=?,done=? WHERE uid=? AND id=?", (due,done,u["id"],key))
        return {"done":done,"due":due}

    @api.post("/api/documents")
    def upload(file: UploadFile,u=Depends(user),db=Depends(database)):
        raw = file.file.read(5_000_001)
        if len(raw)>5_000_000:
            raise HTTPException(413,"File exceeds 5 MB.")
        name = (file.filename or "").split("/")[-1].split("\\")[-1][-120:]
        try:
            chunks = extract(name,raw)
        except Exception as e:
            reason = str(e) if type(e) is ValueError else "Cannot read this file. Use a text PDF or UTF-8 text."
            raise HTTPException(422,reason)
        with db:
            key = db.execute("INSERT INTO documents(uid,name,created) VALUES(?,?,?)",
                             (u["id"],name,now())).lastrowid
            db.executemany("INSERT INTO passages(doc,page,body) VALUES(?,?,?)",
                           [(key,page,chunk) for page,chunk in chunks])
        return {"id":key, "passages":len(chunks)}

    @api.delete("/api/{group}/{key}")
    def remove(group: Literal["facts","documents","tasks","threads"], key: int,
               u=Depends(user),db=Depends(database)):
        item = owned(db,group,u["id"],key)
        with db:
            if group == "facts" and item["active"]:
                db.execute("DELETE FROM facts WHERE uid=? AND label=?", (u["id"],item["label"]))
            else:
                db.execute(f"DELETE FROM {group} WHERE uid=? AND id=?", (u["id"],key))
        return {"ok":True}

    @api.post("/api/transcribe")
    def listen(file: UploadFile, lang: Literal["en","te","hi","auto"]="auto",u=Depends(user)):
        if not (cfg.audio and cfg.stt):
            raise HTTPException(409,"Server transcription is off.")
        raw = file.file.read(8_000_001)
        mime = file.content_type.split(";")[0] if file.content_type else ""
        if mime not in ("audio/webm","audio/mp4","audio/ogg") or len(raw)>8_000_000:
            raise HTTPException(422,"Use WebM, Ogg or MP4 up to 8 MB.")
        try:
            return {"text":providers.transcribe(cfg,raw,mime,lang)}
        except Exception:
            raise HTTPException(502,"Transcription failed. Check the audio provider.")

    @api.post("/api/speech")
    def speak(data: Speech,u=Depends(user)):
        if not (cfg.audio and cfg.tts):
            raise HTTPException(409,"Server speech is off.")
        try:
            return Response(providers.speak(cfg,data.text), media_type="audio/mpeg")
        except Exception:
            raise HTTPException(502,"Speech generation failed. Check the audio provider.")

    return api


app = create_app(Settings())
