"""
Admin Keyboards.
Provides administrative controls for statistics, key health, model switching,
and one-click premium request approval.
"""

from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


def get_admin_main_keyboard() -> InlineKeyboardMarkup:
    """Primary dashboard for administrators."""
    buttons = [
        [InlineKeyboardButton(text="📊 آمار و وضعیت مصرف", callback_data="admin_stats")],
        [InlineKeyboardButton(text="💎 درخواست‌های پریمیوم معلق", callback_data="admin_pending_requests")],
        [InlineKeyboardButton(text="🔄 وضعیت و سلامت ۴ کلید", callback_data="admin_keys_status")],
        [InlineKeyboardButton(text="🤖 تغییر مدل Gemini", callback_data="admin_change_model")],
        [InlineKeyboardButton(text="❌ بستن پنل", callback_data="close_admin")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_premium_decision_keyboard(request_id: int) -> InlineKeyboardMarkup:
    """Action buttons attached to each incoming premium notification."""
    buttons = [
        [
            InlineKeyboardButton(text="✅ تأیید (۳۰ روزه)", callback_data=f"adm_appr_{request_id}"),
            InlineKeyboardButton(text="❌ رد درخواست", callback_data=f"adm_rejc_{request_id}")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_model_selection_keyboard() -> InlineKeyboardMarkup:
    """Choose Gemini model dynamically."""
    buttons = [
        [InlineKeyboardButton(text="⚡ gemini-2.5-flash", callback_data="set_model_gemini-2.5-flash")],
        [InlineKeyboardButton(text="🚀 gemini-2.0-flash", callback_data="set_model_gemini-2.0-flash")],
        [InlineKeyboardButton(text="💡 gemini-1.5-flash", callback_data="set_model_gemini-1.5-flash")],
        [InlineKeyboardButton(text="🔙 بازگشت به پنل", callback_data="admin_main")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)
