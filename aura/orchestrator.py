"""A turn follows the same nodes in plain Python and optional LangGraph."""
from dataclasses import dataclass, field
import re
from typing import TypedDict

from . import providers
from .db import facts, now, rows, tasks
from .knowledge import rank, retrieve
from .models import Query
from .semantic import hybrid
from .planner import local_time, make_plan


def detect(text):
    if re.search("[\u0c00-\u0c7f]", text):
        return "te"
    if re.search("[\u0900-\u097f]", text):
        return "hi"
    return "en"


@dataclass
class Turn:
    query: Query
    uid: int
    db: object
    cfg: object
    lang: str = ""
    answer: str = ""
    route: str = ""
    context: dict = field(default_factory=dict)
    sources: list = field(default_factory=list)
    proposals: list = field(default_factory=list)
    warning: str = ""

    def search(self, query, candidates):
        try:
            return hybrid(query, candidates, self.cfg.embedding)
        except Exception:
            self.warning = "Semantic search unavailable. Used keyword ranking."
            return rank(query, candidates)

    def tr(self, en, hi, te):
        return {"en": en, "hi": hi, "te": te}[self.lang]


class State(TypedDict):
    turn: Turn


def recall(state: State):
    t = state["turn"]
    q = t.query
    t.lang = detect(q.text) if q.lang == "auto" else q.lang
    history = rows(t.db, "SELECT role,body,created,score,thread FROM messages WHERE uid=? "
                   "ORDER BY id DESC LIMIT 400", t.uid)
    recent = [m for m in history if m["thread"] == q.thread][:10]
    if not recent:
        recent = history[:6]
    older = t.search(q.text, [m for m in history if m not in recent and m["role"] == "user"])
    t.context = {"local_time": local_time(now(), q.zone).isoformat(), "zone": q.zone,
                 "profile": [x for x in facts(t.db, t.uid) if x["active"]][:40],
                 "tasks": [x for x in tasks(t.db, t.uid) if not x["done"]][:40],
                 "recent": list(reversed(recent)), "related": older, "request": q.text}
    return state


def route(state: State):
    t = state["turn"]
    q, ctx, tr = t.query, t.context, t.tr
    text = q.text
    low = text.casefold().strip(" .!?।")
    use_ai = q.use_model and t.cfg.base and t.cfg.model
    t.route = "tools"

    if low in ("/brief", "daily briefing", "my day", "ఈ రోజు", "आज का दिन"):
        t.route = "briefing"
        todo = ctx["tasks"]
        goals = [x["value"] for x in ctx["profile"] if x["label"].casefold() == "goal"]
        lines = [tr("Open items", "बाकी काम", "పెండింగ్ పనులు") + f" · {len(todo)}"]
        if goals:
            lines.append(tr("Goal","लक्ष्य","లక్ష్యం") + " · " + goals[0])
        for item in todo[:3]:
            due = local_time(item["due"], q.zone).strftime("%d %b %H:%M") if item["due"] else ""
            lines.append(f"• {item['title']}  {due}")
        if todo or goals:
            plan, _ = make_plan("30 minutes", todo, ctx["profile"], t.lang, q.zone)
            lines.extend(["",plan])
        else:
            lines.append(tr("Set your first goal in Memory.", "पहला लक्ष्य सेट करें।", "మొదటి లక్ష్యం సెట్ చేయండి."))
        t.answer = "\n".join(lines)
        return state

    if low.startswith("/wiki "):
        t.route = "wikipedia"
        if not t.cfg.wiki:
            t.answer = tr("Wikipedia is off. Enable AURA_WIKI on the server.",
                          "विकिपीडिया बंद है।", "వికీపీడియా ఆఫ్‌లో ఉంది.")
            return state
        try:
            t.sources = providers.wiki(text[6:], t.lang)
        except Exception:
            t.answer = tr("Wikipedia is unavailable. Try again later.", "विकिपीडिया उपलब्ध नहीं है।",
                          "వికీపీడియా అందుబాటులో లేదు.")
            return state
        if not t.sources:
            t.answer = tr("No articles found.", "कोई लेख नहीं मिला।", "వ్యాసాలు కనబడలేదు.")
        return state

    if q.doc:
        t.route = "library"
        t.sources = retrieve(t.db, t.uid, text, q.doc, t.search)
        return state

    if re.search(r"what (?:do you know|do you remember) about me|my (profile|memories)|"
                 r"నా గురించి|मेरे बारे|na gurinchi|^/memory$", low):
        t.route = "profile"
        t.answer = "\n".join(f"{x['label']}: {x['value']}" for x in ctx["profile"]) or tr(
            "No saved facts yet. Try “My goal is to learn Python”.",
            "अभी कोई जानकारी सेव नहीं है।", "ఇంకా సమాచారం సేవ్ చేయలేదు.")
        return state

    if re.search(r"what (?:was my last|did (?:we|i) (?:discuss|ask|talk))|where did we|"
                 r"recent (?:questions|queries|chats)|నిన్న మనం|చివరిగా|మునుపటి|पिछल|ninna manam|^/recent$", low):
        t.route = "timeline"
        messages = rows(t.db, "SELECT body FROM messages WHERE uid=? AND role='user' "
                        "ORDER BY id DESC LIMIT 3", t.uid)
        t.answer = tr("Your latest messages, newest first", "आपके हाल के संदेश",
                      "మీ తాజా సందేశాలు") + "\n" + "\n".join("• " + x["body"][:500] for x in messages)
        if not messages:
            t.answer = tr("This is your first message.", "यह आपका पहला संदेश है.", "ఇది మీ మొదటి సందేశం.")
        return state

    if low.startswith("/recall "):
        t.route = "recall"
        old = rows(t.db, "SELECT body FROM messages WHERE uid=? AND role='user' ORDER BY id DESC LIMIT 400", t.uid)
        t.answer = "\n".join("• " + x["body"][:800] for x in t.search(text[8:], old)) or tr(
            "No matching questions.", "कोई मेल नहीं मिला।", "సరిపోలే ప్రశ్నలు లేవు.")
        return state

    memory = re.match(r"(?:remember(?: that)?|/remember|याद रखो|గుర్తుంచుకో)\s+([^:=]{1,50})[:=]\s*(.+)", text, re.I)
    fact = re.match(r"(?:(?:remember(?: that)? )?my (name|goal|career|project|focus|city|preference) is |"
                    r"(నా లక్ష్యం|నా పేరు|मेरा लक्ष्य|मेरा नाम)\s+)(.+)", text, re.I)
    # Indic questions often start with the same words as a declaration.
    if fact and (text.endswith("?") or re.search(r"ఏమిటి|ఏంటి|ఏమి|क्या|कौन", text)):
        fact = None
    if memory or fact:
        if memory:
            label, value = memory.groups()
        else:
            label = (fact[1] or fact[2]).lower()
            label = {"నా లక్ష్యం":"goal", "నా పేరు":"name", "मेरा नाम":"name", "मेरा लक्ष्य":"goal"}.get(label, label).title()
            value = fact[3]
        t.route = "memory"
        if len(value) > 400 or not label.strip() or not value.strip():
            t.answer = tr("Use a short label and up to 400 characters.", "छोटी जानकारी दें।", "సంక్షిప్తంగా ఇవ్వండి.")
        else:
            t.proposals = [dict(type="memory", label=label.strip(), value=value.strip())]
            t.answer = tr("Save this to your memory?", "इसे याद रखूँ?", "దీన్ని గుర్తుంచుకోనా?")
        return state

    add = re.match(r"(?:add (?:a )?|/)(task|goal)(?::|\s)\s*(.+)", text, re.I)
    remind = re.match(r"remind me in (\d{1,4}) (minutes?|mins?|hours?) to (.+)", text, re.I)
    if add or remind:
        t.route = "planner"
        if remind:
            seconds = int(remind[1]) * (3600 if remind[2].lower().startswith("h") else 60)
            item = dict(kind="reminder", due=now()+seconds, title=remind[3][:220])
        else:
            item = dict(kind=add[1].lower(), title=add[2][:220])
        t.proposals = [dict(type="task", zone=q.zone, **item)]
        t.answer = tr("Review this before adding it to Planner.", "इसे प्लानर में जोड़ें?", "ప్లానర్‌లో చేర్చాలా?")
        return state

    if low in ("/tasks", "my tasks", "my goals", "show my tasks", "నా పనులు", "मेरे काम"):
        t.route = "tasks"
        t.answer = "\n".join("• " + x["title"] for x in ctx["tasks"]) or tr(
            "Your planner is clear.", "कोई काम बाकी नहीं है।", "పనులు ఏవీ లేవు.")
        return state

    if low.startswith("/plan") or (not use_ai and re.search(
            r"\bplan\b|what should i do|ప్లాన్|ప్రణాళిక|ఏం చేయాలి|योजना|क्या कर|प्लान", low)):
        t.route = "planner"
        t.answer, t.proposals = make_plan(text, ctx["tasks"], ctx["profile"], t.lang, q.zone)
        return state

    if re.match(r"what(?: is|'s) my |who am i|నా |मेरा ", low):
        for f in ctx["profile"]:
            aliases = {"name": ["who am i", "పేరు", "नाम"], "goal": ["లక్ష్యం", "लक्ष्य"]}
            key = f["label"].lower()
            if any(word in low for word in [key] + aliases.get(key, [])):
                t.route = "profile"
                t.answer = f["label"] + ": " + f["value"]
                return state
    t.route = "chat"
    t.sources = retrieve(t.db, t.uid, text, search=t.search)
    return state


def respond(state: State):
    t = state["turn"]
    if t.answer:
        return state
    q, tr = t.query, t.tr
    if q.use_model and t.cfg.base and t.cfg.model:
        context = dict(t.context, sources=t.sources, selected_document=bool(q.doc))
        if q.doc:
            # Keep document answers focused and limit unrelated disclosure.
            context = dict(request=q.text, selected_document=True, sources=t.sources)
        else:
            context["recent"] = [dict(m, body=m["body"][:1200]) for m in context["recent"]]
        try:
            t.answer, t.proposals = providers.ask(t.cfg, context, t.lang, q.zone)
            t.route += " + model"
            return state
        except Exception:
            t.warning = tr("Model unavailable. Showing local results.", "मॉडल उपलब्ध नहीं है।",
                           "మోడల్ అందుబాటులో లేదు.")
    if t.sources:
        t.answer = tr("Here are excerpts to check", "मिले हुए अंश", "లభించిన భాగాలు") + "\n\n" + "\n\n".join(
            f"[{i}] {s['body'][:480]}" for i, s in enumerate(t.sources, 1))
        if t.route == "chat":
            t.route = "library"
    elif re.fullmatch(r"hi|hello|hey|నమస్తే|नमस्ते|నమస్కారం", q.text.casefold().strip(" !.")):
        t.answer = tr("Hello! What would you like to work on?", "नमस्ते! आज क्या करना है?",
                      "నమస్కారం! ఈ రోజు ఏం చేద్దాం?")
    else:
        t.answer = tr("Local tools can recall recent questions, find text in your files and plan your time. "
                      "Try “My goal is to learn Python” or connect a model in Settings for open-ended questions.",
                      "मैं पुराने सवाल खोज सकती हूँ और योजना बना सकती हूँ। अन्य सवालों के लिए सेटिंग्स में मॉडल जोड़ें।",
                      "నేను పాత ప్రశ్నలను గుర్తు చేసి ప్రణాళిక రూపొందించగలను. ఇతర ప్రశ్నల కోసం సెట్టింగ్స్‌లో మోడల్ జోడించండి.")
    return state


def workflow(use_graph):
    nodes = [recall, route, respond]
    if not use_graph:
        def run(state):
            for node in nodes:
                state = node(state)
            return state
        return run

    from langgraph.graph import StateGraph, START, END
    graph = StateGraph(State)
    previous = START
    for node in nodes:
        graph.add_node(node.__name__, node)
        graph.add_edge(previous, node.__name__)
        previous = node.__name__
    graph.add_edge(previous, END)
    return graph.compile().invoke
