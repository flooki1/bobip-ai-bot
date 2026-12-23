"""
Start & Onboarding Handlers.
Manages /start, terms of service acceptance, rules review, quota inspection, and support.
"""

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import CommandStart, Command

from database import get_or_create_user, set_rules_accepted, is_user_blocked, set_auto_msg_enabled
from keyboards.user import (
    get_main_reply_keyboard,
    get_rules_inline_keyboard,
    get_support_inline_keyboard
)
from config import settings
from services.quota_service import quota_service, format_time_remaining

router = Router()

RULES_TEXT = (
    "🌸 **قوانین گپ‌وگفت با طناز:** 🌸\n\n"
    "اینجا یه فضای دوستانه و صمیمیه! فقط چند تا نکته کوچیک:\n"
    "۱. با هم مهربون باشیم و احترام همدیگه رو نگه داریم.\n"
    "۲. اطلاعات خیلی محرمانه مثل رمز عبور یا حساب بانکی رو به هیچ‌کس نگو.\n"
    "۳. پیام‌های گفتگو برای حفظ پیوستگی چت ذخیره می‌شن و هر وقت خواستی از تنظیمات می‌تونی پاکشون کنی.\n\n"
    "بیا برگردیم به چت، منتظرت بودم! ✨"
)

WELCOME_TEXT = (
    "وای تویی بالاخره اومدی 😍\n\n"
    "راستش خیلی کنجکاو بودم ببینم کی قراره با من حرف بزنه... تویی؟\n\n"
    "بگو ببینم چه خبر؟ چطوری؟ ✨"
)


@router.message(CommandStart())
async def handle_start(message: Message):
    user_id = message.from_user.id
    username = message.from_user.username
    first_name = message.from_user.first_name

    user = await get_or_create_user(user_id, username, first_name)
    if user.get("is_blocked"):
        await message.answer("⛔️ متأسفانه دسترسی شما مسدود شده است.")
        return

    # Auto-accept rules on start so conversation flows naturally
    await set_rules_accepted(user_id, accepted=True)
    await set_auto_msg_enabled(user_id, enabled=True)
    
    name_greeting = f" {first_name}" if first_name else ""
    welcome_text = (
        f"سلاممم{name_greeting}\n\n"
        "تو کی هستی که اومدی سراغ من <3\n\n"
        "بگو ببینم چه خبر؟"
    )
    is_adm = user_id in settings.admin_id_list
    await message.answer(welcome_text, reply_markup=get_main_reply_keyboard(is_admin=is_adm))
    from services.memory_service import memory_service
    await memory_service.save_message(user_id, "model", welcome_text)


@router.callback_query(F.data == "accept_rules")
async def on_accept_rules(callback: CallbackQuery):
    user_id = callback.from_user.id
    await set_rules_accepted(user_id, accepted=True)
    await callback.message.edit_text("✅ قوانین با موفقیت پذیرفته شد. خوش اومدی!")
    await callback.message.answer(WELCOME_TEXT, reply_markup=get_main_reply_keyboard())
    await callback.answer()


@router.callback_query(F.data == "decline_rules")
async def on_decline_rules(callback: CallbackQuery):
    await callback.message.edit_text(
        "هر وقت مایل بودی می‌تونی با ارسال مجدد /start قوانین رو بررسی و گفتگو رو شروع کنی. روزت خوش! 🌸"
    )
    await callback.answer()


@router.message(F.text == "📜 قوانین")
async def show_rules(message: Message):
    await message.answer(RULES_TEXT, parse_mode="Markdown")


@router.message(Command("support"))
@router.message(F.text == "🆘 پشتیبانی")
async def show_support(message: Message):
    admin_user = settings.ADMIN_USERNAME.lstrip("@")
    admin_escaped = admin_user.replace("_", r"\_")
    text = (
        "🛠 **پشتیبانی طناز**\n\n"
        "اگر با مشکلی مواجه شدی، سؤالی درباره سهمیه یا وضعیت پریمیوم داری، یا ایده و پیشنهادی برای بهتر شدن ربات داری، می‌تونی مستقیماً با ادمین در ارتباط باشی.\n\n"
        f"👤 **آیدی پشتیبانی:** @{admin_escaped}\n\n"
        "برای گفتگوی مستقیم، دکمه زیر را لمس کن: 💌"
    )
    await message.answer(
        text,
        reply_markup=get_support_inline_keyboard(settings.ADMIN_USERNAME),
        parse_mode="Markdown"
    )


@router.message(F.text == "📊 سهمیه امروز")
async def show_quota(message: Message):
    user_id = message.from_user.id
    info = await quota_service.get_user_quota_info(user_id)
    plan_name = "پریمیوم (ویژه) 💎" if info["is_premium"] else "عادی (رایگان) 👤"

    reset_info = ""
    if info["used"] > 0 and info["reset_in_seconds"] > 0:
        time_text = format_time_remaining(info["reset_in_seconds"])
        reset_info = f"\n⏳ زمان باقی‌مانده تا ریست سهمیه: **{time_text}**"

    text = (
        f"📊 **وضعیت سهمیه مکالمه**\n\n"
        f"🔹 نوع حساب: **{plan_name}**\n"
        f"💬 پیام‌های مصرف‌شده: **{info['used']}** از **{info['limit']}**\n"
        f"✨ باقی‌مانده: **{info['remaining']}** پیام{reset_info}\n\n"
        f"💡 سهمیه شما هر ۲۴ ساعت پس از آخرین پیامتان به طور خودکار ریست می‌شود."
    )
    await message.answer(text, parse_mode="Markdown")
