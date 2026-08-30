"""Google Play purchase verification.

The client tells us it bought coins. That claim is worthless on its own — an
APK can be patched to say anything. So every purchase token is checked against
Google's Android Publisher API before a single coin is credited, and the token
is stored with a unique constraint so the same purchase can never be replayed.
"""

import json
import threading

import httpx
from fastapi import HTTPException, status

import config

# Coin packs. product_id must match the in-app product IDs created in the Play
# Console exactly, and the coin amounts here are authoritative — the client's
# copy is display only.
COIN_PACKS = [
    {"product_id": "coins_100", "coins": 100, "bonus": 0, "label": "100 coins"},
    {"product_id": "coins_300", "coins": 300, "bonus": 30, "label": "300 coins", "tag": "+10% bonus"},
    {"product_id": "coins_700", "coins": 700, "bonus": 105, "label": "700 coins", "tag": "+15% bonus"},
    {"product_id": "coins_1500", "coins": 1500, "bonus": 300, "label": "1500 coins", "tag": "Best value", "best": True},
    {"product_id": "coins_4000", "coins": 4000, "bonus": 1000, "label": "4000 coins", "tag": "+25% bonus"},
]

PACKS_BY_ID = {p["product_id"]: p for p in COIN_PACKS}

_credentials = None
_credentials_lock = threading.Lock()

PURCHASE_STATE_PURCHASED = 0
CONSUMPTION_STATE_CONSUMED = 1


class PurchaseInvalid(HTTPException):
    def __init__(self, detail: str):
        super().__init__(status.HTTP_400_BAD_REQUEST, detail)


def _get_credentials():
    """Lazily build service-account credentials from the env var."""
    global _credentials
    with _credentials_lock:
        if _credentials is None:
            from google.oauth2 import service_account

            info = json.loads(config.GOOGLE_PLAY_SERVICE_ACCOUNT_JSON)
            _credentials = service_account.Credentials.from_service_account_info(
                info, scopes=["https://www.googleapis.com/auth/androidpublisher"]
            )
        if not _credentials.valid:
            from google.auth.transport.requests import Request

            _credentials.refresh(Request())
        return _credentials


def _publisher_url(product_id: str, token: str) -> str:
    return (
        "https://androidpublisher.googleapis.com/androidpublisher/v3/applications/"
        f"{config.ANDROID_PACKAGE_NAME}/purchases/products/{product_id}/tokens/{token}"
    )


def verify(product_id: str, purchase_token: str) -> dict:
    """Confirm a purchase with Google. Returns the purchase resource.

    Raises PurchaseInvalid for anything that is not a completed, unconsumed
    purchase of a product we sell.
    """
    if product_id not in PACKS_BY_ID:
        raise PurchaseInvalid(f"Unknown product {product_id!r}")

    if not config.GOOGLE_PLAY_SERVICE_ACCOUNT_JSON:
        if config.ALLOW_UNVERIFIED_PURCHASES:
            print(f"[billing] DEV MODE: crediting {product_id} without verification")
            return {"orderId": f"dev-{purchase_token[:16]}", "purchaseState": PURCHASE_STATE_PURCHASED}
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Billing is not configured on this server.",
        )

    creds = _get_credentials()
    try:
        response = httpx.get(
            _publisher_url(product_id, purchase_token),
            headers={"Authorization": f"Bearer {creds.token}"},
            timeout=20.0,
        )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Could not reach Google Play."
        ) from exc

    if response.status_code == 404:
        raise PurchaseInvalid("Purchase not found.")
    if response.status_code != 200:
        print(f"[billing] verify failed {response.status_code}: {response.text[:300]}")
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Verification failed.")

    purchase = response.json()
    if purchase.get("purchaseState") != PURCHASE_STATE_PURCHASED:
        raise PurchaseInvalid("Purchase is not in a completed state.")
    # A consumed token means it was already redeemed — either a replay or a
    # duplicate client retry. The DB constraint catches the latter; reject here
    # so a stolen token from another install is useless.
    if purchase.get("consumptionState") == CONSUMPTION_STATE_CONSUMED:
        raise PurchaseInvalid("Purchase has already been redeemed.")
    return purchase


def acknowledge(product_id: str, purchase_token: str) -> None:
    """Tell Google we granted the entitlement.

    Play automatically refunds any purchase left unacknowledged for three days,
    so this is not optional once coins have been credited.
    """
    if not config.GOOGLE_PLAY_SERVICE_ACCOUNT_JSON:
        return
    creds = _get_credentials()
    try:
        response = httpx.post(
            _publisher_url(product_id, purchase_token) + ":acknowledge",
            headers={"Authorization": f"Bearer {creds.token}"},
            json={},
            timeout=20.0,
        )
        if response.status_code not in (200, 204):
            print(f"[billing] acknowledge failed {response.status_code}: {response.text[:300]}")
    except httpx.HTTPError as exc:
        # Coins are already credited; a failed acknowledgement is worth a loud
        # log but must not fail the user's request.
        print(f"[billing] acknowledge error: {exc}")
