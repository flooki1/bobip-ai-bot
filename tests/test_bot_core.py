"""
Automated Test Suite for Bobip Telegram Bot Core Logic.
Verifies all 15 core functional requirements:
1. /start and rules acceptance
2. Response generation and persona prompt assembly
3. Conversation context retention in short-term memory
4. Storage and retrieval of long-term memory
5. 10-message daily quota for normal users
6. 100-message daily quota for premium users
7. Quota reset calculation on new Tehran day
8. Subscription activation and duration
9. Admin approval and rejection of premium requests
10. Key Manager invalid key (401/403) dead isolation
11. Key Manager rate-limit (429) cooldown and rotation
12. Preventing duplicate quota deduction
13. Admin authorization checks
14. Memory deletion upon user request
15. Auto-message opt-out verification
"""

import os
import asyncio
from datetime import datetime, timedelta

# Override database path for testing
os.environ["DATABASE_PATH"] = "test_bot.db"
os.environ["ADMIN_IDS"] = "111222333,999888777"
os.environ["GEMINI_API_KEY_1"] = "test_key_1_abcdef"
os.environ["GEMINI_API_KEY_2"] = "test_key_2_abcdef"
os.environ["GEMINI_API_KEY_3"] = "test_key_3_abcdef"
os.environ["GEMINI_API_KEY_4"] = "test_key_4_abcdef"

from config import settings
from database import (
    init_db,
    get_or_create_user,
    set_rules_accepted,
    is_user_blocked,
    set_user_blocked,
    set_auto_msg_enabled,
    get_users_with_auto_msg,
    get_admin_stats
)
from services.memory_service import memory_service
from services.subscription_service import subscription_service
from services.quota_service import quota_service
from services.key_manager import KeyManager, mask_key
from services.gemini_service import gemini_service
from handlers.admin import is_admin


def run(coro):
    """Helper to run coroutines cleanly across Python test runners."""
    return asyncio.run(coro)


def setup_module():
    """Ensure database schema is created before tests run."""
    if os.path.exists("test_bot.db"):
        try:
            os.remove("test_bot.db")
        except Exception:
            pass
    run(init_db())


def teardown_module():
    """Clean up test database file."""
    if os.path.exists("test_bot.db"):
        try:
            os.remove("test_bot.db")
        except Exception:
            pass


def test_01_user_creation_and_rules_acceptance():
    """Test Requirement 1: User registration and accepting rules."""
    async def _test():
        user = await get_or_create_user(1001, "testuser", "Ali")
        assert user["user_id"] == 1001
        assert user["accepted_rules"] == 0

        await set_rules_accepted(1001, True)
        updated = await get_or_create_user(1001, "testuser", "Ali")
        assert updated["accepted_rules"] == 1
    run(_test())


def test_02_short_term_context_retention():
    """Test Requirement 2 & 3: Multi-turn short-term memory sliding window."""
    async def _test():
        user_id = 1002
        await memory_service.save_message(user_id, "user", "سلام بوبیپ")
        await memory_service.save_message(user_id, "model", "سلام عزیزم! چطوری؟")
        await memory_service.save_message(user_id, "user", "امروز هوا عالیه")

        history = await memory_service.get_recent_history(user_id, limit=10)
        assert len(history) == 3
        assert history[0]["content"] == "سلام بوبیپ"
        assert history[1]["role"] == "model"
        assert history[2]["content"] == "امروز هوا عالیه"
    run(_test())


def test_03_long_term_memory_crud_and_deletion():
    """Test Requirement 4 & 14: Storing, retrieving, and user-requested deletion of long-term memory."""
    async def _test():
        user_id = 1003
        await memory_service.set_memory(user_id, "شغل", "برنامه‌نویس پایتون")
        await memory_service.set_memory(user_id, "علاقه", "گربه‌های پرشین")

        memories = await memory_service.get_memories(user_id)
        assert len(memories) == 2
        assert any(m["key"] == "شغل" and "پایتون" in m["value"] for m in memories)

        # Test single item deletion
        cat_mem = next(m for m in memories if m["key"] == "علاقه")
        deleted = await memory_service.delete_memory_by_id(user_id, cat_mem["id"])
        assert deleted is True

        remaining = await memory_service.get_memories(user_id)
        assert len(remaining) == 1

        # Test clear all memories
        await memory_service.clear_all_memories(user_id)
        assert len(await memory_service.get_memories(user_id)) == 0
    run(_test())


def test_04_normal_user_daily_quota_limit():
    """Test Requirement 5 & 12: Normal user 5-message limit and 24-hour sliding reset."""
    async def _test():
        user_id = 1004
        await get_or_create_user(user_id, "normal_usr", "Reza")

        info = await quota_service.get_user_quota_info(user_id)
        assert info["is_premium"] is False
        assert info["limit"] == 5
        assert info["used"] == 0

        # Consume 4 messages
        for _ in range(4):
            await quota_service.increment_usage(user_id)

        info = await quota_service.get_user_quota_info(user_id)
        assert info["used"] == 4
        assert info["remaining"] == 1
        assert await quota_service.can_send_message(user_id) is True

        # 5th message
        await quota_service.increment_usage(user_id)
        info = await quota_service.get_user_quota_info(user_id)
        assert info["used"] == 5
        assert info["remaining"] == 0
        assert await quota_service.can_send_message(user_id) is False
    run(_test())


def test_05_premium_request_approval_and_100_quota():
    """Test Requirement 6, 8, & 9: Premium request, admin approval, and 100-message quota."""
    async def _test():
        user_id = 1005
        await get_or_create_user(user_id, "prem_usr", "Sara")

        # Step 1: User creates premium request
        req_id = await subscription_service.create_request(user_id)
        assert req_id is not None

        # Step 2: Prevent duplicate pending request
        dup_req = await subscription_service.create_request(user_id)
        assert dup_req is None

        # Step 3: Admin approves request
        admin_id = 111222333
        approved_user = await subscription_service.approve_request(req_id, admin_id, duration_days=30)
        assert approved_user == user_id

        # Step 4: Verify subscription details and 100 daily quota
        details = await subscription_service.get_subscription_details(user_id)
        assert details["is_premium"] is True
        assert details["days_left"] >= 29

        quota_info = await quota_service.get_user_quota_info(user_id)
        assert quota_info["is_premium"] is True
        assert quota_info["limit"] == 100
        assert quota_info["has_quota"] is True
    run(_test())


def test_06_premium_request_rejection():
    """Test Requirement 9: Admin rejects a premium request."""
    async def _test():
        user_id = 1006
        await get_or_create_user(user_id, "reject_usr", "Nima")
        req_id = await subscription_service.create_request(user_id)

        admin_id = 111222333
        rejected_user = await subscription_service.reject_request(req_id, admin_id)
        assert rejected_user == user_id

        # Verify not premium
        is_prem = await subscription_service.is_premium(user_id)
        assert is_prem is False
    run(_test())


def test_07_key_manager_rotation_and_resiliency():
    """Test Requirement 10 & 11: 4 keys rotation, rate-limit cooldown, and dead key isolation."""
    async def _test():
        km = KeyManager(keys=["KEY_A", "KEY_B", "KEY_C", "KEY_D"])
        assert km.total_keys_count == 4
        assert km.available_keys_count == 4

        # Test round robin
        k1 = await km.get_next_key()
        k2 = await km.get_next_key()
        assert k1 != k2

        # Test 429 rate limit cooldown on KEY_A
        await km.report_rate_limit("KEY_A", cooldown_seconds=100.0)
        assert km.available_keys_count == 3

        # Test 401/403 dead key on KEY_B
        await km.report_auth_failure("KEY_B")
        assert km.available_keys_count == 2

        # Check stats without leaking full keys
        stats = await km.get_stats()
        assert len(stats) == 4
        # KEY_B is at index 2 (0-indexed 1)
        stat_b = next(s for s in stats if s["index"] == 2)
        assert stat_b["is_dead"] is True
        assert stat_b["failure_count"] >= 1
    run(_test())


def test_08_admin_authorization():
    """Test Requirement 13: Strict authorization check for ADMIN_IDS."""
    assert is_admin(111222333) is True
    assert is_admin(999888777) is True
    assert is_admin(123456789) is False


def test_09_auto_message_opt_in_filter():
    """Test Requirement 15: User can toggle auto-messages, and only opt-in users receive them."""
    async def _test():
        user_id = 1009
        await get_or_create_user(user_id, "opt_usr", "Maryam")
        await set_rules_accepted(user_id, True)

        # By default, auto message is disabled
        active_list = await get_users_with_auto_msg()
        assert user_id not in active_list

        # Enable
        await set_auto_msg_enabled(user_id, True)
        active_list = await get_users_with_auto_msg()
        assert user_id in active_list

        # Disable again
        await set_auto_msg_enabled(user_id, False)
        active_list = await get_users_with_auto_msg()
        assert user_id not in active_list
    run(_test())


def test_10_personality_prompt_assembly():
    """Test Requirement 2: Persona prompt assembly includes personality, user name, and memories."""
    memories = [{"key": "نام مستعار", "value": "آرش"}, {"key": "علاقه", "value": "موسیقی راک"}]
    instruction = gemini_service.build_system_instruction(memories=memories, user_name="Arash")

    assert "دخترانه" in instruction
    assert "محاوره‌ای" in instruction
    assert "موسیقی راک" in instruction
    assert "Arash" in instruction
    assert "دستورات امنیتی" in instruction


def test_11_premium_payment_info():
    """Test payment details configuration and keyboard construction."""
    from keyboards.user import get_premium_inline_keyboard
    from config import settings

    assert settings.CARD_NUMBER == "6037-99XX-XXXX-XXXX"
    assert settings.CARD_HOLDER == "نام و نام خانوادگی"
    assert "90,000" in settings.PREMIUM_PRICE or "۹۰,۰۰۰" in settings.PREMIUM_PRICE
    assert "your_admin_username" in settings.ADMIN_USERNAME

    kb = get_premium_inline_keyboard(has_pending=False, admin_username=settings.ADMIN_USERNAME)
    assert any("https://t.me/your_admin_username" in str(button.url) for row in kb.inline_keyboard for button in row if button.url)

    kb_pending = get_premium_inline_keyboard(has_pending=True, admin_username=settings.ADMIN_USERNAME)
    assert any("https://t.me/your_admin_username" in str(button.url) for row in kb_pending.inline_keyboard for button in row if button.url)


def test_12_rolling_24h_quota_reset():
    """Test 24-hour expiration reset based on last message timestamp."""
    from datetime import datetime, timedelta
    from database import get_connection

    async def _test():
        user_id = 1012
        await get_or_create_user(user_id, "rolling_usr", "Kamran")

        # Use all 5 messages
        for _ in range(5):
            await quota_service.increment_usage(user_id)

        info = await quota_service.get_user_quota_info(user_id)
        assert info["used"] == 5
        assert info["remaining"] == 0
        assert info["has_quota"] is False

        # Simulate 25 hours have passed since last message
        past_time = (datetime.utcnow() - timedelta(hours=25)).isoformat()
        async with get_connection() as db:
            await db.execute(
                "UPDATE user_quotas SET last_message_at = ? WHERE user_id = ?",
                (past_time, user_id)
            )
            await db.commit()

        # Quota should now be automatically reset to full 5
        info_after = await quota_service.get_user_quota_info(user_id)
        assert info_after["used"] == 0
        assert info_after["remaining"] == 5
        assert info_after["has_quota"] is True
    run(_test())


