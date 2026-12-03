"""Turns answer text into MP3 audio using gTTS (needs internet)."""
from io import BytesIO

from gtts import gTTS

SUPPORTED = {"en", "ta", "te"}


def synthesize(text: str, lang: str = "en") -> bytes:
    if lang not in SUPPORTED:
        lang = "en"
    buf = BytesIO()
    gTTS(text=text, lang=lang).write_to_fp(buf)
    return buf.getvalue()