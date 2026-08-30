# Eridian House Monorepo

Five Discord bots, plus the Eridian mobile app and the API behind it. Each
piece deploys independently.

## What's here

| Path | What it is | Deploys to |
|---|---|---|
| `nocturne/` `caleb/` `gabe/` `silas/` `kael/` | Discord bots, one Railway service each | Railway |
| `api/` | API for the mobile app: catalog, coins, Play billing, character chat | Railway |
| `mobile/` | Eridian — the Google Play app (Expo / React Native) | Google Play via EAS |
| `tools/` | `sync_personas.py`, which ports bot prompts into the app | — |
| `docs/` | [Play launch guide](docs/play-launch.md), [privacy policy](docs/privacy-policy.md) | — |

The bots and the app share characters but not policy: Discord lets the boys
escalate, Google Play does not. `tools/sync_personas.py` copies each persona
into `api/personas.py`, drops the sections driving explicit escalation, and
appends an app-safe conduct block. **Edit prompts in the bots, then re-run the
script** — CI fails if the two drift apart.

## Discord bots

| Folder | Bot | Model |
|---|---|---|
| `nocturne/` | Nocturne — the Architect of the house | `x-ai/grok-4.20` |
| `caleb/` | Caleb — charm wrapped around danger | `anthropic/claude-opus-4.6` |
| `gabe/` | Gabriel — the soldier who came home | `anthropic/claude-opus-4.6` |
| `silas/` | Silas — the man of faith, falling | `anthropic/claude-opus-4.6` |
| `kael/` | Kael — says little, means all of it | `anthropic/claude-opus-4.6` |

## Repository layout

```
.
├── <bot-name>/
│   ├── bot.py              # entry point
│   ├── requirements.txt    # python deps
│   ├── Procfile            # Railway start command (worker: python bot.py)
│   └── .env.example        # required env vars (copy to .env locally)
├── .gitignore              # excludes .env, venvs, caches, *_stats/
└── README.md
```

Each bot folder is **self-contained**: own deps, own start command, own env vars.

## Per-bot commands

When mentioned in a server (or DM'd), each bot responds to:

- `!<name>_clear` — clear the channel's conversation history (works for any user)
- `!<name>_stats` — show usage stats (server admins only)

Where `<name>` is the bot's lowercase name: `!caleb_stats`, `!nocturne_clear`, etc.

## Running a bot locally

```bash
cd <bot-name>
cp .env.example .env       # then fill in real keys
pip install -r requirements.txt
python bot.py
```

## Deploying to Railway

Create **one Railway service per bot** in the same Railway project:

1. In your Railway project, click **+ New** → **GitHub Repo** → pick this repo.
2. Open the new service's **Settings** → **Service** → set **Root Directory** to the bot's folder (e.g. `caleb`).
3. Railway detects the `Procfile` automatically and runs `python bot.py`.
4. Under **Variables**, add:
   - `DISCORD_TOKEN` — that bot's Discord token (each bot has its own).
   - `OPENROUTER_API_KEY` — can be shared across services if you want billing in one place, or per-bot if you want to isolate spend.
5. **Deploy.**

Repeat for each of the 5 bot folders. Services run, scale, and log independently.

### ⚠️ Stats persistence on Railway

Each bot writes per-user stats to `./<name>_stats/*.json`. Railway's default filesystem is **ephemeral** — these files are wiped on every redeploy or restart.

Options:

- **Accept it** — stats reset on each restart. Fine if they're nice-to-have.
- **Attach a Railway Volume** to each service, mounted at the bot's `_stats` directory. Persists across restarts.
- **Move to a database** (Postgres, Railway's built-in, etc.) — most durable.

## Required Discord intents

In the Discord Developer Portal, under each bot's **Bot** tab, enable:

- **Message Content Intent**

Without it the bots cannot see message text and won't reply to mentions.

## Security

- **Never commit `.env`** — it's gitignored.
- Every bot reads credentials from environment variables only.
- If a key is ever committed, **rotate it immediately**: Discord Developer Portal for tokens, OpenRouter dashboard for API keys. Git history exposes leaked keys permanently until rotated.

---

# The mobile app

`mobile/` is **Eridian**: a vertical short-drama feed where viewers can also
talk to the characters who star in the series. Free opening episodes hook a
viewer; coins unlock the rest; conversations bring them back.

## Running it locally

Two terminals.

**API:**
```bash
cd api
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env        # add OPENROUTER_API_KEY
.venv/bin/uvicorn main:app --reload --port 8000
```

**App:**
```bash
cd mobile
npm install
npm start                   # then press 'a' for an Android emulator
```

An Android emulator reaches a local API at `http://10.0.2.2:8000`, which is
already the default. On a physical device, set `EXPO_PUBLIC_API_URL` to your
machine's LAN address.

> Play Billing needs a real build, not Expo Go. Use
> `npx eas build --profile development` and install that once; after it, `npm
> start` works normally.

## Checks

```bash
cd api    && .venv/bin/python smoke_test.py   # full request path, model stubbed
cd mobile && npm run typecheck
python3 tools/sync_personas.py                # regenerate app personas
```

## Shipping to Google Play

See **[docs/play-launch.md](docs/play-launch.md)** — Railway setup, Play Console
config, in-app product IDs, the billing service account, content rating, the
data-safety answers, and the pre-publish checklist.

The one thing to know up front: a new **individual** Play developer account
must run a closed test with **12 testers for 14 consecutive days** before it
can apply for production access. Organisation accounts skip this. It is the
longest pole in the launch — start it early.

## Security notes for the app

- The OpenRouter key lives **only** in the API service. An APK can be unpacked;
  anything in `mobile/` is public.
- `EXPO_PUBLIC_*` variables are inlined into the JS bundle at build time. Never
  put a secret in one.
- Coin amounts are decided by the server. The client's copy is display only.
- Purchases are credited only after the server verifies the token with Google,
  and finished as consumable only after that.
