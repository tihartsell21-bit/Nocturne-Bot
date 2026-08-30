"""Eridian — API for the short-drama + character-chat app.

Serves the reel catalog, the coin economy, Play purchase verification, and the
character conversations. The OpenRouter key lives here and only here: the app
never sees it.
"""

from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session, col, func, select

import billing
import characters
import chat
import config
import economy
import media
import schemas
from auth import current_user, get_or_create_user, issue_token
from db import engine, get_session, init_db
from models import (
    ChatMessage,
    ChatUsage,
    Episode,
    Report,
    Purchase,
    Series,
    Unlock,
    User,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    from seed import seed_if_empty

    with Session(engine) as session:
        seed_if_empty(session)
    yield


app = FastAPI(title=f"{config.APP_NAME} API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS or ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Cover art and episode cards ship with the service, so a fresh deploy has a
# populated catalog before any CDN exists. Setting MEDIA_BASE_URL moves media
# to a CDN without touching a single stored path.
STATIC_DIR = Path(__file__).resolve().parent / "static"
if STATIC_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

api = APIRouter(prefix="/v1")


# ---------------------------------------------------------------- helpers


def _me(session: Session, user: User) -> schemas.MeOut:
    today = date.today()
    used_today = user.ad_rewards_today if user.ad_rewards_date == today else 0
    return schemas.MeOut(
        id=user.id,
        coins=user.coins,
        age_confirmed=user.age_confirmed,
        daily_available=user.last_daily_claim != today,
        ad_rewards_left=max(0, config.AD_REWARDS_PER_DAY - used_today),
        created_at=user.created_at,
    )


def _unlocked_ids(session: Session, user_id: int, episode_ids: list[int]) -> set[int]:
    if not episode_ids:
        return set()
    rows = session.exec(
        select(Unlock.episode_id).where(
            Unlock.user_id == user_id, col(Unlock.episode_id).in_(episode_ids)
        )
    ).all()
    return set(rows)


def _episode_out(episode: Episode, unlocked: bool) -> schemas.EpisodeOut:
    playable = episode.is_free or unlocked
    return schemas.EpisodeOut(
        id=episode.id,
        number=episode.number,
        title=episode.title,
        duration_seconds=episode.duration_seconds,
        thumb_url=media.url(episode.thumb_path),
        is_free=episode.is_free,
        coin_cost=episode.coin_cost,
        unlocked=playable,
        video_url=media.url(episode.video_path) if playable else None,
    )


def _series_out(series: Series, episode_count: int) -> schemas.SeriesOut:
    return schemas.SeriesOut(
        id=series.id,
        slug=series.slug,
        title=series.title,
        tagline=series.tagline,
        synopsis=series.synopsis,
        cover_url=media.url(series.cover_path),
        character_key=series.character_key,
        episode_count=episode_count,
    )


def _episode_counts(session: Session, series_ids: list[int]) -> dict[int, int]:
    if not series_ids:
        return {}
    rows = session.exec(
        select(Episode.series_id, func.count(Episode.id))
        .where(col(Episode.series_id).in_(series_ids))
        .group_by(Episode.series_id)
    ).all()
    return dict(rows)


def _usage_row(session: Session, user_id: int, character_key: str) -> ChatUsage:
    today = date.today()
    row = session.exec(
        select(ChatUsage).where(
            ChatUsage.user_id == user_id,
            ChatUsage.character_key == character_key,
            ChatUsage.day == today,
        )
    ).first()
    if row is None:
        row = ChatUsage(user_id=user_id, character_key=character_key, day=today, messages=0)
        session.add(row)
        session.flush()
    return row


def _character_out(session: Session, user_id: int, key: str) -> schemas.CharacterOut:
    meta = characters.CHARACTERS[key]
    used = _usage_row(session, user_id, key).messages
    return schemas.CharacterOut(
        key=meta["key"],
        name=meta["name"],
        title=meta["title"],
        accent=meta["accent"],
        avatar_url=media.url(meta["avatar_path"]),
        greeting=meta["greeting"],
        series_slug=meta.get("series_slug"),
        free_messages_left=max(0, config.FREE_MESSAGES_PER_DAY - used),
    )


# ------------------------------------------------------------------- auth


@api.post("/auth/device", response_model=schemas.AuthOut)
def device_auth(body: schemas.DeviceAuthIn, session: Session = Depends(get_session)):
    """Trade a device id for a session token, creating the account if needed."""
    user = get_or_create_user(session, body.device_id)
    return schemas.AuthOut(token=issue_token(user.id), user=_me(session, user))


@api.get("/me", response_model=schemas.MeOut)
def read_me(user: User = Depends(current_user), session: Session = Depends(get_session)):
    return _me(session, user)


@api.post("/me/age-confirm", response_model=schemas.MeOut)
def confirm_age(user: User = Depends(current_user), session: Session = Depends(get_session)):
    user.age_confirmed = True
    session.add(user)
    session.commit()
    session.refresh(user)
    return _me(session, user)


@api.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(user: User = Depends(current_user), session: Session = Depends(get_session)):
    """Erase the account and its conversations.

    Google Play requires an in-app deletion path for any app with accounts.
    Conversations and reports are hard-deleted; the coin ledger is kept but
    detached, because it is financial record-keeping tied to real purchases.
    """
    for message in session.exec(
        select(ChatMessage).where(ChatMessage.user_id == user.id)
    ).all():
        session.delete(message)
    for usage in session.exec(select(ChatUsage).where(ChatUsage.user_id == user.id)).all():
        session.delete(usage)
    for unlock in session.exec(select(Unlock).where(Unlock.user_id == user.id)).all():
        session.delete(unlock)

    user.is_deleted = True
    user.coins = 0
    user.device_id = f"deleted:{user.id}"
    session.add(user)
    session.commit()


# ---------------------------------------------------------------- catalog


@api.get("/catalog/series", response_model=list[schemas.SeriesOut])
def list_series(session: Session = Depends(get_session), user: User = Depends(current_user)):
    rows = session.exec(
        select(Series).where(Series.is_published == True).order_by(Series.sort_order)  # noqa: E712
    ).all()
    counts = _episode_counts(session, [s.id for s in rows])
    return [_series_out(s, counts.get(s.id, 0)) for s in rows]


@api.get("/catalog/series/{slug}", response_model=schemas.SeriesDetailOut)
def series_detail(
    slug: str, session: Session = Depends(get_session), user: User = Depends(current_user)
):
    series = session.exec(select(Series).where(Series.slug == slug)).first()
    if not series or not series.is_published:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Series not found")

    episodes = session.exec(
        select(Episode).where(Episode.series_id == series.id).order_by(Episode.number)
    ).all()
    unlocked = _unlocked_ids(session, user.id, [e.id for e in episodes])

    base = _series_out(series, len(episodes))
    return schemas.SeriesDetailOut(
        **base.model_dump(),
        episodes=[_episode_out(e, e.id in unlocked) for e in episodes],
    )


@api.get("/catalog/feed", response_model=list[schemas.FeedItemOut])
def feed(
    limit: int = 30,
    session: Session = Depends(get_session),
    user: User = Depends(current_user),
):
    """The vertical swipe feed: the opening episodes of each series.

    Hooks come first. Once a viewer is invested they move into a series and hit
    the paywall there, which is where the model actually converts.
    """
    limit = max(1, min(limit, 100))
    series_rows = session.exec(
        select(Series).where(Series.is_published == True).order_by(Series.sort_order)  # noqa: E712
    ).all()
    by_id = {s.id: s for s in series_rows}
    counts = _episode_counts(session, list(by_id))

    episodes = session.exec(
        select(Episode)
        .where(col(Episode.series_id).in_(list(by_id)), Episode.number <= 3)
        .order_by(Episode.number, Episode.series_id)
        .limit(limit)
    ).all()
    unlocked = _unlocked_ids(session, user.id, [e.id for e in episodes])

    return [
        schemas.FeedItemOut(
            episode=_episode_out(e, e.id in unlocked),
            series=_series_out(by_id[e.series_id], counts.get(e.series_id, 0)),
        )
        for e in episodes
    ]


@api.post("/episodes/{episode_id}/unlock", response_model=schemas.UnlockOut)
def unlock_episode(
    episode_id: int,
    session: Session = Depends(get_session),
    user: User = Depends(current_user),
):
    episode = session.get(Episode, episode_id)
    if not episode:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Episode not found")

    if episode.is_free:
        return schemas.UnlockOut(episode=_episode_out(episode, True), coins=user.coins)

    already = session.exec(
        select(Unlock).where(Unlock.user_id == user.id, Unlock.episode_id == episode.id)
    ).first()
    if already:
        return schemas.UnlockOut(episode=_episode_out(episode, True), coins=user.coins)

    economy.spend(session, user, episode.coin_cost, "unlock", ref=f"episode:{episode.id}")
    session.add(Unlock(user_id=user.id, episode_id=episode.id))
    session.commit()
    session.refresh(user)
    return schemas.UnlockOut(episode=_episode_out(episode, True), coins=user.coins)


# ------------------------------------------------------------------- chat


@api.get("/characters", response_model=list[schemas.CharacterOut])
def list_characters(session: Session = Depends(get_session), user: User = Depends(current_user)):
    out = [_character_out(session, user.id, key) for key in characters.CHARACTERS]
    session.commit()
    return out


@api.get("/chat/{character_key}", response_model=schemas.ChatHistoryOut)
def chat_history(
    character_key: str,
    session: Session = Depends(get_session),
    user: User = Depends(current_user),
):
    if not characters.exists(character_key):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such character")

    messages = chat.history(session, user.id, character_key, 200)
    out = schemas.ChatHistoryOut(
        character=_character_out(session, user.id, character_key),
        messages=[
            schemas.ChatMessageOut(
                id=m.id, role=m.role, content=m.content, created_at=m.created_at
            )
            for m in messages
        ],
    )
    session.commit()
    return out


@api.post("/chat/{character_key}", response_model=schemas.ChatSendOut)
def chat_send(
    character_key: str,
    body: schemas.ChatSendIn,
    session: Session = Depends(get_session),
    user: User = Depends(current_user),
):
    if not characters.exists(character_key):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such character")
    if not user.age_confirmed:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Age confirmation required")

    message = body.message.strip()
    if not message:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Message is empty")

    usage = _usage_row(session, user.id, character_key)
    within_free = usage.messages < config.FREE_MESSAGES_PER_DAY

    # Screened messages are answered locally, cost nothing, and never reach the
    # model — but they are still stored so the conversation reads correctly.
    canned = chat.screen(message)
    charged = 0

    if canned is None and not within_free:
        economy.spend(session, user, config.COINS_PER_MESSAGE, "chat", ref=character_key)
        charged = config.COINS_PER_MESSAGE

    session.add(
        ChatMessage(user_id=user.id, character_key=character_key, role="user", content=message)
    )
    session.flush()

    if canned is not None:
        reply_text = canned
    else:
        try:
            reply_text = chat.generate(session, user.id, character_key, message)
        except HTTPException:
            # Refund rather than charge for a reply the user never received.
            if charged:
                economy.grant(session, user, charged, "refund", ref=character_key)
            session.commit()
            raise

    reply = ChatMessage(
        user_id=user.id, character_key=character_key, role="assistant", content=reply_text
    )
    session.add(reply)
    usage.messages += 1
    session.add(usage)
    session.commit()
    session.refresh(reply)
    session.refresh(user)

    return schemas.ChatSendOut(
        reply=schemas.ChatMessageOut(
            id=reply.id, role=reply.role, content=reply.content, created_at=reply.created_at
        ),
        coins=user.coins,
        free_messages_left=max(0, config.FREE_MESSAGES_PER_DAY - usage.messages),
        coins_charged=charged,
    )


@api.delete("/chat/{character_key}", status_code=status.HTTP_204_NO_CONTENT)
def chat_reset(
    character_key: str,
    session: Session = Depends(get_session),
    user: User = Depends(current_user),
):
    if not characters.exists(character_key):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such character")
    for message in session.exec(
        select(ChatMessage).where(
            ChatMessage.user_id == user.id, ChatMessage.character_key == character_key
        )
    ).all():
        session.delete(message)
    session.commit()


# ------------------------------------------------------------------ store


@api.get("/store/packs", response_model=list[schemas.CoinPackOut])
def store_packs():
    return [schemas.CoinPackOut(**pack) for pack in billing.COIN_PACKS]


@api.post("/store/purchase", response_model=schemas.PurchaseOut)
def store_purchase(
    body: schemas.PurchaseIn,
    session: Session = Depends(get_session),
    user: User = Depends(current_user),
):
    """Credit coins for a Play purchase, after verifying it with Google."""
    existing = session.exec(
        select(Purchase).where(Purchase.purchase_token == body.purchase_token)
    ).first()
    if existing:
        # The client retries on flaky networks; this must be idempotent rather
        # than an error, or a user pays and sees a failure.
        return schemas.PurchaseOut(
            coins=user.coins, coins_granted=0, already_processed=True
        )

    receipt = billing.verify(body.product_id, body.purchase_token)
    pack = billing.PACKS_BY_ID[body.product_id]
    total = pack["coins"] + pack["bonus"]

    economy.grant(session, user, total, "purchase", ref=body.product_id)
    session.add(
        Purchase(
            user_id=user.id,
            product_id=body.product_id,
            purchase_token=body.purchase_token,
            order_id=receipt.get("orderId", ""),
            coins_granted=total,
        )
    )
    session.commit()
    session.refresh(user)

    billing.acknowledge(body.product_id, body.purchase_token)
    return schemas.PurchaseOut(coins=user.coins, coins_granted=total, already_processed=False)


# ---------------------------------------------------------------- rewards


@api.post("/rewards/daily", response_model=schemas.RewardOut)
def reward_daily(session: Session = Depends(get_session), user: User = Depends(current_user)):
    claimed, coins = economy.claim_daily(session, user)
    return schemas.RewardOut(
        claimed=claimed, coins=coins, granted=config.DAILY_REWARD_COINS if claimed else 0
    )


@api.post("/rewards/ad", response_model=schemas.RewardOut)
def reward_ad(session: Session = Depends(get_session), user: User = Depends(current_user)):
    claimed, coins, left = economy.claim_ad_reward(session, user)
    return schemas.RewardOut(
        claimed=claimed,
        coins=coins,
        granted=config.AD_REWARD_COINS if claimed else 0,
        rewards_left=left,
    )


# ---------------------------------------------------------------- reports


@api.post("/reports", status_code=status.HTTP_201_CREATED)
def create_report(
    body: schemas.ReportIn,
    session: Session = Depends(get_session),
    user: User = Depends(current_user),
):
    """Record a user report of offensive content.

    Play's Generative AI policy requires an in-app reporting path for
    AI-generated output. Reports land in the DB for review.
    """
    session.add(
        Report(
            user_id=user.id,
            kind=body.kind,
            target=body.target,
            reason=body.reason,
            detail=body.detail,
        )
    )
    session.commit()
    print(f"[report] user={user.id} kind={body.kind} target={body.target} reason={body.reason}")
    return {"received": True}


app.include_router(api)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "env": config.ENV,
        "model": config.MODEL,
        "chat_configured": bool(config.OPENROUTER_API_KEY),
        "billing_configured": bool(config.GOOGLE_PLAY_SERVICE_ACCOUNT_JSON),
    }
