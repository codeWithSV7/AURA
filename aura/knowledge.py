"""Page-aware extraction and small-corpus lexical retrieval."""
from io import BytesIO
from collections import Counter
from math import log

from pypdf import PdfReader

from .db import rows


def extract(filename, raw):
    if filename.lower().endswith(".pdf"):
        reader = PdfReader(BytesIO(raw))
        if reader.is_encrypted or len(reader.pages) > 80:
            raise ValueError("Use a text PDF up to 80 pages, without a password.")
        pages = (page.extract_text() or "" for page in reader.pages)
    elif filename.lower().endswith((".md", ".txt")):
        pages = [raw.decode("utf-8-sig")]
    else:
        raise ValueError("Choose a PDF, UTF-8 TXT or Markdown file.")
    chunks, total = [], 0
    for page, content in enumerate(pages, 1):
        content = " ".join(content.replace("\x00", "").split())
        total += len(content)
        if total > 350_000:
            raise ValueError("Use a shorter file, up to 350,000 extracted characters.")
        for start in range(0, len(content), 700):
            chunks.append((page, content[start:start+820]))
            if start + 820 >= len(content):
                break
    if not chunks:
        raise ValueError("No text found. Run OCR on scanned pages before uploading.")
    return chunks


def terms(text):
    import unicodedata
    # Include combining marks so Indic vowel signs stay attached to the base.
    normalized = unicodedata.normalize("NFC", text.casefold())
    tokens = "".join(c if unicodedata.category(c)[0] in "LMN" else " " for c in normalized)
    stop = set("what why when where about how who did does have the and that this are was has "
               "for from with your you my me tell please explain file document notes is in can".split())
    return [x for x in tokens.split() if len(x) > 1 and x not in stop]


def rank(query, candidates, k=3):
    wanted = set(terms(query))
    if not wanted:
        return []
    frequencies = Counter()
    indexed = []
    for row in candidates:
        tokens = terms(row.get("name", "") + " " + row["body"])
        counts = Counter(tokens)
        frequencies.update(counts.keys())
        indexed.append((row, counts, len(tokens)))
    result = []
    for row, counts, length in indexed:
        score = sum(log(1 + (len(indexed)+1)/(1+frequencies[t])) *
                    counts[t] / (counts[t]+0.6+length/140) for t in wanted if counts[t])
        if score:
            result.append((score, row))
    return [r for _, r in sorted(result, key=lambda x: -x[0])[:k]]


def retrieve(db, uid, query, selected=None, search=rank):
    sql = ("SELECT d.name,p.page,p.body,d.id FROM passages p JOIN documents d ON p.doc=d.id "
           "WHERE d.uid=?")
    data = rows(db, sql + (" AND d.id=?" if selected else "") + " ORDER BY p.id",
                uid, *([selected] if selected else []))
    return search(query, data) or (data[:2] if selected else [])
