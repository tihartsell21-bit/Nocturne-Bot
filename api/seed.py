"""Demo catalog.

Placeholder metadata so the app is fully navigable before a frame of real
footage exists. Episode rows point at paths under MEDIA_BASE_URL; swapping in
the real catalog is a data change, not a code change.
"""

from sqlmodel import Session, select

from models import Episode, Series

FREE_EPISODES = 3
DEFAULT_COST = 30

CATALOG = [
    {
        "slug": "sweet-like-cyanide",
        "title": "Sweet Like Cyanide",
        "tagline": "He was the safest place she'd ever been. That was the trap.",
        "synopsis": (
            "She takes the bartending job because rent is due, not because of the man "
            "who shows up at closing and never orders anything. Six weeks later she "
            "knows how he takes his coffee and nothing else about him. By the time she "
            "learns what he actually does after midnight, she has already stopped "
            "wanting to leave."
        ),
        "character_key": "caleb",
        "episodes": [
            "Last Call", "The Regular", "Nothing to Order", "Closing Time",
            "What He Doesn't Say", "The Back Room", "A Name, Finally",
            "Rain on the Window", "The Thing About Loyalty", "Her Turn to Wait",
            "What She Already Knew", "Sweet Like Cyanide",
        ],
    },
    {
        "slug": "the-long-way-back",
        "title": "The Long Way Back",
        "tagline": "The body came home. The rest is still catching up.",
        "synopsis": (
            "He bought the house at the end of the road because nobody drives to the "
            "end of the road. Then the woman renting the cabin behind it starts leaving "
            "her porch light on, and he starts noticing when she doesn't."
        ),
        "character_key": "gabe",
        "episodes": [
            "End of the Road", "The Porch Light", "Facing the Door", "Six Miles Out",
            "What the Scars Aren't", "The Storm Week", "He Doesn't Explain",
            "One Night She Doesn't Ask", "The Sound of a Truck at 2 AM",
            "Ground He'd Defend", "The Long Way Back",
        ],
    },
    {
        "slug": "confession-hour",
        "title": "Confession Hour",
        "tagline": "Every word weighed against everything he swore to be.",
        "synopsis": (
            "She starts coming to the six o'clock confession because it's the only hour "
            "the church is empty. He starts staying late because she does. Neither of "
            "them says what the other already knows, and the not-saying is the whole war."
        ),
        "character_key": "silas",
        "episodes": [
            "Six O'Clock", "The Empty Pew", "Bless Me, Father", "What He Doesn't Absolve",
            "The Rosary", "A Breath Too Long", "The Almost",
            "He Reads the Same Page Nine Times", "She Stops Coming",
            "The Week He Waits", "Confession Hour",
        ],
    },
    {
        "slug": "the-silence-between",
        "title": "The Silence Between",
        "tagline": "He says almost nothing. She hears all of it.",
        "synopsis": (
            "Two people, one workshop, and eleven weeks of a restoration project neither "
            "of them wants to finish. He speaks maybe forty words a day. She learns to "
            "read every one of them."
        ),
        "character_key": "kael",
        "episodes": [
            "The Workshop", "Forty Words", "He Doesn't Look Up", "Sanding It Down",
            "The First Question", "What the Quiet Costs", "She Says It First",
            "Still Nothing", "The Answer He Was Building", "The Silence Between",
        ],
    },
    {
        "slug": "house-of-eridian",
        "title": "House of Eridian",
        "tagline": "Every door in this house opens onto someone's undoing.",
        "synopsis": (
            "An anthology from the Eridian House catalog. Each arc is a different guest, "
            "a different room, and the same architect watching from somewhere in the walls."
        ),
        "character_key": None,
        "episodes": [
            "The Invitation", "East Wing", "The Architect's Study", "Guest Room Nine",
            "What the House Remembers", "The Locked Floor", "Checkout",
        ],
    },
]


def seed_if_empty(session: Session) -> None:
    if session.exec(select(Series).limit(1)).first():
        return

    for order, entry in enumerate(CATALOG):
        series = Series(
            slug=entry["slug"],
            title=entry["title"],
            tagline=entry["tagline"],
            synopsis=entry["synopsis"],
            cover_path=f"series/{entry['slug']}/cover.jpg",
            character_key=entry["character_key"],
            sort_order=order,
        )
        session.add(series)
        session.flush()

        for index, title in enumerate(entry["episodes"], start=1):
            free = index <= FREE_EPISODES
            session.add(
                Episode(
                    series_id=series.id,
                    number=index,
                    title=title,
                    duration_seconds=90,
                    # No footage yet. An empty path makes the client fall back
                    # to the episode card instead of trying to play a 404.
                    video_path="",
                    thumb_path=f"series/{entry['slug']}/ep-{index:02d}.jpg",
                    is_free=free,
                    coin_cost=0 if free else DEFAULT_COST,
                )
            )

    session.commit()
    print(f"[seed] inserted {len(CATALOG)} series")
