"""Central configuration for Telegram Product Finder.

Values come from the .env file when present, otherwise the defaults below are used.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _env_int(name: str, default: int) -> int:
    value = os.getenv(name, "").strip()
    return int(value) if value else default


def _env_float(name: str, default: float) -> float:
    value = os.getenv(name, "").strip()
    return float(value) if value else default


# ---------------------------------------------------------------- Telegram
API_ID = _env_int("API_ID", 0)
API_HASH = os.getenv("API_HASH", "").strip()
SESSION_STRING = os.getenv("SESSION_STRING", "").strip()

# Channel usernames (without @ or https://t.me/). The CHANNELS variable in .env
# overrides this list. Example: CHANNELS=channel1,channel2,channel3
DEFAULT_CHANNELS: list[str] = [
    # "example_wholesale_channel",
]


def _parse_channels(raw: str) -> list[str]:
    channels = []
    for item in raw.split(","):
        name = item.strip()
        for prefix in ("https://t.me/", "http://t.me/", "t.me/", "@"):
            if name.startswith(prefix):
                name = name[len(prefix):]
        name = name.strip("/")
        if name and name not in channels:
            channels.append(name)
    return channels


CHANNELS: list[str] = _parse_channels(os.getenv("CHANNELS", "")) or DEFAULT_CHANNELS

# Number of most recent photo messages pulled from each channel.
MESSAGES_PER_CHANNEL = _env_int("MESSAGES_PER_CHANNEL", 500)

# ---------------------------------------------------------------- Storage
DATA_DIR = Path(os.getenv("DATA_DIR", BASE_DIR / "data"))
IMAGES_DIR = DATA_DIR / "images"            # data/images/<channel>/<message_id>.jpg
MESSAGES_FILE = DATA_DIR / "messages.jsonl"  # one JSON line per downloaded photo
INDEX_FILE = DATA_DIR / "index.faiss"        # FAISS vectors
INDEX_META_FILE = DATA_DIR / "index_meta.json"  # metadata aligned with FAISS ids
SESSION_FILE = DATA_DIR / "telegram"         # used only when SESSION_STRING is empty

# ---------------------------------------------------------------- Model
# Free open_clip weights. ViT-B-32/laion2b is fast on CPU; for better accuracy try
# CLIP_MODEL=ViT-L-14 CLIP_PRETRAINED=laion2b_s32b_b82k (slower, rebuild the index).
CLIP_MODEL = os.getenv("CLIP_MODEL", "ViT-B-32")
CLIP_PRETRAINED = os.getenv("CLIP_PRETRAINED", "laion2b_s34b_b79k")
EMBED_BATCH_SIZE = _env_int("EMBED_BATCH_SIZE", 32)

# ---------------------------------------------------------------- Search
# Cosine similarity (0..1). ~0.90+ is usually the same product, 0.80-0.90 very similar.
SIMILARITY_THRESHOLD = _env_float("SIMILARITY_THRESHOLD", 0.80)
TOP_K = _env_int("TOP_K", 20)


def ensure_dirs() -> None:
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
