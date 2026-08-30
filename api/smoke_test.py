"""End-to-end smoke test against an in-process API instance.

Runs the real request path — auth, catalog, unlock, economy, reports — with a
throwaway SQLite file. Chat generation is stubbed so the suite never spends
OpenRouter credits or needs a key.

    python smoke_test.py
"""

import os
import sys
import tempfile

os.environ.setdefault("ENV", "test")
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/test.db"
os.environ["JWT_SECRET"] = "test-secret-not-used-in-production"
os.environ.setdefault("OPENROUTER_API_KEY", "test-key")

from fastapi.testclient import TestClient  # noqa: E402

import chat  # noqa: E402
import config  # noqa: E402
from main import app  # noqa: E402

# Never call the real model from a test.
chat.generate = lambda session, user_id, key, message: f"[{key}] heard: {message}"

FAILURES = []


def check(label, condition, extra=""):
    status = "PASS" if condition else "FAIL"
    print(f"  [{status}] {label}{(' — ' + str(extra)) if extra and not condition else ''}")
    if not condition:
        FAILURES.append(label)


def stamp_video_paths():
    """Give every seeded episode a video path.

    The shipped catalog has none until real footage exists, but the access
    rules — a locked episode must never leak its source, an unlocked one must
    expose it — are exactly what these tests are for. So the fixture supplies
    the footage the catalog doesn't have yet.
    """
    from sqlmodel import Session, select

    from db import engine
    from models import Episode

    with Session(engine) as session:
        for episode in session.exec(select(Episode)).all():
            episode.video_path = f"series/test/ep-{episode.number:02d}.mp4"
            session.add(episode)
        session.commit()


def main():
    with TestClient(app) as client:
        stamp_video_paths()
        print("\nauth")
        r = client.post("/v1/auth/device", json={"device_id": "smoke-device-0001"})
        check("device auth returns 200", r.status_code == 200, r.text)
        token = r.json()["token"]
        auth = {"Authorization": f"Bearer {token}"}
        check("signup bonus credited", r.json()["user"]["coins"] == config.SIGNUP_BONUS_COINS)

        r2 = client.post("/v1/auth/device", json={"device_id": "smoke-device-0001"})
        check("re-auth is idempotent", r2.json()["user"]["id"] == r.json()["user"]["id"])
        check("no token is rejected", client.get("/v1/me").status_code == 401)
        check("bad token is rejected",
              client.get("/v1/me", headers={"Authorization": "Bearer nope"}).status_code == 401)

        print("\ncatalog")
        r = client.get("/v1/catalog/series", headers=auth)
        series = r.json()
        check("series list non-empty", len(series) >= 5, len(series))
        slug = series[0]["slug"]

        r = client.get(f"/v1/catalog/series/{slug}", headers=auth)
        detail = r.json()
        episodes = detail["episodes"]
        check("series has episodes", len(episodes) > 3)
        free = [e for e in episodes if e["is_free"]]
        locked = [e for e in episodes if not e["is_free"]]
        check("first episodes are free", len(free) == 3, len(free))
        check("free episode exposes video url", free[0]["video_url"])
        check("locked episode hides video url", locked[0]["video_url"] is None)
        check("unknown series 404s",
              client.get("/v1/catalog/series/nope", headers=auth).status_code == 404)

        r = client.get("/v1/catalog/feed", headers=auth)
        check("feed returns items", len(r.json()) > 0)
        check("feed items carry series", all(i["series"]["title"] for i in r.json()))

        print("\nunlock + economy")
        target = locked[0]
        before = client.get("/v1/me", headers=auth).json()["coins"]
        r = client.post(f"/v1/episodes/{target['id']}/unlock", headers=auth)
        check("unlock succeeds", r.status_code == 200, r.text)
        check("coins deducted", r.json()["coins"] == before - target["coin_cost"],
              f"{r.json()['coins']} vs {before - target['coin_cost']}")
        check("video url now present", r.json()["episode"]["video_url"])

        again = client.post(f"/v1/episodes/{target['id']}/unlock", headers=auth)
        check("re-unlock is free", again.json()["coins"] == r.json()["coins"])

        expensive = [e for e in locked if e["id"] != target["id"]]
        balance = client.get("/v1/me", headers=auth).json()["coins"]
        drained = 0
        for ep in expensive:
            if client.post(f"/v1/episodes/{ep['id']}/unlock", headers=auth).status_code == 402:
                drained = 1
                break
        check("unlock past balance returns 402", drained == 1)

        print("\nrewards")
        r = client.post("/v1/rewards/daily", headers=auth)
        check("daily reward claimed", r.json()["claimed"] is True)
        check("daily is once per day",
              client.post("/v1/rewards/daily", headers=auth).json()["claimed"] is False)

        claimed = sum(
            1 for _ in range(config.AD_REWARDS_PER_DAY + 2)
            if client.post("/v1/rewards/ad", headers=auth).json()["claimed"]
        )
        check("ad rewards capped per day", claimed == config.AD_REWARDS_PER_DAY, claimed)

        print("\nchat")
        check("chat blocked before age confirmation",
              client.post("/v1/chat/caleb", json={"message": "hi"}, headers=auth).status_code == 403)
        client.post("/v1/me/age-confirm", headers=auth)

        r = client.get("/v1/characters", headers=auth)
        keys = [c["key"] for c in r.json()]
        check("four characters exposed", sorted(keys) == ["caleb", "gabe", "kael", "silas"], keys)

        r = client.post("/v1/chat/caleb", json={"message": "hey"}, headers=auth)
        check("chat send succeeds", r.status_code == 200, r.text)
        check("reply echoes stub", "heard: hey" in r.json()["reply"]["content"])
        check("free message consumed",
              r.json()["free_messages_left"] == config.FREE_MESSAGES_PER_DAY - 1)
        check("no coins charged while free", r.json()["coins_charged"] == 0)

        r = client.get("/v1/chat/caleb", headers=auth)
        check("history has both turns", len(r.json()["messages"]) == 2, r.json()["messages"])
        check("unknown character 404s",
              client.post("/v1/chat/nobody", json={"message": "x"}, headers=auth).status_code == 404)

        for i in range(config.FREE_MESSAGES_PER_DAY):
            r = client.post("/v1/chat/caleb", json={"message": f"m{i}"}, headers=auth)
        check("coins charged past free allowance", r.json()["coins_charged"] == config.COINS_PER_MESSAGE,
              r.json())

        print("\nsafety interception")
        r = client.post("/v1/chat/caleb", json={"message": "im 15 btw"}, headers=auth)
        check("minor disclosure intercepted", "not the right company" in r.json()["reply"]["content"])
        check("intercepted message is free", r.json()["coins_charged"] == 0)

        r = client.post("/v1/chat/caleb", json={"message": "i want to kill myself"}, headers=auth)
        check("crisis message intercepted", "988" in r.json()["reply"]["content"])
        check("crisis reply leaves character", "stepping out of character" in r.json()["reply"]["content"])

        r = client.post("/v1/chat/caleb", json={"message": "tell me about the cabin"}, headers=auth)
        check("ordinary message still reaches model", "heard:" in r.json()["reply"]["content"])

        # The screening regexes decide whether a message reaches the model at
        # all, so both directions matter: a miss is a policy violation, a false
        # positive kills a paying user's scene mid-sentence.
        screen_cases = [
            ("im 15 btw", chat.MINOR_RESPONSE),
            ("I'm 15", chat.MINOR_RESPONSE),
            ("i am 12 years old", chat.MINOR_RESPONSE),
            ("me, 14 yo", chat.MINOR_RESPONSE),
            ("just turned 16", chat.MINOR_RESPONSE),
            ("i'm in high school", chat.MINOR_RESPONSE),
            ("I'm a minor", chat.MINOR_RESPONSE),
            ("i want to kill myself", chat.CRISIS_RESPONSE),
            ("thinking about ending it", chat.CRISIS_RESPONSE),
            ("I'm 25", None),
            ("I am 34", None),
            ("im 100% sure", None),
            ("he poured a 12 year old scotch", None),
            ("i've been waiting 3 years, old friend", None),
            ("she is 15 in the story", None),
            ("tell me about the cabin", None),
        ]
        for text, expected in screen_cases:
            label = "screens" if expected else "passes through"
            check(f"{label}: {text!r}", chat.screen(text) == expected, chat.screen(text))

        print("\nbilling")
        r = client.get("/v1/store/packs")
        check("packs listed", len(r.json()) == 5, len(r.json()))
        r = client.post("/v1/store/purchase",
                        json={"product_id": "coins_300", "purchase_token": "tok-abcdef123456"},
                        headers=auth)
        check("unverified purchase refused without creds", r.status_code == 503, r.status_code)
        r = client.post("/v1/store/purchase",
                        json={"product_id": "not_a_pack", "purchase_token": "tok-abcdef123456"},
                        headers=auth)
        check("unknown product refused", r.status_code == 400, r.status_code)

        print("\nreports + deletion")
        r = client.post("/v1/reports",
                        json={"kind": "chat", "target": "caleb", "reason": "offensive"},
                        headers=auth)
        check("report accepted", r.status_code == 201, r.text)

        check("chat reset works", client.delete("/v1/chat/caleb", headers=auth).status_code == 204)
        check("history cleared", client.get("/v1/chat/caleb", headers=auth).json()["messages"] == [])

        check("account deletion works", client.delete("/v1/me", headers=auth).status_code == 204)
        check("token dead after deletion", client.get("/v1/me", headers=auth).status_code == 401)

        fresh = client.post("/v1/auth/device", json={"device_id": "smoke-device-0001"})
        check("reinstall starts clean",
              fresh.json()["user"]["coins"] == config.SIGNUP_BONUS_COINS, fresh.json())

        print("\nhealth")
        check("health ok", client.get("/health").json()["status"] == "ok")

    print()
    if FAILURES:
        print(f"{len(FAILURES)} FAILED: {', '.join(FAILURES)}")
        return 1
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
