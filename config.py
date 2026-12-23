"""
Configuration loader using pydantic-settings and python-dotenv.
Reads environment variables safely without hardcoding secrets.
"""

from typing import List, Optional
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
import os


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # Telegram Bot Token
    BOT_TOKEN: str = Field(default="", description="Telegram Bot Token from @BotFather")

    # Admin Telegram IDs (Comma separated string converted to list of ints)
    ADMIN_IDS: str = Field(default="", description="Comma-separated Telegram user IDs of administrators")

    # Gemini API Keys (4 keys for rotation and failover)
    GEMINI_API_KEY_1: str = Field(default="", description="Gemini API Key 1")
    GEMINI_API_KEY_2: str = Field(default="", description="Gemini API Key 2")
    GEMINI_API_KEY_3: str = Field(default="", description="Gemini API Key 3")
    GEMINI_API_KEY_4: str = Field(default="", description="Gemini API Key 4")

    # Gemini Model Name
    GEMINI_MODEL: str = Field(default="gemini-3.5-flash", description="Active Gemini model name")

    # SQLite Database Path
    DATABASE_PATH: str = Field(default="bot.db", description="Path to SQLite database file")

    # Timezone for Quota Resets and Date Tracking
    TIMEZONE: str = Field(default="Asia/Tehran", description="Timezone name")

    # Quota Limits
    NORMAL_DAILY_QUOTA: int = Field(default=5, description="Daily message quota for normal users")
    PREMIUM_DAILY_QUOTA: int = Field(default=100, description="Daily message quota for premium users")

    # Payment & Premium Settings
    CARD_NUMBER: str = Field(default="6037-99XX-XXXX-XXXX", description="Bank card number for premium subscription")
    CARD_HOLDER: str = Field(default="نام و نام خانوادگی", description="Cardholder name")
    PREMIUM_PRICE: str = Field(default="۹۰,۰۰۰ تومان", description="Premium subscription price text")
    ADMIN_USERNAME: str = Field(default="your_admin_username", description="Admin Telegram username without @")

    # Memory Limits
    MAX_SHORT_TERM_MESSAGES: int = Field(default=12, description="Number of recent messages to retain in context")

    @property
    def admin_id_list(self) -> List[int]:
        """Parse comma-separated ADMIN_IDS into a list of integers."""
        if not self.ADMIN_IDS.strip():
            return []
        ids = []
        for item in self.ADMIN_IDS.split(","):
            cleaned = item.strip()
            if cleaned.isdigit():
                ids.append(int(cleaned))
        return ids

    @property
    def gemini_keys(self) -> List[str]:
        """Return all non-empty Gemini API keys."""
        keys = [
            self.GEMINI_API_KEY_1.strip(),
            self.GEMINI_API_KEY_2.strip(),
            self.GEMINI_API_KEY_3.strip(),
            self.GEMINI_API_KEY_4.strip()
        ]
        return [k for k in keys if k]


# Global instance
settings = Settings()
