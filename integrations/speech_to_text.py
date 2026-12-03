"""Converts recorded speech to text using Google's free recognizer."""
import os
import tempfile

import speech_recognition as sr

LANG_CODES = {"en": "en-IN", "ta": "ta-IN", "te": "te-IN", "auto": "en-IN"}


def transcribe(data: bytes, language: str = "auto") -> str:
    recognizer = sr.Recognizer()
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp.write(data)
        path = tmp.name
    try:
        with sr.AudioFile(path) as source:
            audio = recognizer.record(source)
        return recognizer.recognize_google(audio, language=LANG_CODES.get(language, "en-IN"))
    except sr.UnknownValueError:
        return ""                       # Speech was not clear
    except sr.RequestError as e:
        raise RuntimeError(f"Speech recognition service unavailable: {e}")
    except ValueError:
        raise RuntimeError("Audio must be in WAV format")
    finally:
        os.remove(path)