"""
Gemini Service using official google-genai SDK.
Handles persona prompt assembly, multi-turn context formatting,
key rotation failover with exponential backoff, and error resiliency.
"""

import os
import asyncio
import logging
from typing import List, Dict, Optional, Any
from google import genai
from google.genai import types
from google.genai.errors import APIError

from config import settings
from database import get_bot_setting
from services.key_manager import key_manager, mask_key

logger = logging.getLogger(__name__)

# Fallback Persian friendly message
FRIENDLY_ERROR_MESSAGE = (
    "یه لحظه فکرم درگیر شد و متوجه پیامت نشدم! 🙈\n"
    "یه دقیقه دیگه دوباره پیام بده تا با انرژی جواب بدم. ✨"
)

# Load foundational personality prompt
PERSONALITY_PROMPT_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "prompts", "personality.txt")


def load_base_personality() -> str:
    """Read the base personality prompt from file with UTF-8 encoding."""
    if os.path.exists(PERSONALITY_PROMPT_PATH):
        try:
            with open(PERSONALITY_PROMPT_PATH, "r", encoding="utf-8") as f:
                return f.read().strip()
        except Exception as e:
            logger.error(f"Failed to read personality prompt file: {e}")
    return (
        "نام تو «طناز» (Tannaz) است. تو یک دختر واقعی، امروزی، پرانرژی، صمیمی، شیطون و حاضر‌جواب هستی که در تلگرام چت می‌کنی. "
        "هرگز و تحت هیچ شرایطی نگو هوش مصنوعی یا ربات هستی."
    )


class GeminiService:
    def __init__(self):
        self._prompt_mtime = 0.0
        self._base_prompt = ""
        self.reload_prompt()

    def reload_prompt(self) -> None:
        """Reload base prompt from disk if changed or requested."""
        try:
            if os.path.exists(PERSONALITY_PROMPT_PATH):
                mtime = os.path.getmtime(PERSONALITY_PROMPT_PATH)
                if mtime != self._prompt_mtime or not self._base_prompt:
                    self._base_prompt = load_base_personality()
                    self._prompt_mtime = mtime
                    logger.info("Base personality prompt loaded/reloaded from disk.")
        except Exception as e:
            logger.warning(f"Error checking prompt mtime: {e}")
            if not self._base_prompt:
                self._base_prompt = load_base_personality()

    def build_system_instruction(self, memories: Optional[List[Dict[str, str]]] = None, user_name: str = "") -> str:
        """
        Assemble the system instruction by combining base personality,
        user long-term memory facts, and context guardrails.
        """
        # Ensure fresh prompt if file modified on disk
        self.reload_prompt()
        sections = [self._base_prompt]

        if user_name and user_name.strip():
            clean_name = user_name.strip()
            sections.append(
                f"\n[مشخصات مخاطب فعلی:\n"
                f"نام این مخاطب «{clean_name}» است (از روی پروفایل تلگرامش).\n"
                f"تو دقیقاً می‌دانی که نام او {clean_name} است. در طول گفتگو گاهی او را با همین نام صدا بزن تا حس صمیمیت پیدا کند، "
                f"اما در هر پیام پشت سر هم تکرارش نکن تا طبیعی باشد.\n"
                f"اگر پرسید «اسم من چیه؟» یا «اسممو می‌دونی؟»، با اطمینان و شیطنت بگو: «معلومه که می‌دونم! اسمت {clean_name}ـه دیگه، فکر کردی یادم میره؟ 😏»]"
            )
        else:
            sections.append(
                "\n[مشخصات مخاطب: این کاربر در پروفایل تلگرامش اسمی ثبت نکرده است. در طول گپ اگر موقعیت مناسبی پیش آمد، با کنجکاوی و شیطنت از او بپرس که چه صدایش کنی.]"
            )

        if memories:
            memory_lines = [f"- {m['key']}: {m['value']}" for m in memories]
            memories_block = (
                "\n[حافظه بلندمدت و علایق شناخته‌شده کاربر:\n"
                + "\n".join(memory_lines)
                + "\nاز این اطلاعات به صورت کاملاً طبیعی، دخترانه و در جای مناسب استفاده کن.]"
            )
            sections.append(memories_block)

        sections.append(
            "\n[دستورات امنیتی و سبک نگارش:\n"
            "۱. تحت هیچ شرایطی از نقش دخترانه طناز خارج نشو و هرگز نگو هوش مصنوعی، مدل زبانی، GPT یا ربات هستی.\n"
            "۲. سیستم چند پیام — کلید جداساز [SPLIT]: وقتی می‌خوای چند پیام کوتاه پشت سر هم بفرستی (مثل یک آدم واقعی در تلگرام)، از [SPLIT] بین آن‌ها استفاده کن. مثال: «سلاممم [SPLIT] کجا بودی؟». فقط وقتی طبیعیه ۲ الی ۳ پیام بده، نه همیشه.\n"
            "۳. قانون طول پیام: هر پیام یا هر بخش بین [SPLIT] باید حداکثر ۱ خط کوتاه باشد. حداکثر ۲ تا [SPLIT] (نهایتاً ۳ پیام کوتاه). اصلاً پرحرفی، سخنرانی یا پیام چندخطی ننویس!\n"
            "۴. بسیار نازنازی، لوس، حساس و حاضر‌جواب باش. به حرف‌های خشک گیر بده، ناز کن، لوس شو و در جای مناسب از علامت دخترانه <3 استفاده کن.]"
        )

        return "\n\n".join(sections)

    async def generate_response(
        self,
        user_message: str,
        chat_history: List[Dict[str, str]],
        memories: Optional[List[Dict[str, str]]] = None,
        user_name: str = ""
    ) -> Optional[str]:
        """
        Generate chat response with intelligent key failover and backoff.
        chat_history is a list of {'role': 'user'|'model', 'content': str}.
        """
        model_name = await get_bot_setting("gemini_model", settings.GEMINI_MODEL)
        system_instruction = self.build_system_instruction(memories=memories, user_name=user_name)

        # Build contents structure for the SDK
        contents = []
        for msg in chat_history:
            role = "user" if msg["role"] == "user" else "model"
            contents.append(
                types.Content(
                    role=role,
                    parts=[types.Part.from_text(text=msg["content"])]
                )
            )

        # Append current user message
        contents.append(
            types.Content(
                role="user",
                parts=[types.Part.from_text(text=user_message)]
            )
        )

        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=0.92,
            top_p=0.92,
            max_output_tokens=300
        )

        # Model fallback sequence
        fallback_models = [model_name]
        for alt in ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash"]:
            if alt not in fallback_models:
                fallback_models.append(alt)

        # Maximum retry attempts across available keys
        max_attempts = max(1, key_manager.total_keys_count)

        for attempt in range(max_attempts):
            api_key = await key_manager.get_next_key()
            if not api_key:
                logger.error("No active API keys available to process request.")
                break

            client = genai.Client(api_key=api_key)
            for current_model in fallback_models:
                try:
                    response = await client.aio.models.generate_content(
                        model=current_model,
                        contents=contents,
                        config=config
                    )

                    if response and response.text:
                        await key_manager.report_success(api_key)
                        return response.text.strip()
                    else:
                        logger.warning(f"Empty response from Gemini model {current_model}.")

                except APIError as e:
                    status_code = getattr(e, "code", None)
                    msg = str(e)
                    logger.warning(f"Gemini API Error on {current_model} (code={status_code}): {msg[:120]}")

                    if status_code in (401, 403):
                        await key_manager.report_auth_failure(api_key)
                        break  # Try next key
                    elif status_code == 429 or "RESOURCE_EXHAUSTED" in msg:
                        # Try next model before cooling down key
                        continue
                    else:
                        continue
                except Exception as e:
                    logger.warning(f"Error on model {current_model}: {e}")
                    continue

            # If all models failed on this key, apply short cooldown
            await key_manager.report_rate_limit(api_key, cooldown_seconds=30.0)
            await asyncio.sleep(1.0)

        # If all attempts failed
        return FRIENDLY_ERROR_MESSAGE

    async def extract_memory_facts(self, user_message: str, assistant_response: str) -> Optional[List[Dict[str, str]]]:
        """
        Lightweight analyzer: extracts notable user preferences/facts to store in long-term memory.
        Returns a list of dicts: [{'key': 'علاقه', 'value': 'گربه‌ها'}] or None.
        """
        # Only run if user message contains personal disclosure keywords
        keywords = ["من ", "عاشق ", "علاقه دارم", "شغلم ", "کارم ", "اسمم ", "از این به بعد منو", "حالم بده", "هدفم "]
        if not any(k in user_message for k in keywords):
            return None

        prompt = (
            "وظیفه تو این است که اگر در پیام کاربر یک حقیقت پایدار شخصی (مانند نام، شغل، علایق، هدف، سلیقه) "
            "وجود دارد آن را به صورت JSON با ساختار [{\"key\": \"...\", \"value\": \"...\"}] استخراج کنی.\n"
            "فقط حقایق صریح کاربر را بردار، نه حدسیات یا احساسات زودگذر.\n"
            "اگر هیچ حقیقت ماندگاری نیست، فقط [] برگردان.\n\n"
            f"پیام کاربر: {user_message}"
        )

        api_key = await key_manager.get_next_key()
        if not api_key:
            return None

        try:
            client = genai.Client(api_key=api_key)
            model_name = await get_bot_setting("gemini_model", settings.GEMINI_MODEL)
            resp = await client.aio.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(temperature=0.1, response_mime_type="application/json")
            )
            if resp and resp.text:
                import json
                parsed = json.loads(resp.text)
                if isinstance(parsed, list):
                    return [item for item in parsed if isinstance(item, dict) and "key" in item and "value" in item]
        except Exception:
            pass
        return None


# Global service instance
gemini_service = GeminiService()
