"""
Subscription Service.
Manages user subscriptions, duration calculation, and atomic admin approval/rejection.
"""

from datetime import datetime, timedelta
import pytz
from typing import Optional, Dict, Any, List
from database import get_connection
from config import settings


def get_tehran_now() -> datetime:
    """Current timestamp in Tehran timezone."""
    tz = pytz.timezone(settings.TIMEZONE)
    return datetime.now(tz)


class SubscriptionService:
    async def is_premium(self, user_id: int) -> bool:
        """
        Check if user holds an active, non-expired premium subscription.
        Automatically deactivates expired subscriptions.
        """
        async with get_connection() as db:
            cursor = await db.execute(
                "SELECT id, end_date, is_active FROM subscriptions WHERE user_id = ? AND is_active = 1",
                (user_id,)
            )
            sub = await cursor.fetchone()
            if not sub:
                return False

            now_str = get_tehran_now().strftime("%Y-%m-%d %H:%M:%S")
            if sub["end_date"] < now_str:
                # Subscription expired
                await db.execute("UPDATE subscriptions SET is_active = 0 WHERE id = ?", (sub["id"],))
                await db.commit()
                return False

            return True

    async def get_subscription_details(self, user_id: int) -> Dict[str, Any]:
        """Fetch human-readable subscription status."""
        is_prem = await self.is_premium(user_id)
        if not is_prem:
            return {"is_premium": False, "status_text": "کاربر عادی", "end_date": None, "days_left": 0}

        async with get_connection() as db:
            cursor = await db.execute(
                "SELECT end_date FROM subscriptions WHERE user_id = ? AND is_active = 1",
                (user_id,)
            )
            sub = await cursor.fetchone()
            if not sub:
                return {"is_premium": False, "status_text": "کاربر عادی", "end_date": None, "days_left": 0}

            end_dt = datetime.strptime(sub["end_date"], "%Y-%m-%d %H:%M:%S")
            now_dt = get_tehran_now().replace(tzinfo=None)
            days_left = max(0, (end_dt - now_dt).days)

            return {
                "is_premium": True,
                "status_text": "کاربر ویژه (پریمیوم) 💎",
                "end_date": sub["end_date"],
                "days_left": days_left
            }

    async def create_request(self, user_id: int) -> Optional[int]:
        """
        Create a pending premium request if no pending request already exists.
        Returns request_id if created, None if already pending.
        """
        async with get_connection() as db:
            cursor = await db.execute(
                "SELECT id FROM premium_requests WHERE user_id = ? AND status = 'pending'",
                (user_id,)
            )
            existing = await cursor.fetchone()
            if existing:
                return None

            now_str = get_tehran_now().strftime("%Y-%m-%d %H:%M:%S")
            cursor = await db.execute(
                "INSERT INTO premium_requests (user_id, status, created_at) VALUES (?, 'pending', ?)",
                (user_id, now_str)
            )
            req_id = cursor.lastrowid
            await db.commit()
            return req_id

    async def approve_request(self, request_id: int, admin_id: int, duration_days: int = 30) -> Optional[int]:
        """
        Atomically approve a premium request and activate a 30-day subscription.
        Returns target user_id on success, None if request was already handled.
        """
        async with get_connection() as db:
            # Atomic update: only update if still pending
            cursor = await db.execute(
                "UPDATE premium_requests SET status = 'approved', reviewed_by = ? WHERE id = ? AND status = 'pending'",
                (admin_id, request_id)
            )
            if cursor.rowcount == 0:
                return None

            cursor = await db.execute("SELECT user_id FROM premium_requests WHERE id = ?", (request_id,))
            row = await cursor.fetchone()
            user_id = row["user_id"]

            now = get_tehran_now()
            start_str = now.strftime("%Y-%m-%d %H:%M:%S")
            end_str = (now + timedelta(days=duration_days)).strftime("%Y-%m-%d %H:%M:%S")

            # Deactivate previous active subscriptions for this user
            await db.execute("UPDATE subscriptions SET is_active = 0 WHERE user_id = ?", (user_id,))

            # Insert new subscription
            await db.execute(
                """
                INSERT INTO subscriptions (user_id, start_date, end_date, is_active, approved_by)
                VALUES (?, ?, ?, 1, ?)
                """,
                (user_id, start_str, end_str, admin_id)
            )
            await db.commit()
            return user_id

    async def reject_request(self, request_id: int, admin_id: int) -> Optional[int]:
        """
        Atomically reject a premium request.
        Returns target user_id on success, None if request was already handled.
        """
        async with get_connection() as db:
            cursor = await db.execute(
                "UPDATE premium_requests SET status = 'rejected', reviewed_by = ? WHERE id = ? AND status = 'pending'",
                (admin_id, request_id)
            )
            if cursor.rowcount == 0:
                return None

            cursor = await db.execute("SELECT user_id FROM premium_requests WHERE id = ?", (request_id,))
            row = await cursor.fetchone()
            await db.commit()
            return row["user_id"]


# Global service instance
subscription_service = SubscriptionService()
