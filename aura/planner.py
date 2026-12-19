"""Deterministic time blocks and recurring task dates."""
from datetime import datetime, timedelta
import re
from zoneinfo import ZoneInfo


def local_time(epoch, zone):
    return datetime.fromtimestamp(epoch, ZoneInfo(zone))


def next_due(task, now):
    moment = local_time(task["due"], task["zone"])
    current = local_time(now, task["zone"])
    step = 1 if task["repeat"] == "daily" else 7
    count = max(1, (current.date() - moment.date()).days // step)
    moment += timedelta(days=count * step)
    if moment <= current:
        moment += timedelta(days=step)
    return int(moment.timestamp())


def make_plan(text, todos, facts, lang, zone):
    def tr(en, hi, te):
        return {"en": en, "hi": hi, "te": te}[lang]
    duration = re.search(r"(\d{1,3})\s*(min|hr|hour|మి|నిమి|గంట|मिन|घंट)", text.lower())
    minutes = 60
    if duration:
        minutes = int(duration[1]) * (60 if duration[2] in ("hr", "hour", "గంట", "घंट") else 1)
    if not 5 <= minutes <= 480:
        return tr("Choose 5 to 480 minutes.", "5 से 480 मिनट चुनें.", "5 నుండి 480 నిమిషాలు ఎంచుకోండి."), []
    items = [t["title"] for t in todos if not t["done"]]
    if not items:
        items = [f["value"] for f in facts if f["label"].lower() in ("goal", "career", "focus", "project")]
    if not items:
        return tr("First add a goal in Planner, or say “My goal is to learn Python”.",
                  "पहले प्लानर में एक लक्ष्य जोड़ें।", "ముందుగా ప్లానర్‌లో ఒక లక్ష్యాన్ని జోడించండి."), []
    items = items[:max(1, min(3, minutes//15))]
    review = max(1, minutes//10)
    block, extra = divmod(minutes-review, len(items))
    unit = tr("min", "मिनट", "నిమి")
    lines = [tr(f"Your next {minutes} minutes", f"आपके अगले {minutes} मिनट", f"మీ తదుపరి {minutes} నిమిషాలు")]
    actions = []
    for i, title in enumerate(items):
        size = block + (i < extra)
        label = tr("Focus on", "ध्यान दें", "దృష్టి పెట్టండి")
        line = f"{size} {unit} · {label} — {title}"
        lines.append(line)
        actions.append(dict(type="task", title=line[:220], kind="task", zone=zone))
    lines.append(f"{review} {unit} · " + tr("Record progress and choose one next step.",
                 "प्रगति लिखें और अगला कदम चुनें।", "పురోగతిని నమోదు చేసి తదుపరి అడుగు ఎంచుకోండి."))
    return "\n".join(lines), actions
