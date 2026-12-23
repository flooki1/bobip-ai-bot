"""
Auto-Message Service (Proactive Check-ins).
Sends gentle, context-aware check-in messages only to opted-in users
without being spammy or intrusive.
"""

import logging
import random
from datetime import datetime
from aiogram import Bot
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from database import get_users_with_auto_msg, get_connection, get_user
from services.memory_service import memory_service
from services.gemini_service import gemini_service
from config import settings

logger = logging.getLogger(__name__)


import pytz


async def send_proactive_checkins(bot: Bot) -> None:
    """Send natural, friendly check-ins to users throughout the day."""
    user_ids = await get_users_with_auto_msg()
    if not user_ids:
        return

    tz = pytz.timezone(settings.TIMEZONE)
    current_hour = datetime.now(tz).hour
    # Only message between 10:00 AM and 01:00 AM Tehran time (don't disturb sleep)
    if 2 <= current_hour < 10:
        return

    logger.info(f"Checking proactive check-ins for {len(user_ids)} users.")

    for user_id in user_ids:
        try:
            # Check last message time and sender to prevent spamming
            async with get_connection() as db:
                cursor = await db.execute(
                    "SELECT role, created_at FROM messages WHERE user_id = ? ORDER BY id DESC LIMIT 1",
                    (user_id,)
                )
                last_msg = await cursor.fetchone()

            if last_msg:
                # If Tannaz already sent the last message, don't spam until user replies
                if last_msg["role"] == "model":
                    continue

                try:
                    last_dt = datetime.fromisoformat(last_msg["created_at"])
                    hours_diff = (datetime.utcnow() - last_dt).total_seconds() / 3600
                    # Wait between 1.5 to 12 hours of user silence before checking in
                    if hours_diff < 1.5 or hours_diff > 14:
                        continue
                except Exception:
                    pass

            history = await memory_service.get_recent_history(user_id, limit=4)
            memories = await memory_service.get_memories(user_id)
            user_info = await get_user(user_id)

            user_name = user_info.get("first_name", "") if user_info else ""
            if memories:
                for m in memories:
                    if m.get("key") in ("نام", "اسم", "اسم من"):
                        user_name = m.get("value", user_name)
                        break

            prompt = (
                "[پیام خودکار در طول روز: مدتی است کاربر پیامی نداده است. "
                "دقیقاً در نقش طناز نازنازی، لوس و بامزه، یک پیام فوق‌العاده کوتاه (حداکثر ۱ یا ۲ خط کوتاه) بفرست و پیگیرش شو یا ناز کن. "
                "مثلاً: «کجایی پس؟ رفتی بی خبر؟ <3»، «دلم تنگ شد کجایی تو اخه»، «هنوز داری فکر میکنی چی بگی یا واقعا رفتی؟»، «سلاممم... بیداری؟ <3». "
                "اصلاً پیام بلند ننویس!]"
            )

            msg_text = await gemini_service.generate_response(
                user_message=prompt,
                chat_history=history,
                memories=memories,
                user_name=user_name
            )

            if msg_text and "یه لحظه فکرم درگیر شد" not in msg_text:
                parts = [p.strip() for p in msg_text.split("[SPLIT]") if p.strip()]
                if not parts:
                    parts = [msg_text]
                for i, part in enumerate(parts):
                    await bot.send_message(chat_id=user_id, text=part)
                    if i < len(parts) - 1:
                        import asyncio
                        await asyncio.sleep(random.uniform(0.9, 1.8))
                await memory_service.save_message(user_id, "model", msg_text)
                logger.info(f"Proactive check-in sent to user {user_id}")

        except Exception as e:
            logger.warning(f"Failed proactive message to user {user_id}: {e}")


def setup_auto_message_scheduler(bot: Bot) -> AsyncIOScheduler:
    """Run proactive check-in job every 30 minutes."""
    scheduler = AsyncIOScheduler(timezone=settings.TIMEZONE)
    scheduler.add_job(
        send_proactive_checkins,
        trigger="interval",
        minutes=30,
        args=[bot],
        id="proactive_checkin_job",
        replace_existing=True
    )
    return scheduler
