"""Server-only environment configuration. Never send credentials to a client."""
import os
from dataclasses import dataclass
from urllib.parse import urlsplit

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    db: str = os.getenv("AURA_DB", "data/aura.sqlite3")
    base: str = os.getenv("AURA_BASE_URL", "").rstrip("/")
    model: str = os.getenv("AURA_MODEL", "")
    key: str = os.getenv("AURA_API_KEY", "")
    audio: str = os.getenv("AURA_AUDIO_URL", "").rstrip("/")
    audio_key: str = os.getenv("AURA_AUDIO_KEY", "")
    stt: str = os.getenv("AURA_STT_MODEL", "")
    tts: str = os.getenv("AURA_TTS_MODEL", "")
    voice: str = os.getenv("AURA_VOICE", "alloy")
    embedding: str = os.getenv("AURA_EMBEDDING", "")
    graph: bool = os.getenv("AURA_GRAPH") == "1"
    wiki: bool = os.getenv("AURA_WIKI") == "1"
    secure: bool = os.getenv("AURA_SECURE") == "1"

    def __post_init__(self):
        for url in (self.base, self.audio):
            if url:
                parts = urlsplit(url)
                local = parts.hostname in ("127.0.0.1", "localhost", "::1")
                if not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
                    raise ValueError("Set a plain provider base URL without credentials or query.")
                if parts.scheme != "https" and not (parts.scheme == "http" and local):
                    raise ValueError("Use HTTPS for remote providers.")

    def public(self):
        return dict(embedding=self.embedding, model=self.model if self.base else "", wiki=self.wiki,
                    stt=bool(self.audio and self.stt), tts=bool(self.audio and self.tts),
                    graph="LangGraph" if self.graph else "Python",
                    provider=urlsplit(self.base).hostname, audio_provider=urlsplit(self.audio).hostname)
