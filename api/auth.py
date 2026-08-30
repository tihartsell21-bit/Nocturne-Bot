"""Anonymous device authentication.

The app generates a random device id on first launch, trades it for a signed
token, and sends that token as a bearer on every request. No email, no
password, no third-party identity provider — which keeps the Play data-safety
declaration small and the signup funnel frictionless.
"""

from datetime import datetime, timedelta

import jwt
from fastapi import Depends, Header, HTTPException, status
from sqlmodel import Session, select

import config
from db import get_session
from models import CoinLedger, User


def issue_token(user_id: int) -> str:
    payload = {
        "sub": str(user_id),
        "iat": datetime.utcnow(),
        "exp": datetime.utcnow() + timedelta(days=config.JWT_TTL_DAYS),
    }
    return jwt.encode(payload, config.JWT_SECRET, algorithm=config.JWT_ALGORITHM)


def get_or_create_user(session: Session, device_id: str) -> User:
    user = session.exec(select(User).where(User.device_id == device_id)).first()
    if user and not user.is_deleted:
        return user

    # A deleted account's device id is released, so a reinstall starts clean
    # rather than resurrecting data the user asked us to erase.
    if user and user.is_deleted:
        user.device_id = f"{device_id}:deleted:{user.id}"
        session.add(user)
        session.flush()

    user = User(device_id=device_id, coins=config.SIGNUP_BONUS_COINS)
    session.add(user)
    session.flush()
    session.add(
        CoinLedger(user_id=user.id, delta=config.SIGNUP_BONUS_COINS, reason="signup")
    )
    session.commit()
    session.refresh(user)
    return user


def current_user(
    authorization: str = Header(default=""),
    session: Session = Depends(get_session),
) -> User:
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing bearer token")

    try:
        payload = jwt.decode(token, config.JWT_SECRET, algorithms=[config.JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired")
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token")

    user = session.get(User, int(payload["sub"]))
    if not user or user.is_deleted:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account not found")
    return user
