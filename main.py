"""Command line entry point.

  python main.py login                 # one-time: create SESSION_STRING for .env
  python main.py scrape [--limit N]    # download photos from the channels
  python main.py index [--rebuild]     # compute CLIP embeddings -> FAISS
  python main.py update [--limit N]    # scrape + index
  python main.py search IMAGE [--top-k K] [--threshold T] [--all]
  python main.py app                   # launch the Streamlit UI
"""
import argparse
import asyncio
import logging
import subprocess
import sys
from pathlib import Path

import config


def cmd_login(_args) -> None:
    from scraper import create_session_string

    session = asyncio.run(create_session_string())
    print("\nLogin OK. Put this line in your .env file:\n")
    print(f"SESSION_STRING={session}\n")


def cmd_scrape(args) -> None:
    from scraper import run_scrape

    channels = args.channels.split(",") if args.channels else None
    new = run_scrape(channels=channels, limit=args.limit)
    print(f"Done: {new} new photos saved in {config.IMAGES_DIR}")


def cmd_index(args) -> None:
    from embedder import build_index

    added = build_index(rebuild=args.rebuild)
    print(f"Done: {added} images added to {config.INDEX_FILE}")


def cmd_update(args) -> None:
    cmd_scrape(args)
    args.rebuild = False
    cmd_index(args)


def cmd_search(args) -> None:
    from searcher import Searcher

    if not Path(args.image).exists():
        sys.exit(f"Image not found: {args.image}")
    searcher = Searcher()
    if not searcher.size:
        sys.exit("Index is empty. Run: python main.py update")
    results = searcher.search(args.image, top_k=args.top_k, threshold=args.threshold,
                              one_per_channel=not args.all)
    if not results:
        print("No matches above the threshold.")
        return
    for i, r in enumerate(results, 1):
        print(f"{i:>2}. {r['percent']:>5.1f}%  @{r['channel']:<25} {r['link']}  ({(r.get('date') or '')[:10]})")


def cmd_app(_args) -> None:
    app = Path(__file__).with_name("app.py")
    subprocess.run([sys.executable, "-m", "streamlit", "run", str(app)], check=False)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    for noisy in ("telethon", "faiss", "open_clip", "httpx", "httpx2", "httpcore", "huggingface_hub"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    parser = argparse.ArgumentParser(description="Telegram Product Finder")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("login", help="create a Telegram SESSION_STRING").set_defaults(func=cmd_login)

    for name, func in (("scrape", cmd_scrape), ("update", cmd_update)):
        p = sub.add_parser(name)
        p.add_argument("--limit", type=int, default=None, help="photo messages per channel")
        p.add_argument("--channels", default=None, help="comma separated, overrides .env")
        p.set_defaults(func=func)

    p = sub.add_parser("index")
    p.add_argument("--rebuild", action="store_true", help="re-embed everything from scratch")
    p.set_defaults(func=cmd_index)

    p = sub.add_parser("search")
    p.add_argument("image")
    p.add_argument("--top-k", type=int, default=config.TOP_K)
    p.add_argument("--threshold", type=float, default=config.SIMILARITY_THRESHOLD)
    p.add_argument("--all", action="store_true", help="show several matches per channel")
    p.set_defaults(func=cmd_search)

    sub.add_parser("app", help="launch the Streamlit UI").set_defaults(func=cmd_app)

    args = parser.parse_args()
    try:
        args.func(args)
    except RuntimeError as exc:
        sys.exit(f"Error: {exc}")


if __name__ == "__main__":
    main()
