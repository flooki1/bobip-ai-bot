"""
Admin Panel Handler.
Enforces strict server-side authorization check against ADMIN_IDS.
Provides real-time statistics, key diagnostics, model hot-switching,
user blocking/unblocking, and atomic premium approvals.
"""

import logging
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command

from config import settings
from database import (
    get_admin_stats,
    set_user_blocked,
    get_user,
    set_bot_setting,
    get_connection
)
from services.key_manager import key_manager
from services.subscription_service import subscription_service
from keyboards.admin import (
    get_admin_main_keyboard,
    get_premium_decision_keyboard,
    get_model_selection_keyboard
)

logger = logging.getLogger(__name__)
router = Router()


def is_admin(user_id: int) -> bool:
    """Strict authorization check."""
    return user_id in settings.admin_id_list


@router.message(Command("admin"))
@router.message(F.text == "🛡 پنل مدیریت")
async def handle_admin_command(message: Message):
    if not is_admin(message.from_user.id):
        return  # Silently ignore unauthorized users

    text = "🛡 **پنل مدیریت ربات طناز**\n\nبرای مشاهده گزارش‌ها و مدیریت، یک گزینه را انتخاب کنید:"
    await message.answer(text, reply_markup=get_admin_main_keyboard(), parse_mode="Markdown")


@router.callback_query(F.data == "admin_main")
async def on_back_to_admin(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("دسترسی غیرمجاز.", show_alert=True)
        return

    text = "🛡 **پنل مدیریت ربات طناز**\n\nیک گزینه را انتخاب کنید:"
    await callback.message.edit_text(text, reply_markup=get_admin_main_keyboard(), parse_mode="Markdown")
    await callback.answer()


@router.callback_query(F.data == "admin_stats")
async def show_stats(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return

    stats = await get_admin_stats()
    text = (
        "📊 **گزارش آماری و عملکرد ربات**\n\n"
        f"👥 کل کاربران ثبت‌شده: **{stats['total_users']}**\n"
        f"⚡️ کاربران فعال امروز: **{stats['active_users']}**\n"
        f"💎 کاربران با اشتراک پریمیوم: **{stats['premium_users']}**\n"
        f"⏳ درخواست‌های پریمیوم معلق: **{stats['pending_requests']}**\n"
        f"🚫 کاربران مسدودشده: **{stats['blocked_users']}**\n"
        f"💬 کل پیام‌های موفق ثبت‌شده: **{stats['total_messages']}**\n\n"
        f"🤖 مدل فعال فعلی: `{stats['active_model']}`"
    )
    await callback.message.edit_text(
        text,
        reply_markup=get_admin_main_keyboard(),
        parse_mode="Markdown"
    )
    await callback.answer()


@router.callback_query(F.data == "admin_keys_status")
async def show_keys_status(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return

    keys_info = await key_manager.get_stats()
    text = "🔄 **وضعیت و سلامت ۴ کلید Gemini API:**\n\n"
    if not keys_info:
        text += "⚠️ هیچ کلیدی در فایل تنظیمات پیکربندی نشده است!"
    else:
        for k in keys_info:
            status = "🔴 غیرمعتبر (Dead)" if k["is_dead"] else ("🟡 در حال خنک‌شدن" if not k["is_available"] else "🟢 آماده (Active)")
            text += (
                f"🔑 **کلید #{k['index']}** (`{k['masked']}`):\n"
                f"  وضعیت: {status}\n"
                f"  موفق: {k['success_count']} | خطا: {k['failure_count']}\n"
            )
            if k["cooldown_remaining"] > 0:
                text += f"  تایم‌اوت باقی‌مانده: {k['cooldown_remaining']} ثانیه\n"
            text += "\n"

    try:
        await callback.message.edit_text(text, reply_markup=get_admin_main_keyboard(), parse_mode=None)
    except Exception:
        pass
    await callback.answer()


@router.callback_query(F.data == "admin_change_model")
async def show_model_switcher(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return

    text = "🤖 انتخاب مدل Gemini:\nمدل مورد نظر برای پردازش پیام‌های کاربران را انتخاب کنید:"
    try:
        await callback.message.edit_text(text, reply_markup=get_model_selection_keyboard())
    except Exception:
        pass
    await callback.answer()


@router.callback_query(F.data.startswith("set_model_"))
async def on_set_model(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return

    new_model = callback.data.replace("set_model_", "")
    await set_bot_setting("gemini_model", new_model)
    await callback.answer(f"مدل به {new_model} تغییر یافت! ✅", show_alert=True)
    await on_back_to_admin(callback)


@router.callback_query(F.data == "admin_pending_requests")
async def list_pending_requests(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return

    async with get_connection() as db:
        cursor = await db.execute(
            """
            SELECT pr.id, pr.user_id, pr.created_at, u.username, u.first_name
            FROM premium_requests pr
            LEFT JOIN users u ON pr.user_id = u.user_id
            WHERE pr.status = 'pending'
            ORDER BY pr.id ASC
            LIMIT 5
            """
        )
        requests = await cursor.fetchall()

    if not requests:
        await callback.answer("هیچ درخواست معلقی وجود ندارد.", show_alert=True)
        return

    await callback.message.answer(f"📋 تعداد {len(requests)} درخواست معلق یافت شد:")
    for r in requests:
        card = (
            f"🆔 شناسه درخواست: #{r['id']}\n"
            f"👤 کاربر: {r['user_id']}\n"
            f"🏷 نام: {r['first_name'] or 'نامشخص'}\n"
            f"🔗 یوزرنیم: @{r['username'] or 'ندارد'}\n"
            f"📅 تاریخ: {r['created_at']}"
        )
        await callback.message.answer(card, reply_markup=get_premium_decision_keyboard(r["id"]))
    await callback.answer()


@router.callback_query(F.data.startswith("adm_appr_"))
async def on_approve_premium(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return

    req_id = int(callback.data.replace("adm_appr_", ""))
    admin_id = callback.from_user.id
    target_user_id = await subscription_service.approve_request(req_id, admin_id, duration_days=30)

    if not target_user_id:
        await callback.answer("این درخواست قبلاً تعیین تکلیف شده است.", show_alert=True)
        return

    await callback.message.edit_text(
        f"✅ درخواست `#{req_id}` برای کاربر `{target_user_id}` با موفقیت **تأیید شد** (اشتراک ۳۰ روزه فعال گردید).",
        parse_mode="Markdown"
    )
    await callback.answer("تأیید شد! ✨")

    # Notify the user
    try:
        user_msg = (
            "🎉 **تبریک! درخواست ارتقای اکانت شما تأیید شد.**\n\n"
            "💎 اشتراک ۳۰ روزه پریمیوم طناز برای شما فعال گردید.\n"
            "سهمیه روزانه شما به **۱۰۰ پیام** افزایش یافت. از هم‌صحبتی با شما خوشحالیم! ✨"
        )
        await callback.bot.send_message(chat_id=target_user_id, text=user_msg, parse_mode="Markdown")
    except Exception as e:
        logger.error(f"Failed to notify user {target_user_id} of premium approval: {e}")


@router.callback_query(F.data.startswith("adm_rejc_"))
async def on_reject_premium(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return

    req_id = int(callback.data.replace("adm_rejc_", ""))
    admin_id = callback.from_user.id
    target_user_id = await subscription_service.reject_request(req_id, admin_id)

    if not target_user_id:
        await callback.answer("این درخواست قبلاً تعیین تکلیف شده است.", show_alert=True)
        return

    await callback.message.edit_text(
        f"❌ درخواست `#{req_id}` برای کاربر `{target_user_id}` **رد شد**.",
        parse_mode="Markdown"
    )
    await callback.answer("درخواست رد شد.")

    try:
        user_msg = (
            "سلام! درخواست ارتقا به پریمیوم شما در حال حاضر تأیید نشد.\n"
            "می‌توانید همچنان از سهمیه ۵ پیام رایگان استفاده کنید. 🌸"
        )
        await callback.bot.send_message(chat_id=target_user_id, text=user_msg)
    except Exception as e:
        logger.error(f"Failed to notify user {target_user_id} of premium rejection: {e}")


@router.message(Command("block"))
async def handle_block_user(message: Message):
    if not is_admin(message.from_user.id):
        return

    parts = message.text.split()
    if len(parts) < 2 or not parts[1].isdigit():
        await message.answer("فرمت صحیح: `/block <user_id>`", parse_mode="Markdown")
        return

    target_id = int(parts[1])
    await set_user_blocked(target_id, blocked=True)
    await message.answer(f"🚫 کاربر `{target_id}` با موفقیت مسدود شد.", parse_mode="Markdown")


@router.message(Command("unblock"))
async def handle_unblock_user(message: Message):
    if not is_admin(message.from_user.id):
        return

    parts = message.text.split()
    if len(parts) < 2 or not parts[1].isdigit():
        await message.answer("فرمت صحیح: `/unblock <user_id>`", parse_mode="Markdown")
        return

    target_id = int(parts[1])
    await set_user_blocked(target_id, blocked=False)
    await message.answer(f"✅ مسدودی کاربر `{target_id}` رفع گردید.", parse_mode="Markdown")


@router.callback_query(F.data == "close_admin")
async def on_close_admin(callback: CallbackQuery):
    await callback.message.delete()
    await callback.answer()
