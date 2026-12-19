"""Start a disposable server on loopback. Add --browser for a Playwright walkthrough."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

import httpx


def run_browser(url):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width":1340,"height":850}, reduced_motion="reduce")
        page.set_default_timeout(6500)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url)
        page.fill('[name="name"]',"BrowserDemo")
        page.fill('[name="password"]',"temporary-test")
        page.click("#account .primary")
        page.wait_for_selector("#orb")

        def ask(prompt):
            page.fill("#question",prompt)
            page.click("#send")
            page.wait_for_selector("#send:enabled")

        ask("My goal is to build a multilingual assistant")
        page.click(".proposal")
        page.wait_for_selector("text=Saved · Goal")
        page.click("#newChat")
        ask("నా లక్ష్యం ఏమిటి?")
        assert "multilingual" in page.locator(".assistant .body").last.inner_text()
        ask("Plan my next 90 minutes")
        page.locator(".proposal").last.click()
        page.wait_for_selector("text=Saved · 81 min")
        page.get_by_role("button", name="Planner", exact=True).click()
        page.check('#panel input[type="checkbox"]')
        page.wait_for_selector("text=1 of 1 completed")
        page.get_by_role("button", name="Library", exact=True).click()
        page.set_input_files("#file",{"name":"study.md","mimeType":"text/markdown",
                                      "buffer":b"The corpus contains four spoken languages."})
        page.get_by_role("button",name="Ask",exact=True).click()
        ask("How many languages?")
        assert "four" in page.locator(".assistant .body").last.inner_text()
        page.click("#newChat")
        page.set_viewport_size({"width":390,"height":790})
        page.click("#menu")
        page.get_by_role("button",name="Settings",exact=True).click()
        page.get_by_role("button",name="Sign out",exact=True).click()
        page.wait_for_selector("#auth")
        assert not errors, errors
        browser.close()


def smoke(url):
    with httpx.Client(base_url=url,headers={"X-Aura":"1"},trust_env=False) as c:
        for _ in range(100):
            try:
                if c.get("/").status_code==200:
                    break
            except httpx.ConnectError:
                pass
            time.sleep(.12)
        else:
            raise RuntimeError("Server did not start")
        c.post("/api/auth/join",json={"name":"Sample","password":"temporary-demo"}).raise_for_status()
        r=c.post("/api/chat",json={"text":"My goal is to learn Python"}).raise_for_status().json()
        proposal=r["proposals"][0]
        assert proposal.pop("type")=="memory"
        c.post("/api/facts",json=proposal).raise_for_status()
        for msg in ["నా లక్ష్యం ఏమిటి?", "मेरा लक्ष्य क्या है?", "Plan 45 minutes", "/brief"]:
            assert "Python" in c.post("/api/chat",json={"text":msg}).json()["answer"]
        c.post("/api/logout").raise_for_status()
        assert c.get("/api/state").status_code==401
        print("Live HTTP checks passed.")


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port=sock.getsockname()[1]
        url=f"http://127.0.0.1:{port}"
        env={k:v for k,v in os.environ.items() if not k.startswith("AURA_")}
        env.update(AURA_DB=str(Path(tmp)/"demo.db"),AURA_GRAPH="0",AURA_EMBEDDING="",
                   AURA_SECURE="0", AURA_BASE_URL="", AURA_AUDIO_URL="", AURA_WIKI="0")
        server=subprocess.Popen([sys.executable,"-m","uvicorn","aura.main:app","--host","127.0.0.1",
                                 "--port",str(port),"--log-level","warning"],env=env)
        try:
            smoke(url)
            if "--browser" in sys.argv:
                run_browser(url)
                print("Browser checks passed.")
        finally:
            server.terminate()
            server.wait(timeout=8)
