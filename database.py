"""
Asynchronous Database layer using aiosqlite.
Manages database initialization, tables, and CRUD operations.
"""

from contextlib import asynccontextmanager
import aiosqlite
from datetime import datetime
from typing import Optional, Dict, Any, List
from config import settings


@asynccontextmanager
async def get_connection():
    """Async context manager for SQLite database connection."""
    async with aiosqlite.connect(settings.DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        yield db


async def init_db() -> None:
    """Initialize SQLite database and create all required tables with indexes."""
    async with get_connection() as db:
        # Users table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                is_blocked INTEGER DEFAULT 0,
                accepted_rules INTEGER DEFAULT 0,
                auto_msg_enabled INTEGER DEFAULT 0,
                created_at TEXT
            )
        """)

        # Short-term messages history table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                role TEXT,
                content TEXT,
                created_at TEXT,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        """)
        await db.execute("CREATE INDEX IF NOT EXISTS idx_messages_user_id ON messages(user_id)")

        # Long-term user memories table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS user_memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                memory_key TEXT,
                memory_value TEXT,
                updated_at TEXT,
                FOREIGN KEY (user_id) REFERENCES users(user_id),
                UNIQUE(user_id, memory_key)
            )
        """)
        await db.execute("CREATE INDEX IF NOT EXISTS idx_memories_user_id ON user_memories(user_id)")

        # Daily usage tracking table (based on Tehran date)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS daily_usage (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                usage_date TEXT,
                message_count INTEGER DEFAULT 0,
                FOREIGN KEY (user_id) REFERENCES users(user_id),
                UNIQUE(user_id, usage_date)
            )
        """)
        await db.execute("CREATE INDEX IF NOT EXISTS idx_daily_usage_user_date ON daily_usage(user_id, usage_date)")

        # 24-hour sliding window user quotas table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS user_quotas (
                user_id INTEGER PRIMARY KEY,
                used_count INTEGER DEFAULT 0,
                last_message_at TEXT,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        """)

        # Subscriptions table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS subscriptions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                start_date TEXT,
                end_date TEXT,
                is_active INTEGER DEFAULT 1,
                approved_by INTEGER,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        """)
        await db.execute("CREATE INDEX IF NOT EXISTS idx_subscriptions_user_id ON subscriptions(user_id)")

        # Premium upgrade requests table
        await db.execute("""
            CREATE TABLE IF NOT EXISTS premium_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                status TEXT DEFAULT 'pending',
                created_at TEXT,
                reviewed_by INTEGER,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            )
        """)

        # Bot global dynamic settings
        await db.execute("""
            CREATE TABLE IF NOT EXISTS bot_settings (
                setting_key TEXT PRIMARY KEY,
                setting_value TEXT
            )
        """)

        # Initialize default model setting if absent
        cursor = await db.execute("SELECT setting_value FROM bot_settings WHERE setting_key = 'gemini_model'")
        row = await cursor.fetchone()
        if not row:
            await db.execute(
                "INSERT INTO bot_settings (setting_key, setting_value) VALUES (?, ?)",
                ("gemini_model", settings.GEMINI_MODEL)
            )

        await db.commit()


# ==================== User Repository ====================

async def get_or_create_user(user_id: int, username: Optional[str], first_name: Optional[str]) -> Dict[str, Any]:
    """Retrieve existing user or register a new one safely."""
    async with get_connection() as db:
        now = datetime.utcnow().isoformat()
        await db.execute(
            """INSERT INTO users (user_id, username, first_name, is_blocked, accepted_rules, auto_msg_enabled, created_at)
               VALUES (?, ?, ?, 0, 0, 0, ?)
               ON CONFLICT(user_id) DO UPDATE SET
                   username = CASE WHEN excluded.username != '' THEN excluded.username ELSE users.username END,
                   first_name = CASE WHEN excluded.first_name != '' THEN excluded.first_name ELSE users.first_name END
            """,
            (user_id, username or "", first_name or "", now)
        )
        await db.commit()
        cursor = await db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        row = await cursor.fetchone()
        return dict(row) if row else {}


async def get_user(user_id: int) -> Optional[Dict[str, Any]]:
    """Retrieve user by ID."""
    async with get_connection() as db:
        cursor = await db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        row = await cursor.fetchone()
        return dict(row) if row else None


async def set_rules_accepted(user_id: int, accepted: bool = True) -> None:
    """Update rule acceptance status."""
    async with get_connection() as db:
        await db.execute("UPDATE users SET accepted_rules = ? WHERE user_id = ?", (1 if accepted else 0, user_id))
        await db.commit()


async def is_user_blocked(user_id: int) -> bool:
    """Check if user is blocked by admin."""
    user = await get_user(user_id)
    return bool(user and user.get("is_blocked", 0) == 1)


async def set_user_blocked(user_id: int, blocked: bool) -> None:
    """Block or unblock user."""
    async with get_connection() as db:
        await db.execute("UPDATE users SET is_blocked = ? WHERE user_id = ?", (1 if blocked else 0, user_id))
        await db.commit()


async def set_auto_msg_enabled(user_id: int, enabled: bool) -> None:
    """Enable or disable proactive auto messages for user."""
    async with get_connection() as db:
        await db.execute("UPDATE users SET auto_msg_enabled = ? WHERE user_id = ?", (1 if enabled else 0, user_id))
        await db.commit()


async def get_users_with_auto_msg() -> List[int]:
    """Retrieve all user IDs that have auto messages enabled and are not blocked."""
    async with get_connection() as db:
        cursor = await db.execute(
            "SELECT user_id FROM users WHERE auto_msg_enabled = 1 AND is_blocked = 0 AND accepted_rules = 1"
        )
        rows = await cursor.fetchall()
        return [row["user_id"] for row in rows]


# ==================== Settings Repository ====================

async def get_bot_setting(key: str, default: str = "") -> str:
    """Retrieve dynamic bot setting from database."""
    async with get_connection() as db:
        cursor = await db.execute("SELECT setting_value FROM bot_settings WHERE setting_key = ?", (key,))
        row = await cursor.fetchone()
        return row["setting_value"] if row else default


async def set_bot_setting(key: str, value: str) -> None:
    """Update or insert dynamic bot setting."""
    async with get_connection() as db:
        await db.execute(
            """INSERT INTO bot_settings (setting_key, setting_value) VALUES (?, ?)
               ON CONFLICT(setting_key) DO UPDATE SET setting_value = excluded.setting_value""",
            (key, str(value))
        )
        await db.commit()


# ==================== Stats Repository ====================

async def get_admin_stats() -> Dict[str, Any]:
    """Compile aggregated statistics for Admin Dashboard."""
    async with get_connection() as db:
        c1 = await db.execute("SELECT COUNT(*) AS total FROM users")
        total_users = (await c1.fetchone())["total"]

        c2 = await db.execute("SELECT COUNT(*) AS blocked FROM users WHERE is_blocked = 1")
        blocked_users = (await c2.fetchone())["blocked"]

        c3 = await db.execute("SELECT COUNT(DISTINCT user_id) AS active FROM daily_usage")
        active_users = (await c3.fetchone())["active"]

        c4 = await db.execute("SELECT COUNT(*) AS premium FROM subscriptions WHERE is_active = 1")
        premium_users = (await c4.fetchone())["premium"]

        c5 = await db.execute("SELECT COUNT(*) AS pending FROM premium_requests WHERE status = 'pending'")
        pending_requests = (await c5.fetchone())["pending"]

        c6 = await db.execute("SELECT SUM(message_count) AS total_msgs FROM daily_usage")
        total_messages = (await c6.fetchone())["total_msgs"] or 0

        active_model = await get_bot_setting("gemini_model", settings.GEMINI_MODEL)

        return {
            "total_users": total_users,
            "blocked_users": blocked_users,
            "active_users": active_users,
            "premium_users": premium_users,
            "pending_requests": pending_requests,
            "total_messages": total_messages,
            "active_model": active_model
        }
