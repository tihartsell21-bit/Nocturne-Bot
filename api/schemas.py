"""Request and response bodies."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class DeviceAuthIn(BaseModel):
    device_id: str = Field(min_length=8, max_length=128)


class MeOut(BaseModel):
    id: int
    coins: int
    age_confirmed: bool
    daily_available: bool
    ad_rewards_left: int
    created_at: datetime


class AuthOut(BaseModel):
    token: str
    user: MeOut


class EpisodeOut(BaseModel):
    id: int
    number: int
    title: str
    duration_seconds: int
    thumb_url: str
    is_free: bool
    coin_cost: int
    unlocked: bool
    # Only populated when the episode is playable, so a locked URL never
    # reaches the client to be scraped.
    video_url: Optional[str] = None


class SeriesOut(BaseModel):
    id: int
    slug: str
    title: str
    tagline: str
    synopsis: str
    cover_url: str
    character_key: Optional[str]
    episode_count: int


class SeriesDetailOut(SeriesOut):
    episodes: list[EpisodeOut]


class FeedItemOut(BaseModel):
    episode: EpisodeOut
    series: SeriesOut


class UnlockOut(BaseModel):
    episode: EpisodeOut
    coins: int


class CharacterOut(BaseModel):
    key: str
    name: str
    title: str
    accent: str
    avatar_url: str
    greeting: str
    series_slug: Optional[str]
    free_messages_left: int


class ChatMessageOut(BaseModel):
    id: int
    role: str
    content: str
    created_at: datetime


class ChatHistoryOut(BaseModel):
    character: CharacterOut
    messages: list[ChatMessageOut]


class ChatSendIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class ChatSendOut(BaseModel):
    reply: ChatMessageOut
    coins: int
    free_messages_left: int
    coins_charged: int


class CoinPackOut(BaseModel):
    product_id: str
    coins: int
    bonus: int
    label: str
    tag: Optional[str] = None
    best: bool = False


class PurchaseIn(BaseModel):
    product_id: str
    purchase_token: str = Field(min_length=8, max_length=1024)


class PurchaseOut(BaseModel):
    coins: int
    coins_granted: int
    already_processed: bool


class RewardOut(BaseModel):
    claimed: bool
    coins: int
    granted: int
    rewards_left: Optional[int] = None


class ReportIn(BaseModel):
    kind: str = Field(pattern="^(chat|episode)$")
    target: str = Field(max_length=200)
    reason: str = Field(max_length=100)
    detail: str = Field(default="", max_length=2000)
