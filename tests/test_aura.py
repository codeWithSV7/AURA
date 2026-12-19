"""Run with python -m unittest discover -s tests -v. No network or API key required."""
from datetime import datetime
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from pypdf import PdfWriter

from aura.config import Settings
from aura.db import now
from aura.knowledge import extract, terms, rank
from aura.main import create_app
from aura.orchestrator import detect
from aura.planner import next_due


def response(body):
    reply = Mock()
    reply.json.return_value = {"choices":[{"message":{"content": json.dumps(body)}}]}
    return reply


class TestAssistant(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cfg = Settings(db=str(Path(temp.name)/"data.db"), base="https://chat.example/v1",
                            key="test-only", model="example", audio="https://audio.example/v1",
                            stt="transcribe", tts="speech", wiki=False, graph=False,
                            embedding="", secure=False)
        self.c = self.enterContext(TestClient(create_app(self.cfg)))
        self.c.headers["X-Aura"]="1"
        self.join("tester")

    def join(self, name):
        result = self.c.post("/api/auth/join",json={"name":name,"password":"demo-password"})
        self.assertEqual(result.status_code,200,result.text)

    def state(self):
        return self.c.get("/api/state").json()

    def chat(self,text,**kw):
        reply = self.c.post("/api/chat",json={"text":text,**kw})
        self.assertEqual(reply.status_code,200,reply.text)
        return reply.json()

    def upload(self):
        return self.c.post("/api/documents",files={"file":("course.txt",b"Quasars emit light.")}).json()["id"]

    def test_static_client(self):
        html = self.c.get("/")
        self.assertIn("app.js",html.text)
        self.assertIn("frame-ancestors",html.headers["content-security-policy"])
        for name in ["app.js","style.css","icons.js","voice.js","orb.js","mark.svg"]:
            self.assertEqual(self.c.get("/static/"+name).status_code,200)
        self.assertEqual(self.c.get("/static/../config.py").status_code,404)

    def test_auth_boundary(self):
        self.assertNotIn("test-only",str(self.state()))
        self.assertEqual(self.c.post("/api/logout",headers={"Origin":"https://other.example"}).status_code,403)
        self.c.post("/api/logout")
        self.assertEqual(self.c.get("/api/state").status_code,401)
        self.assertEqual(self.c.post("/api/auth/login",json={"name":"tester","password":"wrong-one"}).status_code,401)
        self.assertEqual(self.c.post("/api/auth/login",json={"name":"tester","password":"demo-password"}).status_code,200)
        del self.c.headers["X-Aura"]
        self.assertEqual(self.c.post("/api/logout").status_code,403)

    def test_memory_revision_across_chats(self):
        proposal = self.chat("My goal is Python")["proposals"][0]
        self.assertFalse(self.state()["facts"])
        proposal.pop("type")
        self.c.post("/api/facts",json=proposal)
        self.assertIn("Python",self.chat("నా లక్ష్యం ఏమిటి?")["answer"])
        self.c.post("/api/facts",json={"label":"goal","value":"Design"})
        self.assertNotIn("Python",self.chat("What do you know about me?")["answer"])
        self.assertIn("Design",self.chat("मेरा लक्ष्य क्या है?")["answer"])
        facts = self.state()["facts"]
        self.assertEqual([f["active"] for f in facts],[1,0])
        self.c.delete("/api/facts/"+str(facts[0]["id"]))
        self.assertFalse(self.state()["facts"])

    def test_selected_file_scope_and_deletion(self):
        doc = self.upload()
        result = self.chat("What are quasars?",doc=doc)
        self.assertEqual(result["sources"][0]["page"],1)
        self.assertIn("light",result["answer"])
        self.c.delete(f"/api/documents/{doc}")
        self.assertFalse(self.chat("Quasars")["sources"])

    def test_previous_questions_and_thread_deletion(self):
        prior = self.chat("Explain recursion.")
        self.assertIn("recursion",self.chat("What did we discuss?")["answer"])
        self.assertIn("recursion",self.chat("/recall recursion")["answer"])
        key = prior["thread"]
        self.chat("hello",thread=key)
        self.assertEqual(len(self.c.get(f"/api/threads/{key}").json()),4)
        self.c.delete(f"/api/threads/{key}")
        self.assertEqual(self.c.get(f"/api/threads/{key}").status_code,404)

    def test_owner_isolation(self):
        key = self.chat("my goal is private")["thread"]
        self.c.post("/api/facts",json={"label":"city","value":"Alpha"})
        task = self.c.post("/api/tasks",json={"title":"Private item"}).json()["id"]
        doc = self.upload()
        self.join("other")
        for resource in ["facts","threads","tasks","docs"]:
            self.assertFalse(self.state()[resource])
        self.assertEqual(self.c.get(f"/api/threads/{key}").status_code,404)
        for group, item in [("tasks",task),("documents",doc),("threads",key),("facts",1)]:
            self.assertEqual(self.c.delete(f"/api/{group}/{item}").status_code,404)
        self.assertEqual(self.c.post("/api/chat",json={"text":"Hello","doc":doc}).status_code,404)
        self.assertEqual(self.c.post("/api/chat",json={"text":"Hello","thread":key}).status_code,404)
        self.assertFalse(self.chat("Quasars")["sources"])

    def test_budget_and_brief(self):
        self.c.post("/api/tasks",json={"title":"Review Python"})
        self.c.post("/api/tasks",json={"title":"Submit report","due":now()+100})
        plan = self.chat("/plan 50 minutes")
        self.assertIn("23 min",plan["answer"])
        self.assertIn("Submit report",plan["proposals"][0]["title"])
        self.assertIn("Review Python",self.chat("आज का दिन")["answer"])
        self.assertIn("480",self.chat("/plan 10 hours")["answer"])

    def test_reminder_proposal_and_repeat(self):
        item = self.chat("remind me in 5 minutes to stretch")["proposals"][0]
        self.assertAlmostEqual(item["due"],now()+300,delta=2)
        self.assertFalse(self.state()["tasks"])
        item.pop("type")
        key = self.c.post("/api/tasks",json={**item,"repeat":"daily"}).json()["id"]
        result = self.c.patch(f"/api/tasks/{key}",json={"done":True}).json()
        self.assertFalse(result["done"])
        self.assertEqual(result["due"],item["due"]+86400)

    def test_invalid_data(self):
        for bad in [{"title":" ","kind":"goal"},{"title":"test","repeat":"daily"},
                    {"title":"test","zone":"unknown"},{"title":"test","kind":"reminder"}]:
            self.assertEqual(self.c.post("/api/tasks",json=bad).status_code,422)
        self.assertEqual(self.c.post("/api/documents",files={"file":("bad.bin",b"x")}).status_code,422)
        self.assertEqual(self.c.post("/api/chat",json={"text":"   "}).status_code,422)

    @patch("aura.providers.httpx.post")
    def test_model_privacy_and_review(self, post):
        post.return_value=response({"answer":"Okay","proposals":[
            {"type":"task","title":"Try sorting"},{"type":"email","to":"someone"},
            {"type":"memory","label":"X","value":"bad","extra":1}]})
        self.chat("Explain sorting")
        post.assert_not_called()
        result = self.chat("Explain arrays",use_model=True)
        ctx=json.loads(post.call_args.kwargs["json"]["messages"][1]["content"])
        self.assertIn("Explain sorting",str(ctx["recent"]))
        self.assertEqual(len(result["proposals"]),1)
        self.assertFalse(self.state()["tasks"])
        doc = self.upload()
        self.chat("summarize",doc=doc,use_model=True)
        ctx=json.loads(post.call_args.kwargs["json"]["messages"][1]["content"])
        self.assertEqual(set(ctx),{"sources","selected_document","request"})

    @patch("aura.providers.httpx.post")
    def test_model_failure(self,post):
        post.side_effect=RuntimeError("sensitive detail")
        result = self.chat("Explain arrays",use_model=True)
        self.assertIn("unavailable",result["warning"])
        self.assertNotIn("sensitive",str(result))

    @patch("aura.providers.httpx.post")
    def test_audio_contract(self,post):
        post.return_value.json.return_value={"text":"नमस्ते"}
        post.return_value.content=b"mock-mp3"
        transcript = self.c.post("/api/transcribe?lang=hi",files={"file":("input.webm",b"abc","audio/webm")})
        self.assertEqual(transcript.json()["text"],"नमस्ते")
        self.assertEqual(post.call_args.kwargs["data"]["language"],"hi")
        self.assertEqual(self.c.post("/api/speech",json={"text":"Hello"}).content,b"mock-mp3")

    def test_feedback(self):
        key=self.chat("hello")["thread"]
        items=self.c.get(f"/api/threads/{key}").json()
        self.assertEqual(self.c.post("/api/rate/"+str(items[0]["id"]),json={"score":1}).status_code,404)
        self.c.post("/api/rate/"+str(items[1]["id"]),json={"score":-1})
        self.assertEqual(self.c.get(f"/api/threads/{key}").json()[1]["score"],-1)


class TestComponents(unittest.TestCase):
    def test_languages(self):
        self.assertEqual(detect("Python నేర్చుకోవాలి"),"te")
        self.assertEqual(detect("क्या करना है?"),"hi")
        self.assertIn("తెలుగు",terms("తెలుగు భాష"))

    def test_local_search(self):
        parts=extract("file.md",b"notes "*240+b"quasars")
        self.assertGreater(len(parts),1)
        self.assertIn("quasars",rank("quasars",[{"body":p[1]} for p in parts])[0]["body"])

    def test_blank_pdf(self):
        w=PdfWriter()
        w.add_blank_page(width=100,height=100)
        out=BytesIO()
        w.write(out)
        with self.assertRaisesRegex(ValueError,"OCR"):
            extract("blank.pdf",out.getvalue())

    def test_dst(self):
        tz=ZoneInfo("America/New_York")
        due=int(datetime(2026,3,7,9,tzinfo=tz).timestamp())
        tomorrow=next_due({"zone":tz.key,"due":due,"repeat":"daily"},due)
        self.assertEqual(tomorrow-due,23*3600)

    def test_host_validation(self):
        with self.assertRaises(ValueError):
            Settings(base="http://insecure.example/v1")
