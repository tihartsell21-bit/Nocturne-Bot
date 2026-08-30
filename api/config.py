"""Runtime configuration. Everything comes from the environment on Railway."""

import os

from dotenv import load_dotenv

load_dotenv()


def _flag(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}


# --- Core ---------------------------------------------------------------
APP_NAME = "Eridian"
ENV = os.getenv("ENV", "development")
IS_PROD = ENV == "production"

# Railway injects DATABASE_URL for its Postgres plugin. SQLite keeps local dev
# zero-setup. SQLAlchemy needs the postgresql:// scheme, Railway hands out
# postgres:// — normalise it.
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./eridian.db")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

# Signing key for device session tokens. Generated per-boot in dev so nobody
# ships a default secret to production by accident.
JWT_SECRET = os.getenv("JWT_SECRET") or os.urandom(32).hex()
JWT_ALGORITHM = "HS256"
JWT_TTL_DAYS = int(os.getenv("JWT_TTL_DAYS", "90"))

CORS_ORIGINS = [o for o in os.getenv("CORS_ORIGINS", "*").split(",") if o]

# --- Model / chat -------------------------------------------------------
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL = os.getenv("MODEL", "x-ai/grok-4.20")
MAX_TOKENS = int(os.getenv("MAX_TOKENS", "700"))
MAX_HISTORY = int(os.getenv("MAX_HISTORY", "30"))
CHAT_TIMEOUT_SECONDS = float(os.getenv("CHAT_TIMEOUT_SECONDS", "60"))

# Free messages per character per day before a coin is charged.
FREE_MESSAGES_PER_DAY = int(os.getenv("FREE_MESSAGES_PER_DAY", "10"))
COINS_PER_MESSAGE = int(os.getenv("COINS_PER_MESSAGE", "1"))

# --- Economy ------------------------------------------------------------
SIGNUP_BONUS_COINS = int(os.getenv("SIGNUP_BONUS_COINS", "60"))
DAILY_REWARD_COINS = int(os.getenv("DAILY_REWARD_COINS", "15"))
AD_REWARD_COINS = int(os.getenv("AD_REWARD_COINS", "10"))
AD_REWARDS_PER_DAY = int(os.getenv("AD_REWARDS_PER_DAY", "5"))

# --- Google Play billing ------------------------------------------------
ANDROID_PACKAGE_NAME = os.getenv("ANDROID_PACKAGE_NAME", "com.eridianhouse.app")
# Contents of a Google Cloud service-account JSON with the Android Publisher
# role, pasted into a single Railway variable. Absent => dev mode.
GOOGLE_PLAY_SERVICE_ACCOUNT_JSON = os.getenv("GOOGLE_PLAY_SERVICE_ACCOUNT_JSON")
# Escape hatch for emulator/local testing. MUST stay false in production:
# it credits coins without verifying the purchase against Google.
ALLOW_UNVERIFIED_PURCHASES = _flag("ALLOW_UNVERIFIED_PURCHASES") and not IS_PROD

# --- Media --------------------------------------------------------------
# Base URL episodes are served from (CDN or object store). Episode rows hold
# paths relative to this so the storage host can change without a migration.
MEDIA_BASE_URL = os.getenv("MEDIA_BASE_URL", "").rstrip("/")

SUPPORT_EMAIL = os.getenv("SUPPORT_EMAIL", "support@eridianhouse.com")
