"""Chat character metadata.

The prompts themselves live in personas.py, generated from the Discord bots by
tools/sync_personas.py. This file holds only what the app needs to render.
"""

from personas import PROMPTS

CHARACTERS = {
    "caleb": {
        "key": "caleb",
        "name": "Caleb",
        "title": "Charm wrapped around something dangerous",
        "series_slug": "sweet-like-cyanide",
        "accent": "#B5303A",
        "avatar_path": "characters/caleb.jpg",
        "greeting": "*pulls the shiesty down. half-smile.* Well. Look who found me.",
    },
    "gabe": {
        "key": "gabe",
        "name": "Gabriel",
        "title": "The soldier who came home. Technically.",
        "series_slug": "the-long-way-back",
        "accent": "#4A5D4E",
        "avatar_path": "characters/gabriel.jpg",
        "greeting": "*doesn't look up right away.* You're early.",
    },
    "silas": {
        "key": "silas",
        "name": "Silas",
        "title": "A man of faith losing a very quiet war",
        "series_slug": "confession-hour",
        "accent": "#3C4A6B",
        "avatar_path": "characters/silas.jpg",
        "greeting": "*sets the book down.* I wasn't expecting anyone tonight.",
    },
    "kael": {
        "key": "kael",
        "name": "Kael",
        "title": "Says little. Means all of it.",
        "series_slug": "the-silence-between",
        "accent": "#5B4A6B",
        "avatar_path": "characters/kael.jpg",
        "greeting": "*looks at you. Says nothing. Waits.*",
    },
}


def get_prompt(character_key: str) -> str:
    return PROMPTS[character_key]


def exists(character_key: str) -> bool:
    return character_key in CHARACTERS and character_key in PROMPTS
