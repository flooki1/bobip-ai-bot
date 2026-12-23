"""
Premium Handlers.
Manages subscription inquiries, user requests for premium upgrade,
payment information display (card number in monospace, price, cardholder),
receipt submissions, and admin dispatching.
"""

import logging
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from config import settings
from services.subscription_service import subscription_service
from keyboards.user import get_premium_inline_keyboard
from keyboards.admin import get_premium_decision_keyboard

logger = logging.getLogger(__name__)
router = Router()


@router.message(F.text == "💎 وضعیت پریمیوم")
async def show_premium_status(message: Message):
    user_id = message.from_user.id
    details = await subscription_service.get_subscription_details(user_id)

    if details["is_premium"]:
        text = (
            "💎 **حساب کاربری پریمیوم شما فعال است!**\n\n"
            f"🔹 سهمیه روزانه: **۱۰۰ پیام**\n"
            f"📅 تاریخ انقضا: `{details['end_date']}`\n"
            f"⏳ روزهای باقی‌مانده: **{details['days_left']} روز**\n\n"
            "از هم‌صحبتی باهات بی‌نهایت خوشحالم! ✨"
        )
        await message.answer(text, parse_mode="Markdown")
    else:
        admin_user = settings.ADMIN_USERNAME.lstrip("@")
        admin_escaped = admin_user.replace("_", r"\_")
        text = (
            "💎 **ارتقا به حساب کاربری پریمیوم طناز**\n\n"
            "با حساب پریمیوم می‌تونی:\n"
            "✅ روزانه تا **۱۰۰ پیام** گفتگو داشته باشی (به‌جای ۵ پیام)\n"
            "✅ سرعت پاسخگویی بالاتر و اولویت سرور دریافت کنی\n"
            "✅ حافظه بلندمدت هوشمندتر و پایدارتر داشته باشی\n\n"
            "💳 **اطلاعات واریز جهت فعال‌سازی:**\n"
            f"🔹 مبلغ: **{settings.PREMIUM_PRICE}** (اشتراک ۳۰ روزه)\n"
            f"🔹 به نام: **{settings.CARD_HOLDER}**\n"
            "🔹 شماره کارت (برای کپی لمس کنید):\n"
            f"`{settings.CARD_NUMBER}`\n\n"
            "📌 **مراحل فعال‌سازی:**\n"
            "۱. مبلغ فوق را به شماره کارت بالا واریز کنید.\n"
            "۲. دکمه **«ثبت درخواست فعال‌سازی پریمیوم»** را در زیر لمس کنید.\n"
            f"۳. تصویر فیش واریزی را برای آیدی @{admin_escaped} (یا همینجا داخل ربات) بفرستید تا حسابتان تأیید و فوراً فعال شود."
        )
        await message.answer(
            text,
            reply_markup=get_premium_inline_keyboard(has_pending=False, admin_username=settings.ADMIN_USERNAME),
            parse_mode="Markdown"
        )


@router.callback_query(F.data == "request_premium")
async def handle_request_premium(callback: CallbackQuery):
    user_id = callback.from_user.id
    req_id = await subscription_service.create_request(user_id)

    if not req_id:
        await callback.answer("شما در حال حاضر یک درخواست در صف بررسی دارید.", show_alert=True)
        return

    admin_username = settings.ADMIN_USERNAME.lstrip("@")
    admin_escaped = admin_username.replace("_", r"\_")
    text = (
        "✨ **درخواست شما با موفقیت ثبت شد!**\n\n"
        f"🆔 شناسه درخواست شما: `#{req_id}`\n\n"
        "💳 **اطلاعات کارت جهت واریز:**\n"
        f"🔹 مبلغ: **{settings.PREMIUM_PRICE}**\n"
        f"🔹 به نام: **{settings.CARD_HOLDER}**\n"
        "🔹 شماره کارت (جهت کپی لمس کنید):\n"
        f"`{settings.CARD_NUMBER}`\n\n"
        f"📤 لطفاً تصویر فیش واریزی را همراه با شناسه کاربری (`{user_id}`) به آیدی زیر ارسال کنید:\n"
        f"👉 @{admin_escaped}\n\n"
        "(همچنین می‌توانید عکس فیش را همینجا در چت ربات ارسال نمایید)\n\n"
        "پس از بررسی فیش توسط ادمین، اشتراک پریمیوم شما بلافاصله فعال خواهد شد. 🌸"
    )

    await callback.message.edit_text(
        text,
        reply_markup=get_premium_inline_keyboard(has_pending=True, admin_username=settings.ADMIN_USERNAME),
        parse_mode="Markdown"
    )
    await callback.answer("درخواست شما ثبت شد!")

    # Forward notification to all configured admins
    admin_text = (
        "🔔 **درخواست جدید ارتقا به پریمیوم**\n\n"
        f"👤 کاربر: `{user_id}`\n"
        f"🏷 نام: {callback.from_user.full_name}\n"
        f"🔗 یوزرنیم: @{callback.from_user.username or 'ندارد'}\n"
        f"🆔 شناسه درخواست: `#{req_id}`\n"
        f"💰 مبلغ: **{settings.PREMIUM_PRICE}**\n\n"
        f"📩 کاربر به ارسال فیش برای @{admin_escaped} هدایت شد.\n"
        "پس از بررسی فیش، با زدن دکمه زیر اکانت کاربر را تأیید کنید:"
    )
    for admin_id in settings.admin_id_list:
        try:
            await callback.bot.send_message(
                chat_id=admin_id,
                text=admin_text,
                reply_markup=get_premium_decision_keyboard(req_id),
                parse_mode="Markdown"
            )
        except Exception as e:
            logger.error(f"Failed to notify admin {admin_id}: {e}")


@router.callback_query(F.data == "noop")
async def handle_noop(callback: CallbackQuery):
    await callback.answer("درخواست شما در صف بررسی ادمین قرار دارد.", show_alert=False)


@router.message(F.photo)
async def handle_receipt_photo(message: Message):
    """
    Handle receipt photo uploaded directly into the bot chat.
    Forwards the photo directly to admins with approval keyboard.
    """
    user_id = message.from_user.id
    admin_username = settings.ADMIN_USERNAME.lstrip("@")

    # Check if user has a pending request
    from database import get_connection
    async with get_connection() as db:
        cursor = await db.execute(
            "SELECT id FROM premium_requests WHERE user_id = ? AND status = 'pending' ORDER BY id DESC LIMIT 1",
            (user_id,)
        )
        row = await cursor.fetchone()
        req_id = row["id"] if row else None

    # Forward photo to configured admins
    photo = message.photo[-1]  # Highest resolution photo
    caption = (
        "🧾 **فیش واریزی ارسالی از کاربر**\n\n"
        f"👤 شناسه کاربر: `{user_id}`\n"
        f"🏷 نام: {message.from_user.full_name}\n"
        f"🔗 یوزرنیم: @{message.from_user.username or 'ندارد'}\n"
    )
    if req_id:
        caption += f"🆔 شناسه درخواست: `#{req_id}`\n\n"
        caption += "برای فعال‌سازی یا رد، روی دکمه‌های زیر بزنید:"
    else:
        caption += "\n⚠️ این کاربر هنوز درخواست پریمیوم ثبت نکرده ولی فیش فرستاده است."

    reply_markup = get_premium_decision_keyboard(req_id) if req_id else None

    forwarded = False
    for admin_id in settings.admin_id_list:
        try:
            await message.bot.send_photo(
                chat_id=admin_id,
                photo=photo.file_id,
                caption=caption,
                reply_markup=reply_markup,
                parse_mode="Markdown"
            )
            forwarded = True
        except Exception as e:
            logger.error(f"Failed to forward receipt photo to admin {admin_id}: {e}")

    if forwarded:
        await message.reply(
            "🧾 **فیش واریزی شما با موفقیت برای ادمین ارسال شد!**\n\n"
            "پس از بررسی، اشتراک پریمیوم شما فعال خواهد شد.\n"
            f"همچنین در صورت نیاز می‌توانید به آیدی @{admin_username} پیام دهید.",
            parse_mode="Markdown"
        )
    else:
        await message.reply(
            f"لطفاً تصویر فیش واریزی را مستقیماً برای ادمین ارسال فرمایید:\n👉 @{admin_username}"
        )
