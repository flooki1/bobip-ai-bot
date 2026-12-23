"""
Quota Service.
Enforces rolling 24-hour conversation limits based on each user's last message time.
Normal users: 5 messages per 24 hours. Premium users: 100 messages per 24 hours.
"""

from datetime import datetime, timedelta
from typing import Dict, Any, Optional
from database import get_connection
from config import settings
from services.subscription_service import subscription_service


def format_time_remaining(seconds: int) -> str:
    """Format seconds into human-readable Persian duration."""
    if seconds <= 0:
        return "هم‌اکنون"
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    if hours > 0 and minutes > 0:
        return f"{hours} ساعت و {minutes} دقیقه"
    elif hours > 0:
        return f"{hours} ساعت"
    else:
        return f"{max(1, minutes)} دقیقه"


class QuotaService:
    async def get_user_quota_info(self, user_id: int) -> Dict[str, Any]:
        """
        Retrieve current 24-hour quota status for user.
        Resets automatically if 24 hours have passed since the last message.
        """
        is_prem = await subscription_service.is_premium(user_id)
        is_adm = user_id in settings.admin_id_list
        limit = 999999 if is_adm else (settings.PREMIUM_DAILY_QUOTA if is_prem else settings.NORMAL_DAILY_QUOTA)

        now = datetime.utcnow()
        used = 0
        reset_in_seconds = 0
        last_message_at: Optional[str] = None

        async with get_connection() as db:
            cursor = await db.execute(
                "SELECT used_count, last_message_at FROM user_quotas WHERE user_id = ?",
                (user_id,)
            )
            row = await cursor.fetchone()

        if row and row["last_message_at"]:
            last_message_at = row["last_message_at"]
            try:
                last_dt = datetime.fromisoformat(last_message_at)
                diff_seconds = (now - last_dt).total_seconds()
                if diff_seconds >= 24 * 3600:
                    # 24 hours have passed since last message: quota is fully reset
                    used = 0
                    reset_in_seconds = 0
                else:
                    used = row["used_count"]
                    reset_in_seconds = max(0, int(24 * 3600 - diff_seconds))
            except Exception:
                used = 0
                reset_in_seconds = 0

        remaining = max(0, limit - used)
        return {
            "user_id": user_id,
            "is_premium": is_prem,
            "used": used,
            "limit": limit,
            "remaining": remaining,
            "has_quota": remaining > 0,
            "reset_in_seconds": reset_in_seconds,
            "last_message_at": last_message_at
        }

    async def can_send_message(self, user_id: int) -> bool:
        """Check if user has remaining quota."""
        info = await self.get_user_quota_info(user_id)
        return info["has_quota"]

    async def increment_usage(self, user_id: int) -> int:
        """
        Atomically increment message count and update last_message_at to now.
        Only invoked AFTER a successful AI response generation.
        """
        now = datetime.utcnow()
        now_iso = now.isoformat()

        async with get_connection() as db:
            cursor = await db.execute(
                "SELECT used_count, last_message_at FROM user_quotas WHERE user_id = ?",
                (user_id,)
            )
            row = await cursor.fetchone()

            new_count = 1
            if row and row["last_message_at"]:
                try:
                    last_dt = datetime.fromisoformat(row["last_message_at"])
                    diff_seconds = (now - last_dt).total_seconds()
                    if diff_seconds < 24 * 3600:
                        new_count = row["used_count"] + 1
                    else:
                        new_count = 1
                except Exception:
                    new_count = 1

            await db.execute(
                """
                INSERT INTO user_quotas (user_id, used_count, last_message_at)
                VALUES (?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    used_count = ?,
                    last_message_at = ?
                """,
                (user_id, new_count, now_iso, new_count, now_iso)
            )

            # Also maintain daily_usage for historical analytics
            today_str = now.strftime("%Y-%m-%d")
            await db.execute(
                """
                INSERT INTO daily_usage (user_id, usage_date, message_count)
                VALUES (?, ?, 1)
                ON CONFLICT(user_id, usage_date) DO UPDATE SET
                    message_count = daily_usage.message_count + 1
                """,
                (user_id, today_str)
            )
            await db.commit()

            return new_count


# Global service instance
quota_service = QuotaService()
