from monitor.config import (
    MIN_TEXT_LEN,
    MAX_TEXT_LEN,
    KEYWORD_PATTERN,
    PROFANITY_PATTERN,
    URL_ONLY_PATTERN,
)

def stage_basic(text: str) -> bool:
    """Length check, not empty, not just a link."""
    if not text or not text.strip():
        return False
    stripped = text.strip()
    if len(stripped) < MIN_TEXT_LEN or len(stripped) > MAX_TEXT_LEN:
        return False
    if URL_ONLY_PATTERN.match(stripped):
        return False
    return True

def stage_structural(text: str) -> bool:
    """Keyword presence — cheap regex gate."""
    return bool(KEYWORD_PATTERN.search(text))

def stage_profanity(text: str) -> bool:
    """Drop posts with heavy profanity (unlikely professional job posts)."""
    return not bool(PROFANITY_PATTERN.search(text))