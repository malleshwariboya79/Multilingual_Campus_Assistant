"""Optional AI fallback. Returns None for now, so the keyword matcher is used alone."""


def pick_entry_id(query: str, entries: list) -> int | None:
    return None