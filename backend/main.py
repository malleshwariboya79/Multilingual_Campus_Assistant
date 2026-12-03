import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent     # backend/
ROOT = BASE.parent                         # campus_assistant/
sys.path.insert(0, str(BASE))
sys.path.insert(0, str(ROOT))

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy.orm import Session

from auth import current_user, router as auth_router
from core.matcher import CampusMatcher
from core.study_log import log_interaction
from db import ChatMessage, User, get_db, init_db
from integrations.llm_router import pick_entry_id
from integrations.speech_to_text import transcribe
from integrations.text_to_speech import synthesize

init_db()
app = FastAPI(title="Multilingual Campus Assistant")
app.include_router(auth_router)
matcher = CampusMatcher(BASE / "data" / "campus_data.json")


class AskIn(BaseModel):
    query: str
    language: str = "auto"


class SpeakIn(BaseModel):
    text: str
    lang: str = "en"


class RateIn(BaseModel):
    participant: str = ""
    mode: str
    language: str
    query: str
    matched_id: int | None = None
    latency_s: float
    correct: str
    rating: int


def answer(query: str, language: str, mode: str, user: User | None, db: Session) -> dict:
    start = time.time()
    if not query.strip():
        raise HTTPException(400, "Empty question")
    result = matcher.answer(query, language)
    if result["matched_id"] is None:
        entry_id = pick_entry_id(query, matcher.entries)   # optional LLM fallback
        if entry_id is not None:
            result = matcher.answer_for_id(entry_id, result["lang"])
    result.update(query=query, mode=mode, latency_s=round(time.time() - start, 3))

    if user:  # only logged-in students get chat history
        db.add(ChatMessage(user_id=user.id, query=query, answer=result["answer"],
                           lang=result["lang"], mode=mode, matched_id=result["matched_id"]))
        db.commit()
    return result


@app.post("/api/ask")
def ask(body: AskIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return answer(body.query, body.language, "text", user, db)


@app.post("/api/voice")
async def voice(audio: UploadFile = File(...), language: str = Form("auto"),
                user: User = Depends(current_user), db: Session = Depends(get_db)):
    data = await audio.read()
    try:
        transcript = transcribe(data, language)
    except RuntimeError as e:
        raise HTTPException(503, str(e))
    if not transcript:
        raise HTTPException(422, "Could not understand the audio. Please try again or type your question.")
    result = answer(transcript, language, "voice", user, db)
    result["transcript"] = transcript
    return result


@app.get("/api/history")
def history(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = (db.query(ChatMessage)
            .filter(ChatMessage.user_id == user.id)
            .order_by(ChatMessage.id.desc())
            .limit(50).all())
    return [{"id": r.id, "query": r.query, "answer": r.answer, "lang": r.lang, "mode": r.mode,
             "matched_id": r.matched_id, "created_at": r.created_at.strftime("%d %b, %I:%M %p")}
            for r in rows]


@app.delete("/api/history")
def clear_history(user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.query(ChatMessage).filter(ChatMessage.user_id == user.id).delete()
    db.commit()
    return {"status": "cleared"}


@app.post("/api/speak")
def speak(body: SpeakIn):
    try:
        mp3 = synthesize(body.text, body.lang)
    except Exception as e:
        raise HTTPException(503, f"Text-to-speech unavailable: {e}")
    return Response(mp3, media_type="audio/mpeg")


@app.post("/api/rate")
def rate(body: RateIn, user: User = Depends(current_user)):
    return {"status": "logged"}


@app.get("/api/health")
def health():
    return {"status": "ok", "entries": len(matcher.entries)}


# Serve the frontend last so API routes take priority
app.mount("/", StaticFiles(directory=ROOT / "frontend", html=True), name="frontend")
