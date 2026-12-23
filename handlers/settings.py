"""
Settings & Memory Management Handlers.
Enables users to manage proactive messages, view stored memories,
delete individual facts, and clear conversation history.
"""

from aiogram import Router, F
from aiogram.types import Message, CallbackQuery

from database import get_user, set_auto_msg_enabled
from services.memory_service import memory_service
from keyboards.user import (
    get_settings_inline_keyboard,
    get_confirm_clear_history_keyboard,
    get_memories_keyboard
)

router = Router()


@router.message(F.text == "⚙️ تنظیمات")
async def show_settings_menu(message: Message):
    user_id = message.from_user.id
    user = await get_user(user_id)
    auto_enabled = bool(user and user.get("auto_msg_enabled", 0))

    text = (
        "⚙️ **تنظیمات حساب کاربری و حریم خصوصی**\n\n"
        "در این بخش می‌توانید پیام‌های خودکار را مدیریت کنید، "
        "حافظه بلندمدت ثبت‌شده را مشاهده و ویرایش نمایید یا تاریخچه چت را پاک کنید."
    )
    await message.answer(text, reply_markup=get_settings_inline_keyboard(auto_enabled), parse_mode="Markdown")


@router.callback_query(F.data == "open_settings")
async def on_reopen_settings(callback: CallbackQuery):
    user_id = callback.from_user.id
    user = await get_user(user_id)
    auto_enabled = bool(user and user.get("auto_msg_enabled", 0))

    await callback.message.edit_text(
        "⚙️ **تنظیمات حساب کاربری و حریم خصوصی**",
        reply_markup=get_settings_inline_keyboard(auto_enabled),
        parse_mode="Markdown"
    )
    await callback.answer()


@router.callback_query(F.data == "toggle_auto_msg")
async def toggle_auto_message(callback: CallbackQuery):
    user_id = callback.from_user.id
    user = await get_user(user_id)
    current = bool(user and user.get("auto_msg_enabled", 0))
    new_state = not current
    await set_auto_msg_enabled(user_id, new_state)

    status_str = "فعال شد ✅" if new_state else "غیرفعال شد ❌"
    await callback.answer(f"پیام خودکار {status_str}", show_alert=True)
    await callback.message.edit_reply_markup(reply_markup=get_settings_inline_keyboard(new_state))


@router.callback_query(F.data == "confirm_clear_history")
async def prompt_clear_history(callback: CallbackQuery):
    await callback.message.edit_text(
        "⚠️ **آیا مطمئن هستید؟**\n\n"
        "با پاک کردن تاریخچه، طناز مکالمات اخیر را فراموش خواهد کرد (اما فکت‌های ذخیره‌شده در حافظه باقی می‌مانند).",
        reply_markup=get_confirm_clear_history_keyboard(),
        parse_mode="Markdown"
    )
    await callback.answer()


@router.callback_query(F.data == "do_clear_history")
async def execute_clear_history(callback: CallbackQuery):
    user_id = callback.from_user.id
    deleted_count = await memory_service.clear_history(user_id)
    await callback.message.edit_text(
        f"✅ تاریخچه گفتگو با موفقیت پاک شد ({deleted_count} پیام حذف شد).\n"
        "می‌تونی مکالمه جدید رو شروع کنی! ✨"
    )
    await callback.answer()


@router.callback_query(F.data == "cancel_clear_history")
async def cancel_clear_history(callback: CallbackQuery):
    await on_reopen_settings(callback)


# ==================== Long-Term Memory Controls ====================

@router.message(F.text == "🧠 حافظه من")
async def show_memories_message(message: Message):
    user_id = message.from_user.id
    memories = await memory_service.get_memories(user_id)
    if not memories:
        await message.answer(
            "🧠 **حافظه بلندمدت شما خالی است.**\n\n"
            "هنوز اطلاعات یا علایق خاصی ذخیره نشده است. به مرور زمان با گفتگو، طناز علایق و نکات شما را به خاطر می‌سپارد."
        )
        return

    text = "🧠 **اطلاعات ذخیره‌شده در حافظه من از شما:**\n\n"
    for idx, m in enumerate(memories, 1):
        text += f"{idx}. **{m['key']}**: {m['value']}\n"
    text += "\nبرای حذف هر مورد، روی دکمه مربوط به آن کلیک کنید:"

    await message.answer(text, reply_markup=get_memories_keyboard(memories), parse_mode="Markdown")


@router.callback_query(F.data == "view_memories")
async def on_view_memories(callback: CallbackQuery):
    user_id = callback.from_user.id
    memories = await memory_service.get_memories(user_id)
    if not memories:
        await callback.message.edit_text(
            "🧠 **حافظه بلندمدت شما خالی است.**",
            reply_markup=get_memories_keyboard([])
        )
        await callback.answer()
        return

    text = "🧠 **اطلاعات ذخیره‌شده در حافظه طناز:**\n\n"
    for idx, m in enumerate(memories, 1):
        text += f"{idx}. **{m['key']}**: {m['value']}\n"
    text += "\nبرای حذف هر مورد، از دکمه‌های زیر استفاده کنید:"

    await callback.message.edit_text(text, reply_markup=get_memories_keyboard(memories), parse_mode="Markdown")
    await callback.answer()


@router.callback_query(F.data.startswith("del_mem_"))
async def on_delete_single_memory(callback: CallbackQuery):
    user_id = callback.from_user.id
    mem_id = int(callback.data.replace("del_mem_", ""))
    success = await memory_service.delete_memory_by_id(user_id, mem_id)
    if success:
        await callback.answer("مورد با موفقیت از حافظه حذف شد.", show_alert=True)
    else:
        await callback.answer("مورد یافت نشد.", show_alert=True)

    await on_view_memories(callback)


@router.callback_query(F.data == "clear_all_memories")
async def on_clear_all_memories(callback: CallbackQuery):
    user_id = callback.from_user.id
    await memory_service.clear_all_memories(user_id)
    await callback.answer("تمامی اطلاعات حافظه بلندمدت پاک شدند.", show_alert=True)
    await on_reopen_settings(callback)


@router.callback_query(F.data == "close_menu")
async def on_close_menu(callback: CallbackQuery):
    await callback.message.delete()
    await callback.answer()
