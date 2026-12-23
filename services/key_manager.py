"""
Gemini Key Manager.
Implements intelligent Round-Robin rotation, rate-limit cooldown,
dead key isolation, and concurrency safety without leaking keys in logs.
"""

import asyncio
import logging
import time
from typing import List, Optional, Dict, Any
from config import settings

logger = logging.getLogger(__name__)


def mask_key(key: str) -> str:
    """Mask key for safe logging (e.g. 'AIza...abcd')."""
    if not key or len(key) < 8:
        return "***"
    return f"{key[:4]}...{key[-4:]}"


class KeyState:
    def __init__(self, key: str, index: int):
        self.key: str = key
        self.index: int = index
        self.is_dead: bool = False
        self.cooldown_until: float = 0.0
        self.success_count: int = 0
        self.failure_count: int = 0

    @property
    def is_available(self) -> bool:
        if self.is_dead:
            return False
        return time.time() >= self.cooldown_until


class KeyManager:
    def __init__(self, keys: Optional[List[str]] = None):
        raw_keys = keys if keys is not None else settings.gemini_keys
        self._keys: List[KeyState] = [KeyState(k, idx + 1) for idx, k in enumerate(raw_keys)]
        self._current_index: int = 0
        self._lock = asyncio.Lock()

    def update_keys(self, new_keys: List[str]) -> None:
        """Update active keys list dynamically."""
        self._keys = [KeyState(k, idx + 1) for idx, k in enumerate(new_keys)]
        self._current_index = 0

    @property
    def total_keys_count(self) -> int:
        return len(self._keys)

    @property
    def available_keys_count(self) -> int:
        return sum(1 for k in self._keys if k.is_available)

    async def get_next_key(self) -> Optional[str]:
        """
        Select the next available key using Round-Robin.
        Returns None if no keys are currently usable.
        """
        async with self._lock:
            if not self._keys:
                return None

            n = len(self._keys)
            # Search through keys starting from current index
            for _ in range(n):
                candidate = self._keys[self._current_index]
                self._current_index = (self._current_index + 1) % n

                if candidate.is_available:
                    return candidate.key

            # If all are cooling down, return the one whose cooldown expires earliest (if not dead)
            usable = [k for k in self._keys if not k.is_dead]
            if usable:
                usable.sort(key=lambda x: x.cooldown_until)
                best = usable[0]
                wait_time = max(0.0, best.cooldown_until - time.time())
                if wait_time <= 10.0:  # If within a short wait, wait and return
                    logger.info(f"All keys busy. Short sleep {wait_time:.1f}s for Key #{best.index}")
                    await asyncio.sleep(wait_time)
                    return best.key

            logger.error("No usable Gemini API keys currently available.")
            return None

    async def report_success(self, key: str) -> None:
        """Record successful invocation."""
        async with self._lock:
            for k in self._keys:
                if k.key == key:
                    k.success_count += 1
                    k.cooldown_until = 0.0
                    break

    async def report_rate_limit(self, key: str, cooldown_seconds: float = 60.0) -> None:
        """Mark key in cooldown due to 429 Rate Limit."""
        async with self._lock:
            for k in self._keys:
                if k.key == key:
                    k.failure_count += 1
                    k.cooldown_until = time.time() + cooldown_seconds
                    logger.warning(
                        f"Rate limit on Key #{k.index} ({mask_key(k.key)}). Cooling down for {cooldown_seconds}s."
                    )
                    break

    async def report_auth_failure(self, key: str) -> None:
        """Mark key permanently dead due to 401/403 Invalid API Key."""
        async with self._lock:
            for k in self._keys:
                if k.key == key:
                    k.is_dead = True
                    k.failure_count += 1
                    logger.error(
                        f"Authentication failure on Key #{k.index} ({mask_key(k.key)}). Marked as permanently dead."
                    )
                    break

    async def report_server_error(self, key: str, cooldown_seconds: float = 10.0) -> None:
        """Temporary pause on key due to 5xx server error."""
        async with self._lock:
            for k in self._keys:
                if k.key == key:
                    k.failure_count += 1
                    k.cooldown_until = time.time() + cooldown_seconds
                    logger.warning(f"Server error on Key #{k.index}. Brief cooldown {cooldown_seconds}s.")
                    break

    async def get_stats(self) -> List[Dict[str, Any]]:
        """Return diagnostic stats without revealing secret keys."""
        async with self._lock:
            stats = []
            for k in self._keys:
                stats.append({
                    "index": k.index,
                    "masked": mask_key(k.key),
                    "is_dead": k.is_dead,
                    "is_available": k.is_available,
                    "cooldown_remaining": max(0, int(k.cooldown_until - time.time())),
                    "success_count": k.success_count,
                    "failure_count": k.failure_count
                })
            return stats


# Global KeyManager instance
key_manager = KeyManager()
