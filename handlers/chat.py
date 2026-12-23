"""
Chat Handler.
Core conversational engine. Manages quota verification, typing indicator,
short-term & long-term memory retrieval, Gemini call, and atomic usage accounting.
"""

import asyncio
import random
import logging
from aiogram import Router, F
from aiogram.types import Message
from aiogram.enums import ChatAction

from database import get_user
from services.quota_service import quota_service, format_time_remaining
from services.memory_service import memory_service
from services.gemini_service import gemini_service
from keyboards.user import get_rules_inline_keyboard

logger = logging.getLogger(__name__)
router = Router()


def get_quota_exceeded_message(is_premium: bool, reset_in_seconds: int) -> str:
    time_text = format_time_remaining(reset_in_seconds)
    if is_premium:
        return (
            "سهمیه ۱۰۰ پیام اکانت پریمیومت تموم شده! 🙈\n"
            f"تا {time_text} دیگه (۲۴ ساعت پس از آخرین پیامت) سهمیه‌ت دوباره شارژ می‌شه. مراقب خودت باش! 🌸"
        )
    return (
        "عزیزم سهمیه ۵ پیام رایگانت تموم شده! 🥺✨\n"
        f"سهمیه شما ۲۴ ساعت پس از آخرین پیامت (حدود {time_text} دیگر) دوباره شارژ می‌شه.\n\n"
        "اگه دوست داری بدون محدودیت با هم حرف بزنیم، می‌تونی از بخش «💎 وضعیت پریمیوم» درخواست اکانت ویژه بدی تا روزی ۱۰۰ تا پیام داشته باشی! 🌸"
    )


@router.message(F.text == "💬 شروع گفتگو")
async def on_start_chat_button(message: Message):
    await message.answer("من سرتاپا گوشم! چی شده؟ تعریف کن برام... ✨")


@router.message(F.text & ~F.text.startswith("/"))
async def handle_user_chat(message: Message):
    user_id = message.from_user.id
    user_text = message.text.strip()

    # 1. Check user state
    user = await get_user(user_id)
    if not user:
        await message.answer("لطفاً ابتدا دستور /start را ارسال کنید.")
        return

    if user.get("is_blocked"):
        return

    if not user.get("accepted_rules"):
        await message.answer(
            "لطفاً ابتدا قوانین استفاده از ربات را تأیید کنید:",
            reply_markup=get_rules_inline_keyboard()
        )
        return

    # 2. Check Quota
    quota_info = await quota_service.get_user_quota_info(user_id)
    if not quota_info["has_quota"]:
        msg = get_quota_exceeded_message(quota_info["is_premium"], quota_info["reset_in_seconds"])
        await message.answer(msg)
        return

    # 3. Visual feedback: Show typing action
    await message.bot.send_chat_action(chat_id=message.chat.id, action=ChatAction.TYPING)

    # 4. Fetch context
    chat_history = await memory_service.get_recent_history(user_id)
    memories = await memory_service.get_memories(user_id)
    
    # Determine user's name: preferred custom name from memories > telegram profile first_name
    profile_first_name = (message.from_user.first_name or "").strip()
    user_name = profile_first_name
    if memories:
        for m in memories:
            if m.get("key") in ("نام", "اسم", "اسم من"):
                user_name = m.get("value", profile_first_name)
                break

    # 5. Call Gemini
    response_text = await gemini_service.generate_response(
        user_message=user_text,
        chat_history=chat_history,
        memories=memories,
        user_name=user_name
    )

    if not response_text:
        response_text = "یه لحظه متوجه نشدم، می‌شه دوباره بگی؟"

    # 6. Atomic Quota Consumption (Only on success)
    await quota_service.increment_usage(user_id)

    # 7. Persist to short-term memory
    await memory_service.save_message(user_id, "user", user_text)
    await memory_service.save_message(user_id, "model", response_text)

    # 8. Send message(s) to user — support multi-part messages via [SPLIT]
    parts = [p.strip() for p in response_text.split("[SPLIT]") if p.strip()]
    if not parts:
        parts = [response_text]

    for i, part in enumerate(parts):
        await message.answer(part)
        # Between parts: brief typing pause to feel natural (not after last part)
        if i < len(parts) - 1:
            await message.bot.send_chat_action(chat_id=message.chat.id, action=ChatAction.TYPING)
            await asyncio.sleep(random.uniform(0.8, 1.6))

    # 9. Asynchronously extract persistent facts in background
    asyncio.create_task(background_memory_extraction(user_id, user_text, response_text))


async def background_memory_extraction(user_id: int, user_text: str, model_reply: str):
    """Inspect user message in background for memorable facts without blocking user chat."""
    try:
        facts = await gemini_service.extract_memory_facts(user_text, model_reply)
        if facts:
            for f in facts:
                await memory_service.set_memory(user_id, f["key"], f["value"])
                logger.info(f"Learned memory for user {user_id}: {f['key']} -> {f['value']}")
    except Exception as e:
        logger.debug(f"Background memory extraction note: {e}")
