"""
Memory Service.
Manages short-term conversation context (sliding window) and
long-term user memories (facts, preferences, explicit notes) with full user control.
"""

from datetime import datetime
from typing import List, Dict, Optional, Any
from database import get_connection
from config import settings


class MemoryService:
    # ==================== Short-Term Memory ====================

    async def save_message(self, user_id: int, role: str, content: str) -> None:
        """Persist a message turn (user or model) into SQLite."""
        async with get_connection() as db:
            now = datetime.utcnow().isoformat()
            await db.execute(
                "INSERT INTO messages (user_id, role, content, created_at) VALUES (?, ?, ?, ?)",
                (user_id, role, content, now)
            )
            await db.commit()

    async def get_recent_history(self, user_id: int, limit: Optional[int] = None) -> List[Dict[str, str]]:
        """
        Fetch the most recent N messages for the context window in chronological order.
        """
        limit = limit or settings.MAX_SHORT_TERM_MESSAGES
        async with get_connection() as db:
            cursor = await db.execute(
                """
                SELECT role, content FROM (
                    SELECT id, role, content FROM messages
                    WHERE user_id = ?
                    ORDER BY id DESC
                    LIMIT ?
                ) ORDER BY id ASC
                """,
                (user_id, limit)
            )
            rows = await cursor.fetchall()
            return [{"role": r["role"], "content": r["content"]} for r in rows]

    async def clear_history(self, user_id: int) -> int:
        """Delete all short-term conversation history for a user."""
        async with get_connection() as db:
            cursor = await db.execute("DELETE FROM messages WHERE user_id = ?", (user_id,))
            deleted = cursor.rowcount
            await db.commit()
            return deleted

    # ==================== Long-Term Memory ====================

    async def set_memory(self, user_id: int, key: str, value: str) -> None:
        """Add or update a persistent memory fact for a user."""
        async with get_connection() as db:
            now = datetime.utcnow().isoformat()
            await db.execute(
                """
                INSERT INTO user_memories (user_id, memory_key, memory_value, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id, memory_key) DO UPDATE SET
                    memory_value = excluded.memory_value,
                    updated_at = excluded.updated_at
                """,
                (user_id, key.strip(), value.strip(), now)
            )
            await db.commit()

    async def get_memories(self, user_id: int) -> List[Dict[str, Any]]:
        """Retrieve all active long-term memories for a user."""
        async with get_connection() as db:
            cursor = await db.execute(
                "SELECT id, memory_key, memory_value, updated_at FROM user_memories WHERE user_id = ? ORDER BY id ASC",
                (user_id,)
            )
            rows = await cursor.fetchall()
            return [
                {
                    "id": r["id"],
                    "key": r["memory_key"],
                    "value": r["memory_value"],
                    "updated_at": r["updated_at"]
                }
                for r in rows
            ]

    async def delete_memory_by_id(self, user_id: int, memory_id: int) -> bool:
        """Delete a specific memory entry belonging to a user."""
        async with get_connection() as db:
            cursor = await db.execute(
                "DELETE FROM user_memories WHERE user_id = ? AND id = ?",
                (user_id, memory_id)
            )
            deleted = cursor.rowcount > 0
            await db.commit()
            return deleted

    async def clear_all_memories(self, user_id: int) -> int:
        """Purge all long-term memory for a user upon request."""
        async with get_connection() as db:
            cursor = await db.execute("DELETE FROM user_memories WHERE user_id = ?", (user_id,))
            deleted = cursor.rowcount
            await db.commit()
            return deleted


# Global service instance
memory_service = MemoryService()
