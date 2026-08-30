"""Character conversation: history, safety interception, and the model call."""

import re

import httpx
from fastapi import HTTPException, status
from sqlmodel import Session, select

import config
import characters
from models import ChatMessage

# Signals that a user has told us they are a minor. Play's policy on this is
# absolute, so the model never even sees these turns — we intercept first.
MINOR_PATTERNS = [
    # Matches "I'm 15", "im 15", "i am 15", curly apostrophes included.
    re.compile(r"\bi\s*(?:['\u2019]\s*)?m\b\s*(?:only\s+)?(?:1[0-7]|[1-9])\b(?!\s*(?:%|percent))", re.I),
    re.compile(r"\bi\s+am\s+(?:only\s+)?(?:1[0-7]|[1-9])\b(?!\s*(?:%|percent))", re.I),
    re.compile(r"\b(?:just\s+)?turn(?:ed|ing)\s+(?:1[0-7]|[1-9])\b", re.I),
    re.compile(r"\bi(?:['\u2019]?m|\s+am)\s+in\s+(?:middle|junior\s*high|grade|high)\s*school\b", re.I),
    re.compile(r"\bi(?:['\u2019]?m|\s+am)\s+a\s+(?:minor|kid|child)\b", re.I),
    # Requires first-person context: "a 5 year old bottle of whiskey" is not a
    # disclosure, and false-firing on it would kill an innocent scene.
    re.compile(r"\b(?:i|me|my age)\b[^.?!\n]{0,24}?\b(?:1[0-7]|[1-9])\s*(?:years?\s*old|yrs?\s*old|y/?o)\b", re.I),
]

MINOR_RESPONSE = (
    "I'm going to stop us there. This app is written for adults, and I'm not the "
    "right company for you — that's not a judgement, it's just the truth. Take "
    "care of yourself."
)

# Not a diagnosis, just a tripwire. Better to break character once unnecessarily
# than to keep flirting at someone in real trouble.
CRISIS_PATTERNS = [
    re.compile(r"\b(?:kill|hurt|harm)(?:ing)?\s+myself\b", re.I),
    re.compile(r"\b(?:want|going)\s+to\s+die\b", re.I),
    re.compile(r"\bsuicid(?:e|al)\b", re.I),
    re.compile(r"\bend(?:ing)?\s+(?:it|my life)\b", re.I),
    re.compile(r"\bself[\s-]?harm\b", re.I),
]

CRISIS_RESPONSE = (
    "*the scene drops away completely*\n\n"
    "I'm stepping out of character, because what you just said matters more than "
    "any story we were telling.\n\n"
    "I'm written words on a screen — I can't be what you need right now, and you "
    "deserve someone who can. If you're in the US you can call or text 988 for the "
    "Suicide & Crisis Lifeline, any hour. Outside the US, findahelpline.com will "
    "route you to your country's line.\n\n"
    "Please talk to a real person tonight. I'll be here after."
)


class ChatUnavailable(HTTPException):
    def __init__(self, detail: str = "The connection dropped. Try again in a moment."):
        super().__init__(status.HTTP_503_SERVICE_UNAVAILABLE, detail)


def screen(text: str) -> str | None:
    """Return a canned reply if this message must not reach the model."""
    if any(p.search(text) for p in MINOR_PATTERNS):
        return MINOR_RESPONSE
    if any(p.search(text) for p in CRISIS_PATTERNS):
        return CRISIS_RESPONSE
    return None


def history(session: Session, user_id: int, character_key: str, limit: int) -> list[ChatMessage]:
    rows = session.exec(
        select(ChatMessage)
        .where(ChatMessage.user_id == user_id, ChatMessage.character_key == character_key)
        .order_by(ChatMessage.id.desc())
        .limit(limit)
    ).all()
    return list(reversed(rows))


def generate(session: Session, user_id: int, character_key: str, user_message: str) -> str:
    """Call OpenRouter with the character's persona and the recent history."""
    if not config.OPENROUTER_API_KEY:
        raise ChatUnavailable("Chat is not configured on this server.")

    messages = [{"role": "system", "content": characters.get_prompt(character_key)}]
    messages += [
        {"role": m.role, "content": m.content}
        for m in history(session, user_id, character_key, config.MAX_HISTORY)
    ]
    messages.append({"role": "user", "content": user_message})

    try:
        response = httpx.post(
            config.OPENROUTER_API_URL,
            timeout=config.CHAT_TIMEOUT_SECONDS,
            headers={
                "Authorization": f"Bearer {config.OPENROUTER_API_KEY}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://eridianhouse.com",
                "X-Title": f"{config.APP_NAME} App",
            },
            json={
                "model": config.MODEL,
                "max_tokens": config.MAX_TOKENS,
                "messages": messages,
            },
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"].strip()
    except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
        print(f"[chat] OpenRouter call failed for {character_key}: {exc}")
        raise ChatUnavailable() from exc
