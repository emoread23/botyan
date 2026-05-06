"""Bot entry point — long polling."""
from __future__ import annotations

import logging
import os

from telegram.ext import Application

from .config import TELEGRAM_BOT_TOKEN
from .handlers import build_handlers


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("google").setLevel(logging.WARNING)


def main() -> None:
    setup_logging()
    if not TELEGRAM_BOT_TOKEN:
        raise SystemExit("TELEGRAM_BOT_TOKEN is not set")

    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    for handler in build_handlers():
        app.add_handler(handler)

    logging.info("Bot starting (polling). Press Ctrl+C to stop.")
    app.run_polling(allowed_updates=None, drop_pending_updates=True)


if __name__ == "__main__":
    main()
