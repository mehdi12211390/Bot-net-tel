import os, json

SETTINGS_FILE = "settings.json"

DEFAULT_CFG = {
    "BOT_TOKEN": "",
    "ADMINS": [],
    "CARD_NUMBER": "تنظیم نشده",
    "CARD_HOLDER": "تنظیم نشده",
    "CARD_ACTIVE": True,
    "SUPPORT_ID": "@Support",
    "SUPPORT_MODE": "ticket",
    "SUPPORT_ACTIVE": True,
    "SUPPORT_WELCOME_TEXT": "☎️ <b>پشتیبانی</b>\n\nپاسخ بیشتر پرسش‌ها را می‌توانید در بخش «سوالات متداول» پیدا کنید.\nاگر پاسخ سوال خود را نیافتید، از دکمه‌ی «ثبت تیکت» برای من پیام بگذارید.",
    "TICKET_PROMPT_TEXT": "🎫 <b>ثبت تیکت</b>\n\n📝 پیام خود را بنویسید تا مستقیماً برای مدیریت ارسال شود.\nمی‌توانید پیام متنی، عکس، ویدیو، فایل یا ویس ارسال کنید.",
    "START_TEXT": "سلام و درود {name} عزیز 👋\nشما می‌توانید با خرید پنل خود یک نمایندگی فروش اختصاصی داشته باشید 🎭🎉\n\nهمین الان اشتراکتون رو با کف قیمت خریداری کنید",
    "HELP_TEXT": "🧩 <b>راهنمای استفاده از ربات:</b>\n\n1. ابتدا از بخش «💸 شارژ حساب» کیف پول خود را شارژ کنید.\n2. وارد بخش «🛍 خرید پنل نمایندگی» شوید و پلن دلخواه را انتخاب کنید.\n3. نام کاربری دلخواه خود را وارد کرده و آنی پنل اختصاصی را تحویل بگیرید.",
    "BUY_TEXT": "🛍 <b>لیست پلن‌های نمایندگی:</b>\nجهت مشاهده جزئیات و خرید روی پلن کلیک کنید:",
    "TARIFF_TEXT": "💰 <b>لیست تعرفه‌ها و مشخصات پنل‌های نمایندگی:</b>",
    "CHANNEL_ID": "",
    "LOG_CHANNEL_ID": "",
    "REF_BONUS": 5000,
    "TEST_ENABLED": True,
    "TEST_PANEL_ID": 0,
    "TEST_HOURS": 24,
    "TEST_VOLUME_GB": 1,
    "EXTRA_GB_PRICE": 1500,
    "EXTRA_GB_MIN": 50,
    "CAT_VOL_NAME": "📊 پنل‌های حجمی",
    "CAT_UNL_NAME": "♾ پنل‌های نامحدود یوزری",
    "AUTH_PHONE_REQUIRED": False,
    "BTN_BUY": "🛍 خرید پنل نمایندگی",
    "BTN_MANAGE": "📊 مدیریت پنل",
    "BTN_CHARGE": "💸 شارژ حساب",
    "BTN_TARIFF": "💰 تعرفه ها",
    "BTN_SUPPORT": "☎️ پشتیبانی",
    "BTN_PROFILE": "👤 حساب کاربری",
    "BTN_HELP": "🧩 راهنما",
    "BTN_REF": "👥 زیرمجموعه‌گیری",
    "BTN_TEST": "🧪 دریافت تست"
}

def load_or_setup_config():
    if os.path.exists(SETTINGS_FILE):
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            cur = json.load(f)
        updated = False
        for k, v in DEFAULT_CFG.items():
            if k not in cur:
                cur[k] = v
                updated = True
        if updated:
            save_cfg(cur)
        return cur

    print("\n=========================================")
    print("⚙️  راه‌اندازی ربات فروش پنل")
    print("=========================================")

    while True:
        bot_token = input("1. توکن ربات (Bot Token) را وارد کنید: ").strip()
        if ":" in bot_token and len(bot_token) > 20:
            break
        print("❌ توکن نامعتبر است! دوباره وارد کنید.")

    while True:
        admin_input = input("2. آیدی عددی ادمین (یا چند آیدی با کاما ،) را وارد کنید: ").strip()
        try:
            admins = [int(x.strip()) for x in admin_input.split(",") if x.strip()]
            if admins:
                break
        except ValueError:
            pass
        print("❌ لطفاً فقط عدد وارد کنید (مثال: 123456789).")

    data = dict(DEFAULT_CFG)
    data["BOT_TOKEN"] = bot_token
    data["ADMINS"] = admins
    save_cfg(data)
    print("\n✅ تنظیمات ذخیره شد! در حال اجرای ربات...\n")
    return data

def get_cfg():
    with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_cfg(new_data):
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(new_data, f, ensure_ascii=False, indent=4)

_cfg = load_or_setup_config()
BOT_TOKEN = _cfg["BOT_TOKEN"]
