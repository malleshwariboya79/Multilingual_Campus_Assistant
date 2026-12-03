"""Finds the best campus answer for a question using keyword matching on campus_data.json."""
import json
import re

FALLBACK = {
    "en": "Sorry, I don't have an answer for that yet. Please contact the college office.",
    "ta": "மன்னிக்கவும், அதற்கான பதில் என்னிடம் இல்லை. கல்லூரி அலுவலகத்தைத் தொடர்பு கொள்ளவும்.",
    "te": "క్షమించండి, దానికి సమాధానం ఇంకా నా దగ్గర లేదు. దయచేసి కళాశాల కార్యాలయాన్ని సంప్రదించండి.",
}
PENDING = {
    "en": "I know this topic, but the exact details are not confirmed yet. Please check the notice board or contact the college office.",
    "ta": "இந்த தலைப்பு பற்றி எனக்குத் தெரியும், ஆனால் சரியான விவரங்கள் இன்னும் உறுதிப்படுத்தப்படவில்லை. அறிவிப்புப் பலகையைப் பார்க்கவும் அல்லது கல்லூரி அலுவலகத்தைத் தொடர்பு கொள்ளவும்.",
    "te": "ఈ అంశం గురించి నాకు తెలుసు, కానీ ఖచ్చితమైన వివరాలు ఇంకా నిర్ధారించబడలేదు. నోటీసు బోర్డును చూడండి లేదా కళాశాల కార్యాలయాన్ని సంప్రదించండి.",
}


def detect_language(text: str) -> str:
    if re.search(r"[\u0B80-\u0BFF]", text):   # Tamil script
        return "ta"
    if re.search(r"[\u0C00-\u0C7F]", text):   # Telugu script
        return "te"
    return "en"


def _keyword_hit(keyword: str, query: str) -> bool:
    if keyword.isascii():
        # Whole-word match for English so "lab" doesn't match "table"
        return re.search(r"\b" + re.escape(keyword) + r"\b", query) is not None
    return keyword in query  # Tamil/Telugu: substring match


class CampusMatcher:
    def __init__(self, data_path):
        with open(data_path, encoding="utf-8") as f:
            self.entries = json.load(f)

    def answer(self, query: str, language: str = "auto") -> dict:
        q = query.lower()
        lang = detect_language(query) if language == "auto" else language

        best, best_score = None, 0
        for entry in self.entries:
            score = sum(
                1
                for words in entry["keywords"].values()
                for kw in words
                if _keyword_hit(kw.lower(), q)
            )
            if score > best_score:
                best, best_score = entry, score

        if best is None:
            return {"answer": FALLBACK.get(lang, FALLBACK["en"]), "lang": lang, "matched_id": None}
        return self._build(best, lang)

    def answer_for_id(self, entry_id: int, lang: str) -> dict:
        entry = next((e for e in self.entries if e["id"] == entry_id), None)
        if entry is None:
            return {"answer": FALLBACK["en"], "lang": "en", "matched_id": None}
        return self._build(entry, lang)

    def _build(self, entry: dict, lang: str) -> dict:
        answers = entry["answer"]
        if lang not in answers:
            lang = "en"
        text = answers[lang]
        if "[" in text:   # not filled in yet: never show placeholders to students
            return {"answer": PENDING.get(lang, PENDING["en"]), "lang": lang, "matched_id": entry["id"]}
        return {"answer": text, "lang": lang, "matched_id": entry["id"]}