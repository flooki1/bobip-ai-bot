"""
Main Entrypoint for Bobip Telegram Bot.
Sets up logging, database initialization, aiogram Dispatcher,
routers, APScheduler, and polling loop.
"""

import asyncio
import logging
import sys
from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties

from config import settings
from database import init_db
from handlers import start, chat, premium, settings as user_settings, admin
from services.auto_message_service import setup_auto_message_scheduler


def configure_logging():
    """Configure secure, structured logging."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[logging.StreamHandler(sys.stdout)]
    )
    # Suppress overly verbose libraries
    logging.getLogger("aiogram").setLevel(logging.INFO)
    logging.getLogger("apscheduler").setLevel(logging.WARNING)


async def main():
    configure_logging()
    logger = logging.getLogger("bobip")
    logger.info("Initializing Bobip Telegram Bot...")

    # Check Bot Token
    if not settings.BOT_TOKEN or settings.BOT_TOKEN.strip() == "":
        logger.error(
            "CRITICAL: BOT_TOKEN is empty! Please set BOT_TOKEN in your .env file."
        )
        sys.exit(1)

    # 1. Initialize SQLite Database
    await init_db()
    logger.info(f"Database initialized at '{settings.DATABASE_PATH}'.")

    # 2. Check Gemini Keys
    keys_count = len(settings.gemini_keys)
    if keys_count == 0:
        logger.warning(
            "WARNING: No Gemini API keys found in .env (GEMINI_API_KEY_1..4). "
            "Bot will run, but AI responses will fail until keys are added."
        )
    else:
        logger.info(f"Loaded {keys_count} Gemini API Key(s) for rotation.")

    # 3. Setup Bot & Dispatcher
    bot = Bot(
        token=settings.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=None)
    )
    dp = Dispatcher()

    # 4. Register Routers in proper order
    # (Specific routers first, general chat handler last)
    dp.include_router(start.router)
    dp.include_router(admin.router)
    dp.include_router(premium.router)
    dp.include_router(user_settings.router)
    dp.include_router(chat.router)

    # 5. Start Background Scheduler for Proactive Messages
    scheduler = setup_auto_message_scheduler(bot)
    scheduler.start()
    logger.info("Proactive message scheduler started.")

    # 6. Start Polling
    try:
        logger.info("Starting bot polling loop...")
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        scheduler.shutdown()
        await bot.session.close()
        logger.info("Bot stopped cleanly.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logging.info("Bot execution terminated by user.")
