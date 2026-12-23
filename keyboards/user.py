"""
User Keyboards (Reply and Inline Keyboards).
Provides clean, friendly Persian navigation for all user features.
"""

from aiogram.types import (
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton
)
from typing import List, Dict, Any


def get_main_reply_keyboard(is_admin: bool = False) -> ReplyKeyboardMarkup:
    """Standard bottom reply keyboard."""
    keyboard = [
        [KeyboardButton(text="💬 شروع گفتگو")],
        [KeyboardButton(text="💎 وضعیت پریمیوم"), KeyboardButton(text="📊 سهمیه امروز")],
        [KeyboardButton(text="🧠 حافظه من"), KeyboardButton(text="⚙️ تنظیمات")],
        [KeyboardButton(text="📜 قوانین"), KeyboardButton(text="🆘 پشتیبانی")]
    ]
    if is_admin:
        keyboard.append([KeyboardButton(text="🛡 پنل مدیریت")])

    return ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True,
        persistent=True
    )


def get_rules_inline_keyboard() -> InlineKeyboardMarkup:
    """Inline keyboard for accepting bot terms and privacy policy."""
    buttons = [
        [
            InlineKeyboardButton(text="✅ قوانین را می‌پذیرم", callback_data="accept_rules"),
            InlineKeyboardButton(text="❌ رد کردن", callback_data="decline_rules")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_settings_inline_keyboard(auto_msg_enabled: bool) -> InlineKeyboardMarkup:
    """Settings menu inline buttons."""
    auto_text = "🔔 پیام خودکار: فعال ✅" if auto_msg_enabled else "🔕 پیام خودکار: غیرفعال ❌"
    buttons = [
        [InlineKeyboardButton(text=auto_text, callback_data="toggle_auto_msg")],
        [InlineKeyboardButton(text="🗑 پاک‌سازی تاریخچه گفتگو", callback_data="confirm_clear_history")],
        [InlineKeyboardButton(text="🧠 مشاهده و مدیریت حافظه", callback_data="view_memories")],
        [InlineKeyboardButton(text="🔙 بازگشت به منو", callback_data="close_menu")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_confirm_clear_history_keyboard() -> InlineKeyboardMarkup:
    """Confirmation before purging short-term conversation context."""
    buttons = [
        [
            InlineKeyboardButton(text="⚠️ بله، تاریخچه پاک شود", callback_data="do_clear_history"),
            InlineKeyboardButton(text="انصراف", callback_data="cancel_clear_history")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_premium_inline_keyboard(has_pending: bool = False, admin_username: str = "your_admin_username") -> InlineKeyboardMarkup:
    """Premium menu options."""
    clean_admin = admin_username.lstrip("@")
    if has_pending:
        buttons = [
            [InlineKeyboardButton(text="📤 ارسال فیش واریزی به ادمین", url=f"https://t.me/{clean_admin}")],
            [InlineKeyboardButton(text="⏳ درخواست در انتظار بررسی ادمین است", callback_data="noop")],
            [InlineKeyboardButton(text="🔙 بازگشت به منو", callback_data="close_menu")]
        ]
    else:
        buttons = [
            [InlineKeyboardButton(text="💎 ثبت درخواست فعال‌سازی پریمیوم", callback_data="request_premium")],
            [InlineKeyboardButton(text="📤 ارسال فیش واریزی به ادمین", url=f"https://t.me/{clean_admin}")],
            [InlineKeyboardButton(text="🔙 بازگشت به منو", callback_data="close_menu")]
        ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_memories_keyboard(memories: List[Dict[str, Any]]) -> InlineKeyboardMarkup:
    """Interactive list of long-term memories with delete buttons."""
    buttons = []
    for m in memories:
        btn_text = f"❌ حذف: {m['key']} ({m['value'][:15]}...)"
        buttons.append([InlineKeyboardButton(text=btn_text, callback_data=f"del_mem_{m['id']}")])

    if memories:
        buttons.append([InlineKeyboardButton(text="🧨 پاک‌سازی کامل همه حافظه‌ها", callback_data="clear_all_memories")])

    buttons.append([InlineKeyboardButton(text="🔙 بازگشت به تنظیمات", callback_data="open_settings")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_support_inline_keyboard(admin_username: str = "your_admin_username") -> InlineKeyboardMarkup:
    """Inline keyboard for support contact with direct chat link."""
    clean_admin = admin_username.lstrip("@")
    buttons = [
        [InlineKeyboardButton(text="📩 ارسال پیام به پشتیبانی (@" + clean_admin + ")", url=f"https://t.me/{clean_admin}")],
        [InlineKeyboardButton(text="🔙 بستن", callback_data="close_menu")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=buttons)

