"""Coin balance changes.

Every mutation goes through here so the ledger and the cached balance on the
user row can never drift apart.
"""

from datetime import date

from fastapi import HTTPException, status
from sqlmodel import Session

import config
from models import CoinLedger, User


class InsufficientCoins(HTTPException):
    def __init__(self, needed: int, balance: int):
        super().__init__(
            status.HTTP_402_PAYMENT_REQUIRED,
            {"error": "insufficient_coins", "needed": needed, "balance": balance},
        )


def grant(session: Session, user: User, amount: int, reason: str, ref: str = "") -> User:
    if amount <= 0:
        raise ValueError("grant amount must be positive")
    user.coins += amount
    session.add(user)
    session.add(CoinLedger(user_id=user.id, delta=amount, reason=reason, ref=ref))
    return user


def spend(session: Session, user: User, amount: int, reason: str, ref: str = "") -> User:
    if amount < 0:
        raise ValueError("spend amount must be non-negative")
    if amount == 0:
        return user
    if user.coins < amount:
        raise InsufficientCoins(needed=amount, balance=user.coins)
    user.coins -= amount
    session.add(user)
    session.add(CoinLedger(user_id=user.id, delta=-amount, reason=reason, ref=ref))
    return user


def claim_daily(session: Session, user: User) -> tuple[bool, int]:
    """Grant the once-a-day login reward. Returns (claimed, balance)."""
    today = date.today()
    if user.last_daily_claim == today:
        return False, user.coins
    user.last_daily_claim = today
    grant(session, user, config.DAILY_REWARD_COINS, "daily")
    session.commit()
    session.refresh(user)
    return True, user.coins


def claim_ad_reward(session: Session, user: User) -> tuple[bool, int, int]:
    """Grant coins for a completed rewarded ad. Returns (claimed, balance, left)."""
    today = date.today()
    if user.ad_rewards_date != today:
        user.ad_rewards_date = today
        user.ad_rewards_today = 0

    if user.ad_rewards_today >= config.AD_REWARDS_PER_DAY:
        session.add(user)
        session.commit()
        return False, user.coins, 0

    user.ad_rewards_today += 1
    grant(session, user, config.AD_REWARD_COINS, "ad")
    session.commit()
    session.refresh(user)
    return True, user.coins, config.AD_REWARDS_PER_DAY - user.ad_rewards_today
