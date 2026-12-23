# 🌸 بوبیپ (Bobip) - ربات تلگرام گفت‌وگومحور و شخصیت‌محور هوشمند

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![aiogram](https://img.shields.io/badge/aiogram-3.x-2CA5E0?logo=telegram&logoColor=white)
![Gemini](https://img.shields.io/badge/Google_Gen_AI-Gemini-4285F4?logo=google&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)
![Release](https://img.shields.io/badge/Release-v1.0.0-blue)

> **English Overview:** A production-ready, modular conversational AI Telegram bot with a consistent Persian persona, short- and long-term user memory, **multi-key Gemini API rotation & failover**, daily quota management, premium subscription workflow, and a full admin panel. Built with `Python 3.11+`, `aiogram 3`, `aiosqlite`, and the official `Google Gen AI SDK`.

---

یک ربات تلگرام کامل، ماژولار و تولیدی با شخصیت دخترانه، بانمک، باهوش و شوخ‌طبع با لحن فارسی محاوره‌ای، ساخته‌شده با **Python 3.11+**، **aiogram 3.x**، **SQLite (aiosqlite)** و **Google Gen AI SDK رسمی**.

---

## ✨ ویژگی‌های برجسته ربات

- 🎭 **شخصیت پایدار و طبیعی:** لحن فارسی محاوره‌ای صمیمی، پاسخ‌های کوتاه و بجا (۱ تا ۳ جمله)، شوخ‌طبع بدون اغراق یا چاپلوسی، دارای مرزهای سالم روانشناختی.
- 🔄 **سیستم چرخش ۴ کلید Gemini API:** استفاده هوشمند از ۴ کلید، سوییچ آنی در صورت خطای ۴۲۹ (Rate Limit)، ایزوله‌سازی کلید نامعتبر (۴۰۱/۴۰۳) و قفل همزمانی بدون نشت کلید در لاگ‌ها.
- 📊 **سهمیه روزانه بر مبنای افق تهران:** ۱۰ پیام برای کاربران عادی و ۱۰۰ پیام برای کاربران پریمیوم، ریست خودکار در ساعت ۰۰:۰۰ بامداد تهران (`Asia/Tehran`).
- 💎 **سیستم پریمیوم با تأیید دستی ادمین:** درخواست ارتقا توسط کاربر با یک کلیک برای ادمین‌ها ارسال شده و ادمین با دکمه‌های شیشه‌ای «تأیید» یا «رد» اشتراک ۳۰ روزه را فعال می‌کند.
- 🧠 **حافظه دوسطحی:**
  - **کوتاه‌مدت:** پنجره لغزان آخرین پیام‌ها برای حفظ پیوستگی موضوع گفتگو.
  - **بلندمدت:** ثبت حقایق، علایق، نام ترجیحی و پروژه‌ها با امکان مشاهده، حذف انتخابی یا پاک‌سازی کامل توسط کاربر.
- ⚙️ **تنظیمات و حریم خصوصی:** پذیرش شفاف قوانین در شروع (`/start`)، امکان پاک‌سازی تاریخچه، و فعال/غیرفعال‌سازی پیام خودکار احوال‌پرسی.
- 🛡 **پنل مدیریت پیشرفته (`/admin`):** بررسی گزارش‌های آماری، وضعیت سلامت ۴ کلید، تغییر آنلاین مدل Gemini (`gemini-2.5-flash`، `gemini-2.0-flash`، `gemini-1.5-flash`)، مسدودسازی کاربران.

---

## 📁 ساختار فایل‌های پروژه

```text
bobip_bot/
├── main.py                     # نقطه ورود و راه‌اندازی ربات و زمان‌بندی
├── config.py                   # تنظیمات محیطی و اعتبارسنجی با Pydantic
├── database.py                 # پایگاه داده ناهمگام SQLite با aiosqlite
├── requirements.txt            # کتابخانه‌ها و نسخه‌های پایدار
├── .env.example                # قالب متغیرهای محیطی
├── .gitignore                  # محافظت از کلیدها و دیتابیس
├── README.md                   # راهنمای کامل نصب و اجرا
├── prompts/
│   └── personality.txt         # پرامپت هسته شخصیت فارسی محاوره‌ای
├── handlers/                   # مسیریاب‌ها و هندلرهای تلگرام
│   ├── start.py                # دستور /start، قوانین و سهمیه
│   ├── chat.py                 # گفتگوی متنی با Gemini و ثبت اتمیک
│   ├── premium.py              # ثبت و اطلاع‌رسانی درخواست پریمیوم
│   ├── settings.py             # مدیریت حافظه، پیام خودکار و پاک‌سازی
│   └── admin.py                # پنل مدیریت، آمار، کلیدها و تایید پریمیوم
├── services/                   # لایه سرویس‌ها و منطق محاسباتی
│   ├── key_manager.py          # مدیریت و چرخش نوبتی ۴ کلید
│   ├── gemini_service.py       # اتصال به Gemini و ساخت پرامپت ترکیبی
│   ├── memory_service.py       # مدیریت حافظه کوتاه‌مدت و بلندمدت
│   ├── quota_service.py        # شمارش اتمیک سهمیه بر مبنای افق تهران
│   ├── subscription_service.py # مدیریت اشتراک‌ها و انقضای خودکار
│   └── auto_message_service.py # زمان‌بندی پیام‌های خودکار احوال‌پرسی
├── keyboards/                  # کیبوردهای فارسی کاربر و ادمین
│   ├── user.py                 # منوی اصلی و دکمه‌های تعاملی کاربر
│   └── admin.py                # دکمه‌های شیشه‌ای پنل ادمین
└── tests/
    └── test_bot_core.py        # تست‌های خودکار برای هر ۱۵ سناریو اصلی
```

---

## 🛠️ راهنمای گام‌به‌گام راه‌اندازی (مبتدی تا پیشرفته)

### ۱. پیش‌نیازها
- پایتون نسخه **3.11 یا بالاتر**
- یک توکن ربات از [BotFather@](https://t.me/BotFather) در تلگرام
- یک تا چهار کلید رایگان API از [Google AI Studio](https://aistudio.google.com/)
- شناسه عددی تلگرام خودتان (برای دسترسی ادمین از طریق ربات [userinfobot@](https://t.me/userinfobot))

### ۲. نصب وابستگی‌ها

در ترمینال (Windows PowerShell یا Linux Bash):

```bash
# رفتن به پوشه پروژه
cd bobip_bot

# ساخت محیط مجازی (توصیه می‌شود)
python -m venv venv

# فعال‌سازی محیط مجازی در ویندوز:
.\venv\Scripts\activate

# یا در لینوکس / مک:
source venv/bin/activate

# نصب پکیج‌ها
pip install -r requirements.txt
```

### ۳. تنظیم فایل متغیرهای محیطی (`.env`)

یک کپی از فایل `.env.example` بسازید و نام آن را به `.env` تغییر دهید:

```bash
# در ویندوز (PowerShell)
Copy-Item .env.example .env

# یا در لینوکس
cp .env.example .env
```

سپس فایل `.env` را با یک ادیتور باز کرده و اطلاعات را وارد کنید:

```dotenv
# توکن ربات تلگرام دریافتی از @BotFather
BOT_TOKEN=1234567890:ABCdefGhIJKlmNoPQRstuVWXyz

# شناسه عددی ادمین‌ها (با کاما جدا شود)
ADMIN_IDS=123456789,987654321

# کلیدهای Gemini (حداقل یک کلید تا حداکثر ۴ کلید)
GEMINI_API_KEY_1=AIzaSyD...
GEMINI_API_KEY_2=AIzaSyE...
GEMINI_API_KEY_3=
GEMINI_API_KEY_4=

# مدل فعال Gemini (پیش‌فرض: gemini-2.5-flash)
GEMINI_MODEL=gemini-2.5-flash

# مسیر فایل دیتابیس
DATABASE_PATH=bot.db

# منطقه زمانی
TIMEZONE=Asia/Tehran
```

---

## 🧪 اجرای تست‌های خودکار

برای اطمینان از عملکرد صحیح تمامی بخش‌ها (بدون نیاز به توکن تلگرام یا کسر اعتبار Gemini):

```bash
python -m pytest -v tests/test_bot_core.py
```

نتیجه مورد انتظار: **۱۰ تست با موفقیت پاس می‌شوند (`10 passed`)** و تمامی موارد زیر را تایید می‌کنند:
1. پذیرش قوانین و ثبت کاربر در دیتابیس
2. حفظ تاریخچه مکالمه در حافظه کوتاه‌مدت
3. ثبت، بازیابی و حذف انتخابی حافظه بلندمدت
4. محدودیت ۱۰ پیام برای کاربر عادی و جلوگیری از ارسال پس از اتمام
5. افزایش سهمیه به ۱۰۰ پیام پس از تایید پریمیوم
6. فرایند رد درخواست پریمیوم توسط ادمین
7. چرخش ۴ کلید و ایزوله‌سازی کلیدهای نامعتبر و خنک‌شدن ۴۲۹
8. امنیت دستورات پنل ادمین
9. فیلتر پیام‌های خودکار (فقط برای کاربرانی که فعال کرده‌اند)
10. مونتاژ پرامپت شخصیت دخترانه فارسی و دستورات امنیتی

---

## 🚀 اجرای ربات

### اجرا در ویندوز:
```powershell
python main.py
```

### اجرای پایدار در سرور لینوکس (Background با Systemd):

یک فایل سرویس در مسیر `/etc/systemd/system/bobip.service` بسازید:

```ini
[Unit]
Description=Bobip Telegram AI Bot
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/path/to/bobip_bot
ExecStart=/path/to/bobip_bot/venv/bin/python main.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

فعال‌سازی سرویس:
```bash
sudo systemctl daemon-reload
sudo systemctl enable bobip
sudo systemctl start bobip
sudo systemctl status bobip
```

یا اجرای سریع در پس‌زمینه با `nohup`:
```bash
nohup python main.py > bot.log 2>&1 &
```

---

## 📖 راهنمای دستورات و استفاده

- **`/start`**: آغاز گفتگو، نمایش و پذیرش قوانین حریم خصوصی.
- **`💬 شروع گفتگو`**: شروع مکالمه مستقیم با بوبیپ.
- **`📊 سهمیه امروز`**: نمایش مصرف امروز، سهمیه کل و باقیمانده پیام‌ها بر اساس ساعت تهران.
- **`💎 وضعیت پریمیوم`**: مشاهده وضعیت اکانت و ارسال درخواست ارتقای ۳۰ روزه به ادمین.
- **`⚙️ تنظیمات`**:
  - فعال/غیرفعال‌سازی احوال‌پرسی خودکار
  - پاک‌سازی تاریخچه چت جاری
  - مشاهده و مدیریت حافظه بلندمدت
- **`🧠 حافظه من`**: مشاهده تمامی اطلاعاتی که بوبیپ از علایق و شخصیت شما به یاد دارد با دکمه حذف جداگانه برای هر مورد.
- **`/admin`**: پنل اختصاصی مدیران (فقط برای شناسه‌های داخل `ADMIN_IDS`):
  - 📊 آمار کلی (کاربران، فعال‌ها، پریمیوم‌ها، کل پیام‌ها)
  - 🔄 سلامت و تایم‌اوت ۴ کلید API
  - 🤖 تعویض آنلاین مدل هوش مصنوعی
  - 💎 تایید/رد یک‌کلیکی درخواست‌های ارتقا
- **`/block <user_id>`** و **`/unblock <user_id>`**: مدیریت دسترسی کاربران.

---

## 🤝 همکاری و ارتباط

برای گزارش مشکل، پیشنهاد بهبود، ویرایش یا همکاری در این پروژه می‌توانید از طریق تلگرام در ارتباط باشید:

- تلگرام: [@Its_invincible1](https://t.me/Its_invincible1)

## 📄 لایسنس

این پروژه تحت لایسنس [MIT](LICENSE) منتشر شده است — Copyright (c) 2026 alij.
