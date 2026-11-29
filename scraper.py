"""Download photos and message info from Telegram channels with Telethon."""
import asyncio
import json
import logging
from pathlib import Path

from telethon import TelegramClient
from telethon.errors import (
    ChannelPrivateError,
    UsernameInvalidError,
    UsernameNotOccupiedError,
)
from telethon.sessions import StringSession
from telethon.tl.types import InputMessagesFilterPhotos
from tqdm import tqdm

import config

log = logging.getLogger(__name__)


def message_link(channel: str, message_id: int) -> str:
    return f"https://t.me/{channel}/{message_id}"


def make_client() -> TelegramClient:
    if not config.API_ID or not config.API_HASH:
        raise RuntimeError(
            "API_ID and API_HASH are missing. Get them free at https://my.telegram.org "
            "and put them in the .env file."
        )
    session = StringSession(config.SESSION_STRING) if config.SESSION_STRING else str(config.SESSION_FILE)
    client = TelegramClient(session, config.API_ID, config.API_HASH)
    client.flood_sleep_threshold = 120  # auto-sleep on FloodWait up to 2 minutes
    return client


def load_records() -> dict[str, dict]:
    """Return already downloaded records keyed by 'channel/message_id'."""
    records: dict[str, dict] = {}
    if config.MESSAGES_FILE.exists():
        with open(config.MESSAGES_FILE, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    rec = json.loads(line)
                    records[f"{rec['channel']}/{rec['message_id']}"] = rec
    return records


async def scrape_channel(client: TelegramClient, channel: str, limit: int, known: dict[str, dict]) -> list[dict]:
    """Download the last `limit` photo messages of one channel. Returns new records."""
    entity = await client.get_entity(channel)
    username = getattr(entity, "username", None) or channel
    title = getattr(entity, "title", username)
    channel_dir = config.IMAGES_DIR / username
    channel_dir.mkdir(parents=True, exist_ok=True)

    new_records = []
    progress = tqdm(total=limit, desc=f"@{username}", unit="img")
    async for msg in client.iter_messages(entity, limit=limit, filter=InputMessagesFilterPhotos):
        progress.update(1)
        if not msg.photo:
            continue
        key = f"{username}/{msg.id}"
        image_path = channel_dir / f"{msg.id}.jpg"
        if key in known and image_path.exists():
            continue
        try:
            await client.download_media(msg, file=str(image_path))
        except Exception as exc:  # network hiccup on one photo shouldn't stop the run
            log.warning("Failed to download %s: %s", key, exc)
            continue
        # Albums: the caption sits on one message of the group; keep grouped_id to share it.
        record = {
            "channel": username,
            "channel_title": title,
            "message_id": msg.id,
            "grouped_id": msg.grouped_id,
            "date": msg.date.isoformat() if msg.date else None,
            "caption": msg.message or "",
            "link": message_link(username, msg.id),
            "image_path": str(image_path.relative_to(config.DATA_DIR)),
        }
        new_records.append(record)
        known[key] = record
    progress.close()

    # Fill empty album captions from the sibling that has text.
    by_group: dict[int, str] = {}
    for rec in list(known.values()):
        if rec["channel"] == username and rec.get("grouped_id") and rec["caption"]:
            by_group[rec["grouped_id"]] = rec["caption"]
    for rec in new_records:
        if not rec["caption"] and rec.get("grouped_id") in by_group:
            rec["caption"] = by_group[rec["grouped_id"]]
    return new_records


async def scrape_all(channels: list[str] | None = None, limit: int | None = None) -> int:
    """Scrape every configured channel. Returns the number of new photos saved."""
    channels = channels or config.CHANNELS
    limit = limit or config.MESSAGES_PER_CHANNEL
    if not channels:
        raise RuntimeError("No channels configured. Set CHANNELS in .env (comma separated usernames).")
    config.ensure_dirs()
    known = load_records()
    total_new = 0

    client = make_client()
    await client.start()  # prompts for phone/code only when no valid session exists
    try:
        for channel in channels:
            try:
                new = await scrape_channel(client, channel, limit, known)
            except (UsernameInvalidError, UsernameNotOccupiedError, ValueError):
                log.error("Channel '%s' not found, skipping.", channel)
                continue
            except ChannelPrivateError:
                log.error("Channel '%s' is private or you are banned, skipping.", channel)
                continue
            if new:
                with open(config.MESSAGES_FILE, "a", encoding="utf-8") as fh:
                    for rec in new:
                        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            total_new += len(new)
            log.info("@%s: %d new photos", channel, len(new))
    finally:
        await client.disconnect()
    return total_new


async def create_session_string() -> str:
    """Interactive login (phone + code) that prints a reusable SESSION_STRING."""
    if not config.API_ID or not config.API_HASH:
        raise RuntimeError("Set API_ID and API_HASH in .env first.")
    async with TelegramClient(StringSession(), config.API_ID, config.API_HASH) as client:
        return client.session.save()


def run_scrape(channels: list[str] | None = None, limit: int | None = None) -> int:
    return asyncio.run(scrape_all(channels, limit))
