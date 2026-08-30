"""Database tables."""

from datetime import date, datetime
from typing import Optional

from sqlmodel import Field, SQLModel, UniqueConstraint


def _now() -> datetime:
    return datetime.utcnow()


class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    # Anonymous install identity. No email, no password — signup friction kills
    # conversion in this category, and less PII means a simpler data-safety form.
    device_id: str = Field(index=True, unique=True)
    coins: int = 0
    age_confirmed: bool = False
    last_daily_claim: Optional[date] = None
    ad_rewards_today: int = 0
    ad_rewards_date: Optional[date] = None
    is_deleted: bool = False
    created_at: datetime = Field(default_factory=_now)


class Series(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    slug: str = Field(index=True, unique=True)
    title: str
    tagline: str = ""
    synopsis: str = ""
    cover_path: str = ""
    # Which chat character this series stars, if any. Links the reel to the
    # conversation — the whole point of the app.
    character_key: Optional[str] = Field(default=None, index=True)
    is_published: bool = True
    sort_order: int = 0
    created_at: datetime = Field(default_factory=_now)


class Episode(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("series_id", "number"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    series_id: int = Field(foreign_key="series.id", index=True)
    number: int
    title: str
    duration_seconds: int = 0
    video_path: str = ""
    thumb_path: str = ""
    # First few episodes are free — the hook. After that, coins.
    is_free: bool = False
    coin_cost: int = 30
    created_at: datetime = Field(default_factory=_now)


class Unlock(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("user_id", "episode_id"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    episode_id: int = Field(foreign_key="episode.id", index=True)
    created_at: datetime = Field(default_factory=_now)


class CoinLedger(SQLModel, table=True):
    """Every coin movement, append-only. The user's balance is a cache of this."""

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    delta: int
    reason: str  # signup | daily | ad | purchase | unlock | chat | refund
    ref: str = ""
    created_at: datetime = Field(default_factory=_now)


class Purchase(SQLModel, table=True):
    """Verified Play purchases. The unique token is what blocks replay attacks."""

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    product_id: str
    purchase_token: str = Field(index=True, unique=True)
    order_id: str = ""
    coins_granted: int = 0
    created_at: datetime = Field(default_factory=_now)


class ChatMessage(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    character_key: str = Field(index=True)
    role: str  # user | assistant
    content: str
    created_at: datetime = Field(default_factory=_now)


class ChatUsage(SQLModel, table=True):
    """Per-character daily message counter, for the free-message allowance."""

    __table_args__ = (UniqueConstraint("user_id", "character_key", "day"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    character_key: str
    day: date
    messages: int = 0


class Report(SQLModel, table=True):
    """User reports of offensive output. Play's GenAI policy requires an
    in-app reporting path, and requires that we actually act on it."""

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    kind: str  # chat | episode
    target: str
    reason: str
    detail: str = ""
    resolved: bool = False
    created_at: datetime = Field(default_factory=_now)
