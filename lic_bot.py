import random, sms_auto
from aiohttp import web
from aiogram.client.session.middlewares.base import BaseRequestMiddleware
import aiohttp
import base64
import glob
from aiogram.types import FSInputFile
import shutil
import zipfile
import os, json, time, base64, asyncio, sqlite3, shutil, zipfile, subprocess
from datetime import datetime
from aiogram import Bot, Dispatcher, F
from aiogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove, FSInputFile
)
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.client.default import DefaultBotProperties
from cryptography.hazmat.primitives import serialization

BOT_TOKEN = "9260589493:AAH_tT9gUJHK5c3k3Lp9g_jg_qZii9nptQY"
ADMIN_ID = 8551019905
PRIV_KEY_PATH = "/root/lic_private.pem"
DB_PATH = "/root/license_manager_bot/licenses_master.db"
BACKUP_JSON_PATH = "/root/license_manager_bot/licenses_backup.json"
FULL_ZIP_PATH = "/root/license_manager_bot/FULL_SERVER_BACKUP.zip"
MAIN_SHOP_DIR = "/root/panel_shop_bot"
HOSTED_ROOT = "/root/hosted_bots"
INSTALL_CMD = "bash <(curl -Ls https://raw.githubusercontent.com/mehdi12211390/Bot-net-tel/main/install.sh)"

os.makedirs(HOSTED_ROOT, exist_ok=True)

import socket
from aiogram.client.session.aiohttp import AiohttpSession
class IPv4Session(AiohttpSession):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._connector_init["family"] = socket.AF_INET

bot = Bot(token=BOT_TOKEN, session=IPv4Session(), default=DefaultBotProperties(parse_mode="HTML"))
dp = Dispatcher()

class BotFSM(StatesGroup):
    user_change_token = State()
    user_restore_db = State()
    # شارژ کیف پول
    wallet_enter_amount = State()
    wallet_wait_receipt = State()
    # خرید از کیف پول و راه‌اندازی
    buy_choose_type = State()
    buy_choose_plan = State()
    setup_bot_input = State()
    setup_admin_input = State()
    # پشتیبانی
    ticket_input = State()
    admin_reply_ticket = State()
    # مدیریت ادمین
    admin_set_card_num = State()
    admin_set_card_name = State()
    admin_set_min_deposit = State()
    admin_set_support = State()
    admin_edit_plan_self = State()
    admin_edit_plan_host = State()
    admin_add_plan_title = State()
    admin_add_plan_days = State()
    admin_add_plan_self = State()
    admin_add_plan_host = State()
    admin_add_balance_uid = State()
    admin_add_balance_amt = State()
    # صدور دستی و جستجو
    step_bot_user = State()
    step_days = State()
    step_admin_user = State()
    step_price = State()
    step_note = State()
    waiting_search = State()
    waiting_backup_file = State()

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""CREATE TABLE IF NOT EXISTS settings (
        k TEXT PRIMARY KEY,
        v TEXT DEFAULT ''
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        username TEXT DEFAULT '',
        full_name TEXT DEFAULT '',
        balance INTEGER DEFAULT 0,
        joined_at INTEGER DEFAULT 0
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS deposits (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER DEFAULT 0,
        username TEXT DEFAULT '',
        amount INTEGER DEFAULT 0,
        receipt_file_id TEXT DEFAULT '',
        status TEXT DEFAULT 'pending',
        created_at INTEGER DEFAULT 0
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS plans (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT DEFAULT '',
        days INTEGER DEFAULT 30,
        price_self INTEGER DEFAULT 0,
        price_host INTEGER DEFAULT 0
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        buyer_id INTEGER DEFAULT 0,
        buyer_username TEXT DEFAULT '',
        order_type TEXT DEFAULT 'self',
        plan_id INTEGER DEFAULT 0,
        days INTEGER DEFAULT 30,
        amount INTEGER DEFAULT 0,
        bot_input TEXT DEFAULT '',
        bot_id INTEGER DEFAULT 0,
        bot_username TEXT DEFAULT '',
        target_admin_id INTEGER DEFAULT 0,
        status TEXT DEFAULT 'completed',
        created_at INTEGER DEFAULT 0
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS issued_licenses_v3 (
        bot_username TEXT PRIMARY KEY,
        admin_username TEXT DEFAULT '',
        buyer_id INTEGER DEFAULT 0,
        days INTEGER DEFAULT 30,
        price_toman TEXT DEFAULT '',
        note TEXT DEFAULT '',
        created_at INTEGER DEFAULT 0,
        expires_at INTEGER DEFAULT 0,
        license_key TEXT DEFAULT ''
    )""")
    try:
        conn.execute("ALTER TABLE issued_licenses_v3 ADD COLUMN buyer_id INTEGER DEFAULT 0")
    except Exception:
        pass
    conn.execute("""CREATE TABLE IF NOT EXISTS hosted_bots (
        bot_id INTEGER PRIMARY KEY,
        bot_username TEXT DEFAULT '',
        bot_token TEXT DEFAULT '',
        admin_id INTEGER DEFAULT 0,
        service_name TEXT DEFAULT '',
        dir_path TEXT DEFAULT '',
        created_at INTEGER DEFAULT 0
    )""")
    conn.execute("INSERT OR IGNORE INTO settings (k, v) VALUES ('card_number', '6037000000000000')")
    conn.execute("INSERT OR IGNORE INTO settings (k, v) VALUES ('card_holder', 'نام دارنده کارت تنظیم نشده')")
    conn.execute("INSERT OR IGNORE INTO settings (k, v) VALUES ('min_deposit', '100000')")
    conn.execute("INSERT OR IGNORE INTO settings (k, v) VALUES ('support_username', '@raybod_vpn_Support')")

    cnt = conn.execute("SELECT COUNT(*) FROM plans").fetchone()[0]
    if cnt == 0:
        conn.execute("INSERT INTO plans (title, days, price_self, price_host) VALUES ('اشتراک ۱ ماهه (۳۰ روز)', 30, 150000, 250000)")
        conn.execute("INSERT INTO plans (title, days, price_self, price_host) VALUES ('اشتراک ۲ ماهه (۶۰ روز)', 60, 280000, 450000)")
        conn.execute("INSERT INTO plans (title, days, price_self, price_host) VALUES ('اشتراک ۳ ماهه (۹۰ روز)', 90, 400000, 650000)")
    conn.commit()
    conn.close()

def get_setting(key: str, default: str = "") -> str:
    init_db()
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute("SELECT v FROM settings WHERE k = ?", (key,)).fetchone()
    conn.close()
    return row[0] if row else default

def set_setting(key: str, val: str):
    init_db()
    conn = sqlite3.connect(DB_PATH)
    conn.execute("INSERT OR REPLACE INTO settings (k, v) VALUES (?, ?)", (key, val))
    conn.commit()
    conn.close()

def ensure_user(user) -> int:
    init_db()
    conn = sqlite3.connect(DB_PATH)
    uname = f"@{user.username}" if user.username else ""
    conn.execute(
        "INSERT OR IGNORE INTO users (user_id, username, full_name, balance, joined_at) VALUES (?, ?, ?, 0, ?)",
        (user.id, uname, user.full_name or "", int(time.time()))
    )
    conn.execute("UPDATE users SET username = ?, full_name = ? WHERE user_id = ?", (uname, user.full_name or "", user.id))
    bal = conn.execute("SELECT balance FROM users WHERE user_id = ?", (user.id,)).fetchone()[0]
    conn.commit()
    conn.close()
    return bal

def get_balance(user_id: int) -> int:
    init_db()
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute("SELECT balance FROM users WHERE user_id = ?", (user_id,)).fetchone()
    conn.close()
    return row[0] if row else 0

def change_balance(user_id: int, delta: int) -> int:
    init_db()
    conn = sqlite3.connect(DB_PATH)
    conn.execute("INSERT OR IGNORE INTO users (user_id, balance, joined_at) VALUES (?, 0, ?)", (user_id, int(time.time())))
    conn.execute("UPDATE users SET balance = MAX(0, balance + ?) WHERE user_id = ?", (delta, user_id))
    new_bal = conn.execute("SELECT balance FROM users WHERE user_id = ?", (user_id,)).fetchone()[0]
    conn.commit()
    conn.close()
    return new_bal

def sign_license(bot_id: str, bot_username: str, buyer_id: int, days: int, expires_override=None):
    if not os.path.exists(PRIV_KEY_PATH):
        raise FileNotFoundError("فایل کلید خصوصی /root/lic_private.pem روی سرور یافت نشد!")
    with open(PRIV_KEY_PATH, "rb") as f:
        priv = serialization.load_pem_private_key(f.read(), password=None)
    clean_u = bot_username.strip().lstrip("@").lower()
    exp_ts = int(time.time()) + (days * 86400)
    payload = json.dumps({"bot_username": clean_u, "exp": (int(expires_override) if expires_override else exp_ts)}, separators=(",", ":")).encode()
    sig = priv.sign(payload)
    token = "LIC-" + base64.urlsafe_b64encode(payload + b"." + sig).decode()
    return token, exp_ts

def format_remaining_time(expires_at: int):
    now = int(time.time())
    diff = expires_at - now
    if diff > 0:
        days = diff // 86400
        hours = (diff % 86400) // 3600
        return f"🟢 فعال ({days} روز و {hours} ساعت مانده)"
    else:
        over_days = abs(diff) // 86400
        return f"🔴 منقضی شده ({over_days} روز پیش)"

def deploy_bot_instance(bot_id: int, bot_username: str, bot_token: str, admin_id: int, lic_token: str):
    bot_dir = os.path.join(HOSTED_ROOT, f"bot_{bot_id}")
    os.makedirs(bot_dir, exist_ok=True)
    if os.path.exists(MAIN_SHOP_DIR):
        for fn in os.listdir(MAIN_SHOP_DIR):
            src = os.path.join(MAIN_SHOP_DIR, fn)
            dst = os.path.join(bot_dir, fn)
            if fn in ("__pycache__", ".git") or fn.endswith((".db", ".sqlite", ".sqlite3", ".lic", "licenses_backup.json")):
                continue
            if os.path.isfile(src):
                shutil.copy2(src, dst)
            elif os.path.isdir(src):
                if os.path.exists(dst):
                    shutil.rmtree(dst)
                shutil.copytree(src, dst)

    set_path = os.path.join(bot_dir, "settings.json")
    with open(set_path, "w", encoding="utf-8") as sf:
        json.dump({"BOT_TOKEN": bot_token, "ADMINS": [int(admin_id)]}, sf, ensure_ascii=False, indent=2)
    cfg_path = os.path.join(bot_dir, "config.json")
    cfg = {}
    if os.path.exists(cfg_path):
        try:
            cfg = json.load(open(cfg_path, encoding="utf-8"))
        except Exception:
            cfg = {}
    cfg["BOT_TOKEN"] = bot_token
    cfg["TOKEN"] = bot_token
    cfg["ADMINS"] = [int(admin_id)]
    cfg["ADMIN_ID"] = int(admin_id)
    with open(cfg_path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)

    with open(os.path.join(bot_dir, ".bot_license"), "w", encoding="utf-8") as f:
        f.write(lic_token.strip())

    svc_name = f"hosted_bot_{bot_id}"
    svc_file = f"/etc/systemd/system/{svc_name}.service"
    py_exec = "/root/panel_shop_bot/venv/bin/python3" if os.path.exists("/root/panel_shop_bot/venv/bin/python3") else "/usr/bin/python3"
    svc_content = f"""[Unit]
Description=Hosted Shop Bot {bot_username} ({bot_id})
After=network.target

[Service]
Type=simple
WorkingDirectory={bot_dir}
ExecStart={py_exec} {bot_dir}/bot.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
"""
    with open(svc_file, "w", encoding="utf-8") as f:
        f.write(svc_content)

    subprocess.run(["systemctl", "daemon-reload"], check=False)
    subprocess.run(["systemctl", "enable", "--now", svc_name], check=False)
    return svc_name, bot_dir

def create_full_server_backup():
    init_db()
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT bot_username, admin_username, buyer_id, days, price_toman, note, created_at, expires_at, license_key FROM issued_licenses_v3"
    ).fetchall()
    hosted = conn.execute(
        "SELECT bot_id, bot_username, bot_token, admin_id, service_name, dir_path, created_at FROM hosted_bots"
    ).fetchall()
    conn.close()

    items = [{
        "bot_username": r[0] or "", "admin_username": r[1] or "", "buyer_id": r[2] or 0,
        "days": r[3] or 30, "price_toman": r[4] or "", "note": r[5] or "",
        "created_at": r[6] or 0, "expires_at": r[7] or 0, "license_key": r[8] or ""
    } for r in rows]
    hosted_items = [{
        "bot_id": h[0], "bot_username": h[1], "bot_token": h[2],
        "admin_id": h[3], "service_name": h[4], "dir_path": h[5], "created_at": h[6]
    } for h in hosted]

    data = {"backup_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "licenses": items, "hosted_bots": hosted_items}
    with open(BACKUP_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    db_count = 0
    with zipfile.ZipFile(FULL_ZIP_PATH, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(BACKUP_JSON_PATH, "licenses_backup.json")
        zf.write(DB_PATH, "licenses_master.db")
        if os.path.exists(MAIN_SHOP_DIR):
            for fn in os.listdir(MAIN_SHOP_DIR):
                if fn.endswith((".db", ".sqlite", ".sqlite3", ".json", ".lic", ".env")):
                    fp = os.path.join(MAIN_SHOP_DIR, fn)
                    if os.path.isfile(fp):
                        zf.write(fp, f"main_shop_bot/{fn}")
                        if fn.endswith((".db", ".sqlite", ".sqlite3")):
                            db_count += 1
        if os.path.exists(HOSTED_ROOT):
            for folder in os.listdir(HOSTED_ROOT):
                f_dir = os.path.join(HOSTED_ROOT, folder)
                if os.path.isdir(f_dir):
                    for fn in os.listdir(f_dir):
                        if fn.endswith((".db", ".sqlite", ".sqlite3", ".json", ".lic", ".env")):
                            fp = os.path.join(f_dir, fn)
                            if os.path.isfile(fp):
                                zf.write(fp, f"hosted_bots/{folder}/{fn}")
                                if fn.endswith((".db", ".sqlite", ".sqlite3")):
                                    db_count += 1

    return FULL_ZIP_PATH, len(items), len(hosted_items), db_count

# --- کیبورد پایین صفحه (فقط ۲ دکمه بازگشت، مخفی در صفحه اصلی) ---
def bottom_reply_kb():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🔙 بازگشت به منوی قبل"), KeyboardButton(text="🏠 بازگشت به منوی اصلی")]
        ],
        resize_keyboard=True
    )

async def send_clean_home(chat_id: int, user_id: int, user_obj=None):
    bal = ensure_user(user_obj) if user_obj else get_balance(user_id)
    text = (
        f"👋 <b>سلام و درود! به ربات پنل‌ساز و مدیریت لایسنس خوش آمدید</b>\n\n"
        f"💰 <b>موجودی کیف پول شما:</b> <code>{bal:,}</code> تومان\n"
        f"➖ ➖ ➖ ➖ ➖ ➖ ➖\n"
        f"• <b>سرور دارم:</b> دریافت کد لایسنس و نصب روی سرور شخصی.\n"
        f"• <b>سرور ندارم:</b> راه‌اندازی کامل ربات توسط ما بدون نیاز به سرور."
    )
    await bot.send_message(chat_id, text, reply_markup=user_main_kb(user_id))

async def clean_replace(call: CallbackQuery, text: str, reply_markup=None):
    try:
        await call.message.edit_text(text, reply_markup=reply_markup)
    except Exception:
        try:
            await call.message.delete()
        except Exception:
            pass
        await call.message.answer(text, reply_markup=reply_markup)
    try:
        await call.answer()
    except Exception:
        pass

# --- کیبوردهای منوی اصلی و پنل ادمین ---
def user_main_kb(user_id: int):
    rows = [
        [
            InlineKeyboardButton(text="🛒 خرید لایسنس / ربات", callback_data="user_buy_start"),
            InlineKeyboardButton(text="🤖 ربات‌های من", callback_data="user_my_bots"),
        ],
        [
            InlineKeyboardButton(text="🧪 دریافت ربات تست (۱ روزه)", callback_data="user_get_trial"),
            InlineKeyboardButton(text="📚 آموزش نصب و راه‌اندازی", callback_data="user_install_guide"),
        ],
        [
            InlineKeyboardButton(text="💰 شارژ حساب (کیف پول)", callback_data="wallet_charge"),
            InlineKeyboardButton(text="🏷 تعرفه‌ها", callback_data="user_tariffs"),
        ],
        [
            InlineKeyboardButton(text="👤 حساب کاربری", callback_data="user_profile"),
            InlineKeyboardButton(text="🎧 پشتیبانی", callback_data="user_support"),
        ],
    ]
    if user_id == ADMIN_ID:
        rows.append([InlineKeyboardButton(text="⚙️ مدیریت ربات (پنل ادمین)", callback_data="admin_panel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def admin_panel_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="💰 تعرفه‌ها (۱، ۲ و ۳ ماهه)", callback_data="adm_manage_plans"),
            InlineKeyboardButton(text="📉 حداقل مبلغ شارژ", callback_data="adm_set_min_dep")
        ],
        [
            InlineKeyboardButton(text="💳 شماره کارت و نام دارنده", callback_data="adm_card_menu"),
            InlineKeyboardButton(text="💵 افزایش/کسر موجودی کاربر", callback_data="adm_edit_balance")
        ],
        [
            InlineKeyboardButton(text="🎧 آیدی پشتیبانی", callback_data="adm_set_support"),
            InlineKeyboardButton(text="➕ صدور دستی لایسنس", callback_data="new_lic")
        ],
        [
            InlineKeyboardButton(text="🤖 ربات‌های فعال سرور", callback_data="manage_hosted"),
            InlineKeyboardButton(text="🎨 رنگ دکمه‌های ربات", callback_data="adm_btn_color"),
            InlineKeyboardButton(text="🔍 جستجوی کاربر", callback_data="search_user")
        ],
        [
            InlineKeyboardButton(text="📋 لیست لایسنس‌ها", callback_data="list_lics"),
            InlineKeyboardButton(text="🗄 بکاپ کل دیتابیس‌ها", callback_data="get_backup")
        ],
        [InlineKeyboardButton(text="📥 بازیابی کل سرور", callback_data="restore_backup_btn")]
    ])

def progress_bar_str(percent: int):
    filled = percent // 10
    empty = 10 - filled
    return f"<code>[{'▓' * filled}{'░' * empty}] {percent}%</code>"

# --- هندلرهای منوی اصلی ---
@dp.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await send_clean_home(message.chat.id, message.from_user.id, message.from_user)

@dp.message(F.text == "🏠 بازگشت به منوی اصلی")
async def reply_btn_home(message: Message, state: FSMContext):
    await state.clear()
    try:
        await message.delete()
    except Exception:
        pass
    await send_clean_home(message.chat.id, message.from_user.id, message.from_user)

@dp.message(F.text == "🔙 بازگشت به منوی قبل")
async def reply_btn_back(message: Message, state: FSMContext):
    await state.clear()
    try:
        await message.delete()
    except Exception:
        pass
    await send_clean_home(message.chat.id, message.from_user.id, message.from_user)

@dp.callback_query(F.data == "back_home")
async def cb_back_home(call: CallbackQuery, state: FSMContext):
    await state.clear()
    try:
        await call.message.delete()
    except Exception:
        pass
    await send_clean_home(call.message.chat.id, call.from_user.id, call.from_user)
    await call.answer()

# --- حساب کاربری و تعرفه‌ها ---
@dp.callback_query(F.data == "user_profile")
async def cb_user_profile(call: CallbackQuery):
    bal = ensure_user(call.from_user)
    init_db()
    conn = sqlite3.connect(DB_PATH)
    cnt = conn.execute("SELECT COUNT(*) FROM issued_licenses_v3 WHERE buyer_id = ?", (call.from_user.id,)).fetchone()[0]
    conn.close()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💸 افزایش موجودی کیف پول", callback_data="wallet_charge")],
        [InlineKeyboardButton(text="🏠 بازگشت به منوی اصلی", callback_data="back_home")]
    ])
    await clean_replace(
        call,
        f"👤 <b>اطلاعات حساب کاربری شما</b>\n"
        f"➖ ➖ ➖ ➖ ➖ ➖ ➖\n"
        f"🆔 <b>آیدی عددی:</b> <code>{call.from_user.id}</code>\n"
        f"💰 <b>موجودی کیف پول:</b> <b>{bal:,} تومان</b>\n"
        f"🤖 <b>تعداد ربات‌ها / لایسنس‌ها:</b> <b>{cnt}</b> عدد",
        reply_markup=kb
    )

@dp.callback_query(F.data == "user_tariffs")
async def cb_user_tariffs(call: CallbackQuery):
    init_db()
    conn = sqlite3.connect(DB_PATH)
    plans = conn.execute("SELECT title, days, price_self, price_host FROM plans ORDER BY days ASC").fetchall()
    conn.close()
    lines = ["💰 <b>تعرفه پلن‌های ربات فروشگاهی:</b>\n"]
    for p in plans:
        lines.append(
            f"🔹 <b>{p[0]}</b> ({p[1]} روز اعتبار)\n"
            f"   🖥 سرور دارم (خرید فقط لایسنس): <b>{p[2]:,} تومان</b>\n"
            f"   ☁️ سرور ندارم (میزبانی کامل): <b>{p[3]:,} تومان</b>\n"
        )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🛍 خرید لایسنس / ربات", callback_data="user_buy_start")],
        [InlineKeyboardButton(text="🏠 بازگشت به منوی اصلی", callback_data="back_home")]
    ])
    await clean_replace(call, "\n".join(lines), reply_markup=kb)

# --- بخش شارژ کیف پول (دقیقاً مطابق اسکرین‌شات‌های ارسالی) ---
@dp.callback_query(F.data == "wallet_charge")
async def cb_wallet_charge(call: CallbackQuery, state: FSMContext):
    min_dep = int(get_setting("min_deposit", "100000"))
    await state.set_state(BotFSM.wallet_enter_amount)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ انصراف", callback_data="back_home")]
    ])
    await clean_replace(
        call,
        f"💰 <b>افزایش موجودی کیف پول</b>\n"
        f"➖ ➖ ➖ ➖ ➖ ➖ ➖\n"
        f"لطفاً مبلغی که می‌خواهید به کیف پول خود اضافه کنید را به تومان وارد کنید.\n"
        f"(حداقل مبلغ شارژ: <b>{min_dep:,} تومان</b>)\n\n"
        f"✏️ فقط عدد ارسال کنید، مثلاً: <code>{min_dep}</code>",
        reply_markup=kb
    )

@dp.message(BotFSM.wallet_enter_amount)
async def handle_wallet_amount(message: Message, state: FSMContext):
    txt = (message.text or "").strip().replace(",", "")
    min_dep = int(get_setting("min_deposit", "100000"))
    if not txt.isdigit():
        await message.answer(f"❌ لطفاً فقط عدد به تومان وارد کنید (مثلاً <code>{min_dep}</code>):")
        return
    amount = int(txt)
    if amount < min_dep:
        await message.answer(f"❌ حداقل مبلغ شارژ <b>{min_dep:,} تومان</b> است.")
        return

    await state.update_data(dep_amount=amount)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💳 کارت به کارت", callback_data="wallet_pay_c2c")],
        [InlineKeyboardButton(text="❌ انصراف", callback_data="back_home")]
    ])
    await message.answer(
        f"💵 <b>مبلغ انتخابی:</b> <b>{amount:,} تومان</b>\n\n"
        f"💳 روش پرداخت را انتخاب کنید:",
        reply_markup=kb
    )

@dp.callback_query(F.data == "wallet_pay_c2c")
def get_cf_pay_url(tx_id):
    import subprocess, re
    out = subprocess.getoutput("journalctl -u cf_sms -n 40 --no-pager")
    m = re.findall(r"https://[-a-zA-Z0-9.]+trycloudflare\\.com", out)
    return f"{m[-1]}/pay/{tx_id}" if m else ""

async def cb_wallet_pay_c2c(call: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    amount = data.get("dep_amount", 0)
    if amount <= 0:
        await call.answer("مبلغ نامعتبر است!", show_alert=True)
        return

    card_num = get_setting("card_number", "6037000000000000")
    card_holder = get_setting("card_holder", "تنظیم نشده")
    exact_amt = amount + random.randint(111, 909)
    rial_amount = exact_amt * 10
    conn_s = sqlite3.connect(DB_PATH)
    cur_s = conn_s.execute(
        "INSERT INTO deposits (user_id, username, amount, receipt_file_id, status, created_at) VALUES (?, ?, ?, ?, 'pending', ?)",
        (call.from_user.id, str(call.from_user.username or call.from_user.id), amount, f"AUTO_SMS:{exact_amt}", int(time.time()))
    )
    tx_id = cur_s.lastrowid
    conn_s.commit()
    conn_s.close()

    pay_url = get_cf_pay_url(tx_id)
    await state.clear()
    btns = []
    if pay_url:
        btns.append([InlineKeyboardButton(text="💳 ورود به صفحه پرداخت کارت‌به‌کارت", url=pay_url)])
    btns.append([
        InlineKeyboardButton(text="📋 کپی مبلغ (ریال)", callback_data=f"cp_rial:{rial_amount}"),
        InlineKeyboardButton(text="📋 کپی شماره کارت", callback_data="cp_card")
    ])
    btns.append([InlineKeyboardButton(text="🏠 بازگشت به منوی اصلی", callback_data="back_home")])
    kb = InlineKeyboardMarkup(inline_keyboard=btns)
    await clean_replace(
        call,
        f"💳 <b>فاکتور پرداخت کارت‌به‌کارت #{tx_id}</b>\n"
        f"➖ ➖ ➖ ➖ ➖\n"
        f"💰 <b>مبلغ دقیق واریز:</b> <code>{rial_amount:,}</code> ریال ({exact_amt:,} تومان)\n"
        f"⚠️ <i>مبلغ را دقیقاً به ریال و بدون گرد کردن واریز کنید.</i>\n\n"
        f"💳 <b>شماره کارت:</b> <code>{card_num}</code>\n"
        f"👤 <b>به نام:</b> {card_holder}\n\n"
        f"⚡ <b>تأیید کاملاً خودکار است؛ نیازی به ارسال رسید نیست.</b>",
        reply_markup=kb
    )

@dp.callback_query(F.data.startswith("cp_rial:"))
async def cb_copy_rial(call: CallbackQuery):
    rial = call.data.split(":", 1)[1]
    await call.answer(f"مبلغ به ریال: {rial}", show_alert=True)

@dp.callback_query(F.data == "cp_card")
async def cb_copy_card(call: CallbackQuery):
    card_num = get_setting("card_number", "6037000000000000")
    await call.answer(f"شماره کارت: {card_num}", show_alert=True)

@dp.message(BotFSM.wallet_wait_receipt, F.photo)
async def handle_wallet_receipt_photo(message: Message, state: FSMContext):
    photo_id = message.photo[-1].file_id
    data = await state.get_data()
    amount = data.get("dep_amount", 0)
    await state.clear()

    uid = message.from_user.id
    uname = f"@{message.from_user.username}" if message.from_user.username else f"ID:{uid}"
    init_db()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO deposits (user_id, username, amount, receipt_file_id, status, created_at) VALUES (?, ?, ?, ?, 'pending', ?)",
        (uid, uname, amount, photo_id, int(time.time()))
    )
    dep_id = cur.lastrowid
    conn.commit()
    conn.close()

    await message.answer(
        f"✅ <b>فیش شارژ کیف پول شما به مبلغ {amount:,} تومان ثبت شد!</b> (کد پیگیری: <code>#{dep_id}</code>)\n\n"
        "⏳ پس از تایید مدیریت، موجودی حساب شما شارژ شده و پیام تایید برایتان ارسال می‌شود."
    )
    await send_clean_home(message.chat.id, uid, message.from_user)

    adm_kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ تایید و شارژ کیف پول", callback_data=f"dep_ok:{dep_id}"),
            InlineKeyboardButton(text="❌ رد فیش", callback_data=f"dep_no:{dep_id}")
        ]
    ])
    await bot.send_photo(
        ADMIN_ID,
        photo=photo_id,
        caption=(
            f"💸 <b>درخواست شارژ کیف پول (#{dep_id})</b>\n"
            f"➖ ➖ ➖ ➖ ➖ ➖ ➖\n"
            f"👤 <b>کاربر:</b> {uname} (<code>{uid}</code>)\n"
            f"💰 <b>مبلغ واریزی:</b> <b>{amount:,} تومان</b>"
        ),
        reply_markup=adm_kb
    )

@dp.message(BotFSM.wallet_wait_receipt)
async def handle_wallet_receipt_invalid(message: Message):
    await message.answer("❌ لطفاً فقط <b>عکس رسید پرداخت</b> را ارسال کنید:")

@dp.callback_query(F.data.startswith("dep_ok:"))
async def cb_dep_approve(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return
    dep_id = int(call.data.split(":", 1)[1])
    init_db()
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute("SELECT user_id, amount, status FROM deposits WHERE id = ?", (dep_id,)).fetchone()
    if not row or row[2] != "pending":
        conn.close()
        await call.answer("این فیش قبلاً بررسی شده است!", show_alert=True)
        return
    conn.execute("UPDATE deposits SET status = 'approved' WHERE id = ?", (dep_id,))
    conn.commit()
    conn.close()

    new_bal = change_balance(row[0], row[1])
    await call.message.edit_caption(caption=call.message.caption + f"\n\n✅ <b>تایید شد و {row[1]:,} تومان به کیف پول اضافه شد.</b>")
    await call.answer("✅ کیف پول شارژ شد!")
    await bot.send_message(
        row[0],
        f"🎉 <b>شارژ کیف پول شما تایید شد!</b>\n\n"
        f"➕ مبلغ واریزی: <b>{row[1]:,} تومان</b>\n"
        f"💰 موجودی فعلی شما: <b>{new_bal:,} تومان</b>\n\n"
        f"همین الان می‌توانید از بخش «🛍 خرید لایسنس / ربات» سفارش خود را ثبت کنید!"
    )

@dp.callback_query(F.data.startswith("dep_no:"))
async def cb_dep_reject(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return
    dep_id = int(call.data.split(":", 1)[1])
    init_db()
    conn = sqlite3.connect(DB_PATH)
    row = conn.execute("SELECT user_id, status FROM deposits WHERE id = ?", (dep_id,)).fetchone()
    if not row or row[1] != "pending":
        conn.close()
        await call.answer("این فیش قبلاً بررسی شده است!", show_alert=True)
        return
    conn.execute("UPDATE deposits SET status = 'rejected' WHERE id = ?", (dep_id,))
    conn.commit()
    conn.close()
    await call.message.edit_caption(caption=call.message.caption + "\n\n❌ <b>فیش رد شد.</b>")
    await call.answer("❌ رد شد.")
    await bot.send_message(row[0], f"❌ متأسفانه فیش شارژ <b>#{dep_id}</b> توسط مدیریت رد شد.")

# --- فرآیند خرید از کیف پول (کسر موجودی -> دریافت توکن/یوزرنیم -> نوار پیشرفت درصدی) ---
@dp.callback_query(F.data == "user_buy_start")
async def cb_user_buy_start(call: CallbackQuery, state: FSMContext):
    await state.clear()
    await state.set_state(BotFSM.buy_choose_type)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🖥 سرور دارم (خرید فقط لایسنس)", callback_data="btype:self")],
        [InlineKeyboardButton(text="☁️ سرور ندارم (راه‌اندازی کامل ربات توسط ما بدون نیاز به سرور)", callback_data="btype:host")],
        [InlineKeyboardButton(text="🏠 بازگشت به منوی اصلی", callback_data="back_home")]
    ])
    await clean_replace(
        call,
        "🛒 <b>مرحله ۱: نوع سرویس را انتخاب کنید:</b>\n\n"
        "• <b>سرور دارم:</b> شما سرور لینوکس دارید و فقط کد لایسنس و فایل نصب را می‌خواهید.\n"
        "• <b>سرور ندارم:</b> نیازی به سرور ندارید؛ ربات به‌صورت کامل توسط ما راه‌اندازی و روشن می‌شود.",
        reply_markup=kb
    )

@dp.callback_query(F.data.startswith("btype:"))
async def cb_buy_choose_type(call: CallbackQuery, state: FSMContext):
    btype = call.data.split(":", 1)[1]
    await state.update_data(order_type=btype)
    init_db()
    conn = sqlite3.connect(DB_PATH)
    plans = conn.execute("SELECT id, title, days, price_self, price_host FROM plans ORDER BY days ASC").fetchall()
    conn.close()

    btns = []
    for p in plans:
        price = p[3] if btype == "self" else p[4]
        btns.append([InlineKeyboardButton(text=f"{p[1]} — {price:,} تومان", callback_data=f"bplan:{p[0]}")])
    btns.append([InlineKeyboardButton(text="🏠 بازگشت به منوی اصلی", callback_data="back_home")])

    bal = get_balance(call.from_user.id)
    title_mode = "سرور دارم (خرید فقط لایسنس)" if btype == "self" else "سرور ندارم (میزبانی کامل)"
    await state.set_state(BotFSM.buy_choose_plan)
    await clean_replace(
        call,
        f"📋 <b>مرحله ۲: پلن مورد نظر را انتخاب کنید ({title_mode}):</b>\n"
        f"💰 موجودی کیف پول شما: <b>{bal:,} تومان</b>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=btns)
    )

@dp.callback_query(F.data.startswith("bplan:"))
async def cb_buy_choose_plan(call: CallbackQuery, state: FSMContext):
    plan_id = int(call.data.split(":", 1)[1])
    data = await state.get_data()
    btype = data.get("order_type", "self")

    init_db()
    conn = sqlite3.connect(DB_PATH)
    p = conn.execute("SELECT title, days, price_self, price_host FROM plans WHERE id = ?", (plan_id,)).fetchone()
    conn.close()
    if not p:
        await call.answer("پلن یافت نشد!", show_alert=True)
        return

    amount = p[2] if btype == "self" else p[3]
    bal = get_balance(call.from_user.id)

    if bal < amount:
        need = amount - bal
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="💸 شارژ کیف پول", callback_data="wallet_charge")],
            [InlineKeyboardButton(text="🏠 بازگشت به منوی اصلی", callback_data="back_home")]
        ])
        await clean_replace(
            call,
            f"❌ <b>موجودی کیف پول شما کافی نیست!</b>\n"
            f"➖ ➖ ➖ ➖ ➖ ➖ ➖\n"
            f"💵 مبلغ این پلن: <b>{amount:,} تومان</b>\n"
            f"💰 موجودی فعلی شما: <b>{bal:,} تومان</b>\n"
            f"📉 مبلغ کسری: <b>{need:,} تومان</b>\n\n"
            f"لطفاً ابتدا کیف پول خود را شارژ کنید:",
            reply_markup=kb
        )
        return

    # کسر مبلغ از کیف پول و هدایت مستقیم به ساخت ربات
    new_bal = change_balance(call.from_user.id, -amount)
    await state.update_data(setup_type=btype, setup_days=p[1], setup_amount=amount, setup_plan_title=p[0])
    await state.set_state(BotFSM.setup_bot_input)

    if btype == "self":
        await clean_replace(
            call,
            f"✅ مبلغ <b>{amount:,} تومان</b> از کیف پول کسر شد (موجودی باقیمانده: {new_bal:,} تومان).\n\n"
            f"🤖 <b>حالا یوزرنیم ربات خود را بفرستید:</b>\n(مثال: <code>@MyShopBot</code>)"
        )
    else:
        await clean_replace(
            call,
            f"✅ مبلغ <b>{amount:,} تومان</b> از کیف پول کسر شد (موجودی باقیمانده: {new_bal:,} تومان).\n\n"
            f"🔑 <b>حالا توکن ربات خود را که از @BotFather گرفته‌اید بفرستید:</b>"
        )

@dp.message(BotFSM.setup_bot_input)
async def handle_setup_bot_input(message: Message, state: FSMContext):
    txt = (message.text or "").strip()
    data = await state.get_data()
    stype = data["setup_type"]
    days = data["setup_days"]
    amount = data["setup_amount"]

    if stype == "self":
        if not txt or " " in txt or txt.isdigit():
            await message.answer("❌ لطفاً یوزرنیم معتبر ربات را بفرستید (مثلاً <code>@MyShopBot</code>):")
            return
        if not txt.startswith("@"):
            txt = "@" + txt

        await state.clear()
        prog_msg = await message.answer(
            f"⚙️ <b>در حال ساخت و امضای دیجیتال لایسنس...</b>\n\n"
            f"• بررسی شناسه ربات: <b>انجام شد ✅</b>\n"
            f"• تولید کلید اختصاصی {days} روزه: <b>در حال انجام...</b>\n\n"
            f"{progress_bar_str(55)}"
        )
        await asyncio.sleep(1.2)

        try:
            lic_token, exp_ts = sign_license(txt, days)
            now_ts = int(time.time())
            buyer_id = message.from_user.id
            buyer_user = f"@{message.from_user.username}" if message.from_user.username else f"ID:{buyer_id}"

            init_db()
            conn = sqlite3.connect(DB_PATH)
            conn.execute(
                "INSERT OR REPLACE INTO issued_licenses_v3 (bot_username, admin_username, buyer_id, days, price_toman, note, created_at, expires_at, license_key) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (txt, buyer_user, buyer_id, days, f"{amount:,} تومان", "خرید از کیف پول (سرور شخصی)", now_ts, exp_ts, lic_token)
            )
            conn.commit()
            conn.close()

            exp_str = datetime.fromtimestamp(exp_ts).strftime("%Y/%m/%d %H:%M")
            await prog_msg.edit_text(
                f"✅ <b>ساخت لایسنس با موفقیت به پایان رسید!</b>\n"
                f"{progress_bar_str(100)}\n"
                f"➖ ➖ ➖ ➖ ➖ ➖ ➖\n"
                f"🤖 <b>ربات:</b> {txt}\n"
                f"📡 <b>وضعیت لایسنس:</b> 🟢 فعال و آماده نصب\n"
                f"⏳ <b>مدت اعتبار:</b> {days} روز (تا <code>{exp_str}</code>)\n\n"
                f"🔑 <b>کد لایسنس شما:</b>\n<code>{lic_token}</code>\n\n"
                f"📥 <b>دستور نصب روی سرور لینوکس:</b>\n<code>{INSTALL_CMD}</code>"
            )
            await bot.send_message(ADMIN_ID, f"✅ خرید جدید از کیف پول: لایسنس {days} روزه برای <b>{txt}</b> ({amount:,} تومان)")
            await send_clean_home(message.chat.id, buyer_id, message.from_user)
        except Exception as e:
            change_balance(message.from_user.id, amount)
            await prog_msg.edit_text(f"❌ خطا در ساخت لایسنس (مبلغ به کیف پول برگشت خورد): <code>{e}</code>")
    else:
        if ":" not in txt:
            await message.answer("❌ فرمت توکن اشتباه است! توکن معتبر از @BotFather بفرستید:")
            return
        try:
            tmp_bot = Bot(token=txt)
            me = await tmp_bot.get_me()
            await tmp_bot.session.close()
            b_user = f"@{me.username}" if me.username else f"bot_{me.id}"
            await state.update_data(setup_token=txt, setup_bot_id=me.id, setup_bot_user=b_user)
            await state.set_state(BotFSM.setup_admin_input)
            await message.answer(
                f"✅ ربات <b>{b_user}</b> (<code>{me.id}</code>) شناسایی شد!\n\n"
                f"👤 حالا <b>آیدی عددی مدیر اصلی ربات</b> را بفرستید:\n"
                f"(آیدی عددی اکانت خودتان: <code>{message.from_user.id}</code>)"
            )
        except Exception:
            await message.answer("❌ توکن ارسالی نامعتبر است یا به تلگرام متصل نشد! توکن صحیح را بفرستید:")

@dp.message(BotFSM.setup_admin_input)
async def handle_setup_admin_input(message: Message, state: FSMContext):
    txt = (message.text or "").strip()
    if not txt.isdigit():
        await message.answer(f"❌ فقط آیدی عددی وارد کنید (مثلاً <code>{message.from_user.id}</code>):")
        return

    target_adm_id = int(txt)
    data = await state.get_data()
    await state.clear()

    days = data["setup_days"]
    amount = data["setup_amount"]
    b_token = data["setup_token"]
    b_id = data["setup_bot_id"]
    b_user = data["setup_bot_user"]
    buyer_id = message.from_user.id
    buyer_user = f"@{message.from_user.username}" if message.from_user.username else f"ID:{buyer_id}"

    prog_msg = await message.answer(
        f"🛠 <b>در حال ساخت و راه‌اندازی ربات شما...</b>\n\n"
        f"• اتصال به سرور و ساخت فضای اختصاصی: <b>انجام شد ✅</b>\n"
        f"• پیکربندی هسته ربات {b_user}: <b>در حال انجام...</b>\n"
        f"• فعال‌سازی لایسنس {days} روزه: <b>در انتظار</b>\n\n"
        f"{progress_bar_str(25)}"
    )
    await asyncio.sleep(1.2)

    try:
        await prog_msg.edit_text(
            f"🛠 <b>در حال ساخت و راه‌اندازی ربات شما...</b>\n\n"
            f"• اتصال به سرور و ساخت فضای اختصاصی: <b>انجام شد ✅</b>\n"
            f"• پیکربندی هسته ربات {b_user}: <b>انجام شد ✅</b>\n"
            f"• صدور و قفل لایسنس {days} روزه: <b>در حال انجام...</b>\n\n"
            f"{progress_bar_str(60)}"
        )
        lic_token, exp_ts = sign_license(b_user, days)
        await asyncio.sleep(1.0)

        await prog_msg.edit_text(
            f"🛠 <b>در حال ساخت و راه‌اندازی ربات شما...</b>\n\n"
            f"• اتصال به سرور و ساخت فضای اختصاصی: <b>انجام شد ✅</b>\n"
            f"• پیکربندی هسته ربات {b_user}: <b>انجام شد ✅</b>\n"
            f"• صدور و قفل لایسنس {days} روزه: <b>انجام شد ✅</b>\n"
            f"• روشن کردن سرویس و تست اتصال به تلگرام: <b>در حال انجام...</b>\n\n"
            f"{progress_bar_str(85)}"
        )
        svc_name, bot_dir = deploy_bot_instance(b_id, b_user, b_token, target_adm_id, lic_token)
        await asyncio.sleep(1.5)

        now_ts = int(time.time())
        init_db()
        conn = sqlite3.connect(DB_PATH)
        conn.execute(
            "INSERT OR REPLACE INTO issued_licenses_v3 (bot_username, admin_username, buyer_id, days, price_toman, note, created_at, expires_at, license_key) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (b_user, f"{buyer_user} (ID:{target_adm_id})", buyer_id, days, f"{amount:,} تومان", "خرید از کیف پول (هاست‌شده)", now_ts, exp_ts, lic_token)
        )
        conn.execute(
            "INSERT OR REPLACE INTO hosted_bots (bot_id, bot_username, bot_token, admin_id, service_name, dir_path, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (b_id, b_user, b_token, target_adm_id, svc_name, bot_dir, now_ts)
        )
        conn.commit()
        conn.close()

        svc_state = subprocess.run(["systemctl", "is-active", svc_name], capture_output=True, text=True).stdout.strip()
        conn_status = "🟢 آنلاین و متصل به سرور" if svc_state == "active" else "🟡 در حال راه‌اندازی اولیه"
        exp_str = datetime.fromtimestamp(exp_ts).strftime("%Y/%m/%d %H:%M")

        await prog_msg.edit_text(
            f"🎉 <b>ربات شما با موفقیت ساخته و روشن شد!</b>\n"
            f"{progress_bar_str(100)}\n"
            f"➖ ➖ ➖ ➖ ➖ ➖ ➖\n"
            f"📡 <b>وضعیت اتصال:</b> {conn_status}\n"
            f"🤖 <b>یوزرنیم ربات:</b> {b_user}\n"
            f"🆔 <b>آیدی عددی ربات:</b> <code>{b_id}</code>\n"
            f"👑 <b>آیدی عددی مدیر:</b> <code>{target_adm_id}</code>\n"
            f"⏳ <b>اعتبار لایسنس:</b> {days} روز (تا <code>{exp_str}</code>)\n\n"
            f"✨ همین الان وارد ربات خود شوید و <code>/start</code> را بزنید!"
        )
        await bot.send_message(
            ADMIN_ID,
            f"🚀 ربات جدید مشتری ساخته و روشن شد ({amount:,} تومان):\n🤖 {b_user} (<code>{b_id}</code>) | مدیر: <code>{target_adm_id}</code>"
        )
        await send_clean_home(message.chat.id, buyer_id, message.from_user)
    except Exception as e:
        change_balance(buyer_id, amount)
        await prog_msg.edit_text(f"❌ خطا در راه‌اندازی ربات (مبلغ به کیف پول برگشت خورد):\n<code>{e}</code>")

# --- ربات‌های من، فایل نصب و پشتیبانی ---
@dp.callback_query(F.data == "user_my_bots")
async def cb_user_my_bots(call: CallbackQuery, state: FSMContext):
    await state.clear()
    uid = call.from_user.id
    u_name = f"@{call.from_user.username}".lower() if call.from_user.username else ""
    init_db()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    if u_name:
        rows = conn.execute("SELECT * FROM issued_licenses_v3 WHERE buyer_id=? OR LOWER(admin_username)=? ORDER BY rowid DESC", (uid, u_name)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM issued_licenses_v3 WHERE buyer_id=? ORDER BY rowid DESC", (uid,)).fetchall()
    conn.close()
    if not rows:
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🏠 بازگشت به منوی اصلی", callback_data="back_home")]])
        await clean_replace(call, "📭 شما هنوز هیچ ربات یا لایسنسی ثبت نکرده‌اید.", reply_markup=kb)
        return
    NL_ = chr(10)
    kb_rows = []
    lines = ["🤖 <b>لیست ربات‌های شما:</b>" + NL_ + "برای مدیریت (خاموش/روشن، بکاپ، انتقال دیتابیس یا تغییر توکن) روی ربات مورد نظر بزنید:" + NL_]
    for r in rows:
        r_dict = dict(r)
        bid = _extract_bot_id(r_dict)
        exp_ts = r_dict.get("expires_at") or r_dict.get("exp") or 0
        exp = datetime.fromtimestamp(int(exp_ts)).strftime("%Y/%m/%d") if exp_ts else "-"
        is_hosted = bool(bid) and os.path.isdir(f"/root/hosted_bots/bot_{bid}")
        icon = "🟢" if (is_hosted and _check_service_active(bid)) else ("🔴" if is_hosted else "🖥")
        lines.append(f"{icon} @{r_dict['bot_username'].lstrip('@')} | انقضا: <code>{exp}</code>")
        if bid:
            kb_rows.append([InlineKeyboardButton(text=f"⚙️ مدیریت @{r_dict['bot_username'].lstrip('@')}", callback_data=f"ubot_manage:{bid}")])
    kb_rows.append([InlineKeyboardButton(text="🏠 بازگشت به منوی اصلی", callback_data="back_home")])
    await clean_replace(call, NL_.join(lines), reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_rows))

    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🏠 بازگشت به منوی اصلی", callback_data="back_home")]])
    await clean_replace(
        call,
        "📥 <b>دستور نصب ربات روی سرور شخصی (Ubuntu / Debian):</b>\n\n"
        f"<code>{INSTALL_CMD}</code>\n\n"
        "💡 پس از نصب، دستور <code>/license</code> را در ربات خود بزنید و کد لایسنس خریداری‌شده را وارد کنید.",
        reply_markup=kb
    )

@dp.callback_query(F.data == "user_support")
async def cb_user_support(call: CallbackQuery):
    sup_user = get_setting("support_username", "@raybod_vpn_Support").lstrip("@")
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📩 ارسال تیکت به پشتیبانی", callback_data="sup_ticket")],
        [InlineKeyboardButton(text="💬 پیام مستقیم به پشتیبانی", url=f"https://t.me/{sup_user}")],
        [InlineKeyboardButton(text="🏠 بازگشت به منوی اصلی", callback_data="back_home")]
    ])
    await clean_replace(
        call,
        f"🎧 <b>مرکز پشتیبانی و ارتباط با مدیریت</b>\n\n"
        f"• می‌توانید همین‌جا <b>تیکت</b> ثبت کنید تا پاسخ برایتان ارسال شود.\n"
        f"• یا مستقیم به آیدی پشتیبانی (<code>@{sup_user}</code>) پیام دهید:",
        reply_markup=kb
    )

@dp.callback_query(F.data == "sup_ticket")
async def cb_sup_ticket(call: CallbackQuery, state: FSMContext):
    await state.set_state(BotFSM.ticket_input)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="❌ انصراف", callback_data="back_home")]])
    await clean_replace(call, "📩 <b>پیام یا تیکت خود را بنویسید و بفرستید:</b>", reply_markup=kb)

@dp.message(BotFSM.ticket_input)
async def handle_ticket_input(message: Message, state: FSMContext):
    await state.clear()
    u = message.from_user
    u_tag = f"@{u.username}" if u.username else "ندارد"
    reply_btn = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"✍️ پاسخ به {u.first_name}", callback_data=f"treply:{u.id}")]
    ])
    await bot.send_message(
        ADMIN_ID,
        f"📩 <b>تیکت جدید پشتیبانی</b>\n👤 کاربر: {u.full_name} ({u_tag} | <code>{u.id}</code>)\n\n💬 <b>پیام:</b>\n{message.text or ''}",
        reply_markup=reply_btn
    )
    await message.answer("✅ <b>تیکت شما برای پشتیبانی ارسال شد!</b>")
    await send_clean_home(message.chat.id, u.id, u)

@dp.callback_query(F.data.startswith("treply:"))
async def cb_admin_reply_ticket(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    target_uid = int(call.data.split(":", 1)[1])
    await state.update_data(reply_target_uid=target_uid)
    await state.set_state(BotFSM.admin_reply_ticket)
    await call.message.answer(f"✍️ پاسخ خود را برای کاربر <code>{target_uid}</code> بنویسید:")
    await call.answer()

@dp.message(BotFSM.admin_reply_ticket)
async def handle_admin_reply_ticket(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    data = await state.get_data()
    await state.clear()
    target_uid = data.get("reply_target_uid")
    try:
        await bot.send_message(target_uid, f"🎧 <b>پاسخ پشتیبانی:</b>\n➖ ➖ ➖ ➖ ➖ ➖ ➖\n{message.text or ''}")
        await message.answer("✅ پاسخ ارسال شد.", reply_markup=admin_panel_kb())
    except Exception as e:
        await message.answer(f"❌ خطا: {e}", reply_markup=admin_panel_kb())

# --- پنل مدیریت ادمین (تعرفه‌ها، حداقل خرید، شماره کارت و نام دارنده، کیف پول) ---
@dp.callback_query(F.data == "admin_panel")
async def cb_admin_panel(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    await state.clear()
    base_kb = admin_panel_kb()
    rows = list(base_kb.inline_keyboard) + [[InlineKeyboardButton(text="🏠 بازگشت به منوی اصلی", callback_data="back_home")]]
    await clean_replace(call, "⚙️ <b>پنل مدیریت ربات (ادمین):</b>", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))

# 1. تنظیم شماره کارت و نام دارنده کارت
@dp.callback_query(F.data == "adm_card_menu")
async def cb_adm_card_menu(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return
    c_num = get_setting("card_number", "تنظیم نشده")
    c_name = get_setting("card_holder", "تنظیم نشده")
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✏️ تغییر شماره کارت", callback_data="adm_edit_cnum")],
        [InlineKeyboardButton(text="👤 تغییر نام دارنده کارت", callback_data="adm_edit_cname")],
        [InlineKeyboardButton(text="🔙 بازگشت به پنل ادمین", callback_data="admin_panel")]
    ])
    await clean_replace(
        call,
        f"💳 <b>تنظیمات بخش پرداخت (کارت به کارت)</b>\n"
        f"➖ ➖ ➖ ➖ ➖ ➖ ➖\n"
        f"🔢 <b>شماره کارت فعلی:</b> <code>{c_num}</code>\n"
        f"👤 <b>نام دارنده کارت:</b> <b>{c_name}</b>",
        reply_markup=kb
    )

@dp.callback_query(F.data == "adm_edit_cnum")
async def cb_adm_edit_cnum(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    await state.set_state(BotFSM.admin_set_card_num)
    await clean_replace(call, "🔢 <b>شماره کارت ۱۶ رقمی جدید</b> را وارد کنید:")

@dp.message(BotFSM.admin_set_card_num)
async def handle_adm_cnum(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    txt = (message.text or "").strip().replace(" ", "").replace("-", "")
    set_setting("card_number", txt)
    await state.clear()
    await message.answer(f"✅ شماره کارت ذخیره شد: <code>{txt}</code>", reply_markup=admin_panel_kb())

@dp.callback_query(F.data == "adm_edit_cname")
async def cb_adm_edit_cname(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    await state.set_state(BotFSM.admin_set_card_name)
    await clean_replace(call, "👤 <b>نام و نام خانوادگی دارنده کارت</b> را وارد کنید:")

@dp.message(BotFSM.admin_set_card_name)
async def handle_adm_cname(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    txt = (message.text or "").strip()
    set_setting("card_holder", txt)
    await state.clear()
    await message.answer(f"✅ نام دارنده کارت ذخیره شد: <b>{txt}</b>", reply_markup=admin_panel_kb())

# 2. تنظیم حداقل مبلغ شارژ (حداقل خرید)
@dp.callback_query(F.data == "adm_set_min_dep")
async def cb_adm_set_min_dep(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    curr = int(get_setting("min_deposit", "100000"))
    await state.set_state(BotFSM.admin_set_min_deposit)
    await clean_replace(
        call,
        f"📉 <b>حداقل مبلغ شارژ کیف پول فعلی:</b> <b>{curr:,} تومان</b>\n\n"
        "مبلغ جدید حداقل شارژ را به تومان وارد کنید (مثلاً <code>100000</code>):"
    )

@dp.message(BotFSM.admin_set_min_deposit)
async def handle_adm_min_dep(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    txt = (message.text or "").strip().replace(",", "")
    if not txt.isdigit():
        await message.answer("❌ فقط عدد به تومان وارد کنید:")
        return
    set_setting("min_deposit", txt)
    await state.clear()
    await message.answer(f"✅ حداقل مبلغ شارژ به <b>{int(txt):,} تومان</b> تغییر یافت.", reply_markup=admin_panel_kb())

# 3. مدیریت تعرفه‌های ۱ ماهه، ۲ ماهه، ۳ ماهه و ... (ویرایش قیمت یا افزودن/حذف)
@dp.callback_query(F.data == "adm_manage_plans")
async def cb_adm_manage_plans(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return
    init_db()
    conn = sqlite3.connect(DB_PATH)
    plans = conn.execute("SELECT id, title, days, price_self, price_host FROM plans ORDER BY days ASC").fetchall()
    conn.close()

    lines = ["💰 <b>مدیریت تعرفه‌ها (کلیک برای ویرایش قیمت هر پلن):</b>\n"]
    btns = []
    for p in plans:
        lines.append(f"🔹 <b>{p[1]}</b> ({p[2]} روز)\n   └ سرور دارم: {p[3]:,} ت | سرور ندارم: {p[4]:,} ت")
        btns.append([
            InlineKeyboardButton(text=f"✏️ ویرایش {p[1]}", callback_data=f"adm_edit_plan:{p[0]}"),
            InlineKeyboardButton(text="🗑 حذف", callback_data=f"adm_del_plan:{p[0]}")
        ])
    btns.append([InlineKeyboardButton(text="➕ افزودن پلن جدید", callback_data="adm_add_plan")])
    btns.append([InlineKeyboardButton(text="🔙 بازگشت به پنل ادمین", callback_data="admin_panel")])
    await clean_replace(call, "\n".join(lines), reply_markup=InlineKeyboardMarkup(inline_keyboard=btns))

@dp.callback_query(F.data.startswith("adm_edit_plan:"))
async def cb_adm_edit_plan(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    pid = int(call.data.split(":", 1)[1])
    init_db()
    conn = sqlite3.connect(DB_PATH)
    p = conn.execute("SELECT title, price_self, price_host FROM plans WHERE id = ?", (pid,)).fetchone()
    conn.close()
    if not p:
        return
    await state.update_data(edit_pid=pid, edit_ptitle=p[0])
    await state.set_state(BotFSM.admin_edit_plan_self)
    await clean_replace(
        call,
        f"✏️ <b>ویرایش تعرفه «{p[0]}»</b>\n\n"
        f"قیمت فعلی حالت <b>«سرور دارم (فقط لایسنس)»</b>: <code>{p[1]:,}</code> تومان\n"
        f"قیمت جدید حالت <b>«سرور دارم»</b> را به تومان وارد کنید:"
    )

@dp.message(BotFSM.admin_edit_plan_self)
async def handle_edit_plan_self(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    txt = (message.text or "").strip().replace(",", "")
    if not txt.isdigit():
        await message.answer("❌ فقط عدد به تومان وارد کنید:")
        return
    await state.update_data(new_pself=int(txt))
    await state.set_state(BotFSM.admin_edit_plan_host)
    await message.answer("حالا قیمت جدید حالت <b>«سرور ندارم (میزبانی کامل)»</b> را به تومان وارد کنید:")

@dp.message(BotFSM.admin_edit_plan_host)
async def handle_edit_plan_host(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    txt = (message.text or "").strip().replace(",", "")
    if not txt.isdigit():
        await message.answer("❌ فقط عدد به تومان وارد کنید:")
        return
    data = await state.get_data()
    await state.clear()
    init_db()
    conn = sqlite3.connect(DB_PATH)
    conn.execute("UPDATE plans SET price_self = ?, price_host = ? WHERE id = ?", (data["new_pself"], int(txt), data["edit_pid"]))
    conn.commit()
    conn.close()
    await message.answer(
        f"✅ قیمت‌های <b>{data['edit_ptitle']}</b> به‌روزرسانی شد:\n"
        f"• سرور دارم: <b>{data['new_pself']:,} تومان</b>\n"
        f"• سرور ندارم: <b>{int(txt):,} تومان</b>",
        reply_markup=admin_panel_kb()
    )

@dp.callback_query(F.data.startswith("adm_del_plan:"))
async def cb_adm_del_plan(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return
    pid = int(call.data.split(":", 1)[1])
    init_db()
    conn = sqlite3.connect(DB_PATH)
    conn.execute("DELETE FROM plans WHERE id = ?", (pid,))
    conn.commit()
    conn.close()
    await call.answer("🗑 پلن حذف شد.", show_alert=True)
    await cb_adm_manage_plans(call)

@dp.callback_query(F.data == "adm_add_plan")
async def cb_adm_add_plan(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    await state.set_state(BotFSM.admin_add_plan_title)
    await clean_replace(call, "1️⃣ <b>عنوان پلن جدید</b> را بفرستید (مثلاً: <code>اشتراک ۶ ماهه</code>):")

@dp.message(BotFSM.admin_add_plan_title)
async def handle_add_plan_title(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    await state.update_data(ap_title=(message.text or "").strip())
    await state.set_state(BotFSM.admin_add_plan_days)
    await message.answer("2️⃣ <b>تعداد روز اعتبار</b> را وارد کنید (مثلاً <code>180</code>):")

@dp.message(BotFSM.admin_add_plan_days)
async def handle_add_plan_days(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    txt = (message.text or "").strip()
    if not txt.isdigit() or int(txt) <= 0:
        await message.answer("❌ فقط عدد روز وارد کنید:")
        return
    await state.update_data(ap_days=int(txt))
    await state.set_state(BotFSM.admin_add_plan_self)
    await message.answer("3️⃣ <b>قیمت حالت «سرور دارم» (تومان)</b> را وارد کنید:")

@dp.message(BotFSM.admin_add_plan_self)
async def handle_add_plan_self(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    txt = (message.text or "").strip().replace(",", "")
    if not txt.isdigit():
        await message.answer("❌ فقط عدد به تومان وارد کنید:")
        return
    await state.update_data(ap_self=int(txt))
    await state.set_state(BotFSM.admin_add_plan_host)
    await message.answer("4️⃣ <b>قیمت حالت «سرور ندارم» (تومان)</b> را وارد کنید:")

@dp.message(BotFSM.admin_add_plan_host)
async def handle_add_plan_host(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    txt = (message.text or "").strip().replace(",", "")
    if not txt.isdigit():
        await message.answer("❌ فقط عدد به تومان وارد کنید:")
        return
    data = await state.get_data()
    await state.clear()
    init_db()
    conn = sqlite3.connect(DB_PATH)
    conn.execute("INSERT INTO plans (title, days, price_self, price_host) VALUES (?, ?, ?, ?)", (data["ap_title"], data["ap_days"], data["ap_self"], int(txt)))
    conn.commit()
    conn.close()
    await message.answer(f"✅ پلن <b>{data['ap_title']}</b> اضافه شد.", reply_markup=admin_panel_kb())

# 4. افزایش یا کسر دستی موجودی کیف پول کاربر توسط ادمین
@dp.callback_query(F.data == "adm_edit_balance")
async def cb_adm_edit_balance(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    await state.set_state(BotFSM.admin_add_balance_uid)
    await clean_replace(call, "💵 <b>آیدی عددی کاربر</b> را وارد کنید:")

@dp.message(BotFSM.admin_add_balance_uid)
async def handle_adm_bal_uid(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    txt = (message.text or "").strip()
    if not txt.isdigit():
        await message.answer("❌ فقط آیدی عددی وارد کنید:")
        return
    uid = int(txt)
    bal = get_balance(uid)
    await state.update_data(bal_uid=uid)
    await state.set_state(BotFSM.admin_add_balance_amt)
    await message.answer(
        f"💰 موجودی فعلی کاربر <code>{uid}</code>: <b>{bal:,} تومان</b>\n\n"
        "مبلغ افزایش را وارد کنید (برای کسر کردن عدد منفی بزنید، مثلاً <code>-50000</code>):"
    )

@dp.message(BotFSM.admin_add_balance_amt)
async def handle_adm_bal_amt(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    txt = (message.text or "").strip().replace(",", "")
    try:
        delta = int(txt)
    except Exception:
        await message.answer("❌ عدد معتبر وارد کنید:")
        return
    data = await state.get_data()
    await state.clear()
    uid = data["bal_uid"]
    new_bal = change_balance(uid, delta)
    await message.answer(f"✅ موجودی جدید کاربر <code>{uid}</code>: <b>{new_bal:,} تومان</b>", reply_markup=admin_panel_kb())

# 5. تنظیم پشتیبانی، صدور دستی لایسنس، مدیریت ربات‌ها و بکاپ
@dp.callback_query(F.data == "adm_set_support")
async def cb_adm_set_support(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    curr = get_setting("support_username", "@raybod_vpn_Support")
    await state.set_state(BotFSM.admin_set_support)
    await clean_replace(call, f"🎧 آیدی پشتیبانی فعلی: <code>{curr}</code>\n\nآیدی جدید را بفرستید:")

@dp.message(BotFSM.admin_set_support)
async def handle_adm_set_support(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    txt = (message.text or "").strip()
    if not txt.startswith("@"):
        txt = "@" + txt
    set_setting("support_username", txt)
    await state.clear()
    await message.answer(f"✅ آیدی پشتیبانی ذخیره شد: <code>{txt}</code>", reply_markup=admin_panel_kb())

@dp.callback_query(F.data == "new_lic")
async def cb_new_lic(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    await state.set_state(BotFSM.step_bot_user)
    await clean_replace(call, "1️⃣ <b>یوزرنیم ربات مشتری</b> را بفرستید (مثال: <code>@ShopBot</code>):")

@dp.message(BotFSM.step_bot_user)
async def handle_step_bot_user(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    txt = (message.text or "").strip()
    if not txt.startswith("@"):
        txt = "@" + txt
    await state.update_data(bot_user=txt)
    await state.set_state(BotFSM.step_days)
    await message.answer("2️⃣ <b>تعداد روز اعتبار</b> را وارد کنید:")

@dp.message(BotFSM.step_days)
async def handle_step_days(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    txt = (message.text or "").strip()
    if not txt.isdigit():
        await message.answer("❌ عدد روز وارد کنید:")
        return
    data = await state.get_data()
    await state.clear()
    token, exp_ts = sign_license(data["bot_user"], int(txt))
    init_db()
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "INSERT OR REPLACE INTO issued_licenses_v3 (bot_username, admin_username, buyer_id, days, price_toman, note, created_at, expires_at, license_key) VALUES (?, '', 0, ?, 'دستی', '', ?, ?, ?)",
        (data["bot_user"], int(txt), int(time.time()), exp_ts, token)
    )
    conn.commit()
    conn.close()
    await message.answer(f"✅ لایسنس {txt} روزه برای {data['bot_user']}:\n<code>{token}</code>", reply_markup=admin_panel_kb())

@dp.callback_query(F.data == "manage_hosted")
async def cb_manage_hosted(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return
    init_db()
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute("SELECT bot_id, bot_username, admin_id, service_name FROM hosted_bots").fetchall()
    conn.close()
    lines = ["🤖 <b>ربات‌های میزبانی‌شده روی سرور:</b>\n"]
    btns = []
    for r in rows:
        st = subprocess.run(["systemctl", "is-active", r[3]], capture_output=True, text=True).stdout.strip()
        lines.append(f"{'🟢' if st == 'active' else '🔴'} {r[1]} | مدیر: <code>{r[2]}</code>")
        btns.append([
            InlineKeyboardButton(text=f"🔄 ری‌استارت {r[1]}", callback_data=f"svcrst:{r[3]}"),
            InlineKeyboardButton(text=f"🗑 حذف", callback_data=f"svcdel:{r[0]}")
        ])
    btns.append([InlineKeyboardButton(text="🔙 بازگشت به پنل ادمین", callback_data="admin_panel")])
    await clean_replace(call, "\n".join(lines) if rows else "📭 رباتی ثبت نشده است.", reply_markup=InlineKeyboardMarkup(inline_keyboard=btns))

@dp.callback_query(F.data.startswith("svcrst:"))
async def cb_svc_restart(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return
    svc = call.data.split(":", 1)[1]
    subprocess.run(["systemctl", "restart", svc], check=False)
    await call.answer("✅ ری‌استارت شد!", show_alert=True)

@dp.callback_query(F.data.startswith("svcdel:"))
async def cb_svc_delete(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return
    b_id = int(call.data.split(":", 1)[1])
    svc = f"hosted_bot_{b_id}"
    subprocess.run(["systemctl", "disable", "--now", svc], check=False)
    init_db()
    conn = sqlite3.connect(DB_PATH)
    conn.execute("DELETE FROM hosted_bots WHERE bot_id = ?", (b_id,))
    conn.commit()
    conn.close()
    await call.answer("🗑 حذف شد.", show_alert=True)

@dp.callback_query(F.data == "search_user")
async def cb_search_user(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    await state.set_state(BotFSM.waiting_search)
    await clean_replace(call, "🔍 <b>یوزرنیم ربات یا خریدار</b> را بفرستید:")

@dp.message(BotFSM.waiting_search)
async def handle_search_query(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    q = (message.text or "").strip().lstrip("@").lower()
    await state.clear()
    init_db()
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT bot_username, admin_username, expires_at, license_key FROM issued_licenses_v3 WHERE LOWER(admin_username) LIKE ? OR LOWER(bot_username) LIKE ?",
        (f"%{q}%", f"%{q}%")
    ).fetchall()
    conn.close()
    if not rows:
        await message.answer("📭 موردی یافت نشد.", reply_markup=admin_panel_kb())
        return
    for r in rows:
        await message.answer(f"🤖 {r[0]} | {r[1]}\n{format_remaining_time(r[2])}\n<code>{r[3]}</code>", reply_markup=admin_panel_kb())

@dp.callback_query(F.data == "list_lics")
async def cb_list_lics(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return
    init_db()
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute("SELECT bot_username, admin_username, price_toman, expires_at FROM issued_licenses_v3").fetchall()
    conn.close()
    now = int(time.time())
    lines = ["📋 <b>لیست لایسنس‌ها:</b>\n"]
    for r in rows:
        diff = r[3] - now
        rem = f"🟢 {diff // 86400} روز" if diff > 0 else "🔴 منقضی"
        lines.append(f"• {r[0]} | {r[1] or '-'} | {r[2]} | {rem}")
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 بازگشت به پنل ادمین", callback_data="admin_panel")]])
    await clean_replace(call, "\n".join(lines) if rows else "📭 خالی است.", reply_markup=kb)

@dp.callback_query(F.data == "get_backup")
async def cb_get_backup(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return
    zip_path, lic_cnt, host_cnt, db_cnt = create_full_server_backup()
    await call.message.answer_document(
        FSInputFile(zip_path),
        caption=f"🗄 <b>بکاپ کل سرور</b> | لایسنس: {lic_cnt} | ربات‌ها: {host_cnt} | دیتابیس: {db_cnt}"
    )
    await call.answer()

@dp.callback_query(F.data == "restore_backup_btn")
async def cb_restore_backup_btn(call: CallbackQuery, state: FSMContext):
    if call.from_user.id != ADMIN_ID:
        return
    await state.set_state(BotFSM.waiting_backup_file)
    await clean_replace(call, "📥 فایل <code>FULL_SERVER_BACKUP.zip</code> را ارسال کنید:")

@dp.message(BotFSM.waiting_backup_file, F.document)
async def handle_restore_doc(message: Message, state: FSMContext):
    if message.from_user.id != ADMIN_ID:
        return
    doc = message.document
    tmp_file = f"/tmp/restore_{int(time.time())}.zip"
    await bot.download(doc, destination=tmp_file)
    await state.clear()
    extract_dir = f"/tmp/ext_{int(time.time())}"
    with zipfile.ZipFile(tmp_file, "r") as zf:
        zf.extractall(extract_dir)
    if os.path.exists(os.path.join(extract_dir, "licenses_master.db")):
        shutil.copy2(os.path.join(extract_dir, "licenses_master.db"), DB_PATH)
    await message.answer("✅ بکاپ بازیابی شد.", reply_markup=admin_panel_kb())

async def six_hour_backup_task():
    while True:
        await asyncio.sleep(21600)
        try:
            zip_path, lic_cnt, host_cnt, db_cnt = create_full_server_backup()
            await bot.send_document(ADMIN_ID, FSInputFile(zip_path), caption=f"📦 بکاپ ۶ ساعته کل سرور ({db_cnt} دیتابیس)")
        except Exception:
            pass



def _extract_bot_id(row_dict: dict) -> str:
    if row_dict.get("bot_id"):
        return str(row_dict["bot_id"])
    lic = str(row_dict.get("license_key") or "").strip()
    if lic:
        for bdir in glob.glob("/root/hosted_bots/bot_*"):
            lfile = os.path.join(bdir, ".bot_license")
            if os.path.isfile(lfile):
                try:
                    if open(lfile, encoding="utf-8").read().strip() == lic:
                        bname = os.path.basename(bdir)
                        if bname.startswith("bot_") and bname[4:].isdigit():
                            return bname[4:]
                except Exception:
                    pass
    uname = str(row_dict.get("bot_username") or "").lstrip("@").strip()
    if uname:
        for svc_f in glob.glob("/etc/systemd/system/hosted_bot_*.service"):
            try:
                txt = open(svc_f, encoding="utf-8").read()
                if uname.lower() in txt.lower():
                    sname = os.path.basename(svc_f).replace("hosted_bot_", "").replace(".service", "")
                    if sname.isdigit():
                        return sname
            except Exception:
                pass
    return ""

def get_license_by_bot_id(bot_id: str):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM issued_licenses_v3 ORDER BY rowid DESC").fetchall()
    conn.close()
    for r in rows:
        d = dict(r)
        if _extract_bot_id(d) == str(bot_id):
            d["bot_id"] = str(bot_id)
            return d
    return None

def _check_service_active(bot_id: str) -> bool:
    res = subprocess.run(["systemctl", "is-active", f"hosted_bot_{bot_id}"], capture_output=True, text=True)
    return res.stdout.strip() == "active"

def _user_bot_manage_kb(bot_id: str, is_hosted: bool, is_active: bool) -> InlineKeyboardMarkup:
    rows = []
    if is_hosted:
        toggle_txt = "⏹ خاموش کردن ربات" if is_active else "▶️ روشن کردن ربات"
        rows.append([
            InlineKeyboardButton(text=toggle_txt, callback_data=f"ubot_toggle:{bot_id}"),
            InlineKeyboardButton(text="🔄 بروزرسانی وضعیت", callback_data=f"ubot_manage:{bot_id}")
        ])
        rows.append([
            InlineKeyboardButton(text="📦 دریافت بکاپ دیتابیس", callback_data=f"ubot_backup:{bot_id}"),
            InlineKeyboardButton(text="📥 انتقال / بازیابی دیتابیس", callback_data=f"ubot_restore:{bot_id}")
        ])
        rows.append([
            InlineKeyboardButton(text="🔑 تغییر توکن ربات (بدون حذف اطلاعات)", callback_data=f"ubot_chtoken:{bot_id}")
        ])
    rows.append([InlineKeyboardButton(text="🔙 بازگشت به لیست ربات‌ها", callback_data="user_my_bots")])
    return InlineKeyboardMarkup(inline_keyboard=rows)




@dp.callback_query(F.data.startswith("ubot_restore:"))
async def cb_ubot_restore(call: CallbackQuery, state: FSMContext):
    bot_id = call.data.split(":", 1)[1]
    row = get_license_by_bot_id(bot_id)
    uid = call.from_user.id
    u_name = f"@{call.from_user.username}".lower() if call.from_user.username else ""
    if not row or not (str(row.get("buyer_id")) == str(uid) or (u_name and str(row.get("admin_username", "")).lower() == u_name)):
        await call.answer("❌ دسترسی غیرمجاز!", show_alert=True)
        return
    await state.update_data(target_bot_id=bot_id)
    await state.set_state(BotFSM.user_restore_db)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="❌ انصراف", callback_data=f"ubot_manage:{bot_id}")]])
    NL_ = chr(10)
    await clean_replace(
        call,
        f"📥 <b>انتقال و بازیابی دیتابیس برای @{row['bot_username'].lstrip('@')}</b>" + NL_ + NL_ +
        "فایل بکاپ قبلی خود (با فرمت <code>.db</code> یا فایل <code>.zip</code> بکاپ) را همین الان ارسال کنید." + NL_ +
        "⚠️ دیتابیس فعلی جایگزین و ربات به‌طور خودکار ری‌استارت می‌شود.",
        reply_markup=kb
    )

@dp.message(BotFSM.user_restore_db)
async def msg_ubot_restore(message: Message, state: FSMContext):
    if not message.document:
        await message.answer("⚠️ لطفاً فایل بکاپ را به صورت سند (Document) با پسوند <code>.db</code> یا <code>.zip</code> ارسال کنید.")
        return
    data = await state.get_data()
    bot_id = data.get("target_bot_id")
    bot_dir = f"/root/hosted_bots/bot_{bot_id}"
    fname = message.document.file_name or ""
    if not fname.endswith((".db", ".sqlite", ".sqlite3", ".zip")):
        await message.answer("❌ فرمت فایل نامعتبر است. فقط فایل <code>.db</code> یا <code>.zip</code> مجاز است.")
        return
    tmp_file = f"/tmp/restore_{bot_id}_{fname}"
    await bot.download(message.document, destination=tmp_file)
    svc = f"hosted_bot_{bot_id}"
    subprocess.run(["systemctl", "stop", svc], check=False)
    try:
        if fname.endswith(".zip"):
            with zipfile.ZipFile(tmp_file, "r") as zf:
                for member in zf.namelist():
                    base_m = os.path.basename(member)
                    if base_m.endswith((".db", ".sqlite", ".sqlite3")):
                        with zf.open(member) as src, open(os.path.join(bot_dir, base_m), "wb") as dst:
                            shutil.copyfileobj(src, dst)
        else:
            existing_dbs = [f for f in os.listdir(bot_dir) if f.endswith((".db", ".sqlite", ".sqlite3"))]
            target_name = existing_dbs[0] if existing_dbs else fname
            shutil.copy2(tmp_file, os.path.join(bot_dir, target_name))
    finally:
        if os.path.exists(tmp_file):
            os.remove(tmp_file)
    subprocess.run(["systemctl", "start", svc], check=False)
    await state.clear()
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 بازگشت به مدیریت ربات", callback_data=f"ubot_manage:{bot_id}")]])
    await message.answer("✅ <b>دیتابیس با موفقیت منتقل و جایگزین شد و ربات مجدداً روشن گردید!</b>", reply_markup=kb)

@dp.callback_query(F.data.startswith("ubot_chtoken:"))
async def cb_ubot_chtoken(call: CallbackQuery, state: FSMContext):
    bot_id = call.data.split(":", 1)[1]
    row = get_license_by_bot_id(bot_id)
    uid = call.from_user.id
    u_name = f"@{call.from_user.username}".lower() if call.from_user.username else ""
    if not row or not (str(row.get("buyer_id")) == str(uid) or (u_name and str(row.get("admin_username", "")).lower() == u_name)):
        await call.answer("❌ دسترسی غیرمجاز!", show_alert=True)
        return
    await state.update_data(target_bot_id=bot_id)
    await state.set_state(BotFSM.user_change_token)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="❌ انصراف", callback_data=f"ubot_manage:{bot_id}")]])
    NL_ = chr(10)
    await clean_replace(
        call,
        f"🔑 <b>تغییر توکن ربات @{row['bot_username'].lstrip('@')}</b>" + NL_ + NL_ +
        "توکن جدید ربات را که از @BotFather گرفته‌اید بفرستید." + NL_ +
        "✅ تمام کاربران، موجودی‌ها، تنظیمات و دیتابیس بدون تغییر روی ربات جدید منتقل می‌شوند.",
        reply_markup=kb
    )

class UserManageBot(StatesGroup):
    waiting_new_token = State()
    waiting_restore_db = State()



def _get_bot_status_text(bot_id: str) -> tuple[bool, str]:
    res = subprocess.run(["systemctl", "is-active", f"hosted_bot_{bot_id}"], capture_output=True, text=True)
    is_on = res.stdout.strip() == "active"
    return is_on, ("🟢 روشن (آنلاین)" if is_on else "🔴 خاموش (متوقف)")

def _build_manage_kb(bot_id: str, is_on: bool) -> InlineKeyboardMarkup:
    toggle_btn = InlineKeyboardButton(
        text="🔴 خاموش کردن ربات" if is_on else "🟢 روشن کردن ربات",
        callback_data=f"ubot_toggle:{bot_id}"
    )
    return InlineKeyboardMarkup(inline_keyboard=[
        [toggle_btn],
        [
            InlineKeyboardButton(text="📥 بکاپ از ربات", callback_data=f"ubot_backup:{bot_id}"),
            InlineKeyboardButton(text="📤 انتقال دیتابیس", callback_data=f"ubot_restore_ask:{bot_id}")
        ],
        [InlineKeyboardButton(text="🔑 تغییر توکن ربات", callback_data=f"ubot_chtoken_ask:{bot_id}")],
        [InlineKeyboardButton(text="🔙 بازگشت به ربات‌های من", callback_data="user_my_bots")]
    ])

@dp.callback_query(F.data.startswith("ubot_manage:"))
async def cb_ubot_manage(call: CallbackQuery, state: FSMContext):
    await state.clear()
    bot_id = call.data.split(":", 1)[1].strip()
    is_on, st_txt = _get_bot_status_text(bot_id)
    row = get_license_by_bot_id(bot_id) or {}
    uname = row.get("bot_username") or bot_id
    await call.message.edit_text(
        f"⚙️ <b>پنل مدیریت ربات @{uname}</b>\n\n"
        f"🆔 شناسه ربات: <code>{bot_id}</code>\n"
        f"📡 وضعیت فعلی: <b>{st_txt}</b>\n\n"
        f"یکی از عملیات زیر را انتخاب کنید:",
        reply_markup=_build_manage_kb(bot_id, is_on)
    )
    await call.answer()

@dp.callback_query(F.data.startswith("ubot_toggle:"))
async def cb_ubot_toggle(call: CallbackQuery):
    bot_id = call.data.split(":", 1)[1].strip()
    is_on, _ = _get_bot_status_text(bot_id)
    action = "stop" if is_on else "start"
    subprocess.run(["systemctl", action, f"hosted_bot_{bot_id}"], check=False)
    time.sleep(1)
    new_on, st_txt = _get_bot_status_text(bot_id)
    row = get_license_by_bot_id(bot_id) or {}
    uname = row.get("bot_username") or bot_id
    await call.message.edit_text(
        f"⚙️ <b>پنل مدیریت ربات @{uname}</b>\n\n"
        f"🆔 شناسه ربات: <code>{bot_id}</code>\n"
        f"📡 وضعیت فعلی: <b>{st_txt}</b>\n\n"
        f"✅ وضعیت ربات با موفقیت تغییر کرد.",
        reply_markup=_build_manage_kb(bot_id, new_on)
    )
    await call.answer("وضعیت ربات تغییر کرد.")

@dp.callback_query(F.data.startswith("ubot_backup:"))
async def cb_ubot_backup(call: CallbackQuery):
    bot_id = call.data.split(":", 1)[1].strip()
    bdir = f"/root/hosted_bots/bot_{bot_id}"
    if not os.path.exists(bdir):
        await call.answer("❌ پوشه ربات یافت نشد.", show_alert=True)
        return
    await call.answer("⏳ در حال آماده‌سازی فایل بکاپ...")
    db_files = glob.glob(os.path.join(bdir, "*.db")) + glob.glob(os.path.join(bdir, "*.sqlite*"))
    if db_files:
        target_file = db_files[0]
        caption = f"📦 <b>بکاپ دیتابیس ربات</b> (<code>{bot_id}</code>)\n📅 تاریخ: {time.strftime('%Y-%m-%d %H:%M')}"
    else:
        zip_path = f"/tmp/backup_bot_{bot_id}_{int(time.time())}"
        shutil.make_archive(zip_path, "zip", bdir)
        target_file = zip_path + ".zip"
        caption = f"📦 <b>بکاپ کامل فایل‌های ربات</b> (<code>{bot_id}</code>)"
    await call.message.answer_document(FSInputFile(target_file), caption=caption)

@dp.callback_query(F.data.startswith("ubot_restore_ask:"))
async def cb_ubot_restore_ask(call: CallbackQuery, state: FSMContext):
    bot_id = call.data.split(":", 1)[1].strip()
    await state.set_state(UserManageBot.waiting_restore_db)
    await state.update_data(manage_bot_id=bot_id)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ انصراف", callback_data=f"ubot_manage:{bot_id}")]
    ])
    await call.message.edit_text(
        f"📤 <b>انتقال / بازیابی دیتابیس ربات</b> (<code>{bot_id}</code>)\n\n"
        f"فایل دیتابیس (پسوند <code>.db</code> یا <code>.sqlite</code> یا فایل بکاپ <code>.zip</code>) را همین‌جا ارسال کنید تا روی ربات جایگزین شود.",
        reply_markup=kb
    )
    await call.answer()

@dp.message(UserManageBot.waiting_restore_db)
async def msg_ubot_restore_db(message: Message, state: FSMContext):
    data = await state.get_data()
    bot_id = str(data.get("manage_bot_id", "")).strip()
    if not message.document:
        await message.answer("❌ لطفاً فایل بکاپ را به صورت سند (Document) ارسال کنید.")
        return
    fname = message.document.file_name or ""
    if not fname.endswith((".db", ".sqlite", ".sqlite3", ".zip")):
        await message.answer("❌ فرمت فایل مجاز نیست. فایل با پسوند .db یا .zip بفرستید.")
        return
    bdir = f"/root/hosted_bots/bot_{bot_id}"
    os.makedirs(bdir, exist_ok=True)
    tmp_path = f"/tmp/restore_{bot_id}_{fname}"
    await message.bot.download(message.document, destination=tmp_path)

    subprocess.run(["systemctl", "stop", f"hosted_bot_{bot_id}"], check=False)
    if fname.endswith(".zip"):
        shutil.unpack_archive(tmp_path, bdir)
    else:
        existing_dbs = glob.glob(os.path.join(bdir, "*.db"))
        dest_db = existing_dbs[0] if existing_dbs else os.path.join(bdir, fname)
        if os.path.exists(dest_db):
            shutil.copy2(dest_db, dest_db + ".bak")
        shutil.copy2(tmp_path, dest_db)
    os.remove(tmp_path)
    subprocess.run(["systemctl", "start", f"hosted_bot_{bot_id}"], check=False)

    await state.clear()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⚙️ بازگشت به مدیریت ربات", callback_data=f"ubot_manage:{bot_id}")]
    ])
    await message.answer("✅ <b>انتقال دیتابیس با موفقیت انجام شد و ربات با اطلاعات جدید روشن شد!</b>", reply_markup=kb)

@dp.callback_query(F.data.startswith("ubot_chtoken_ask:"))
async def cb_ubot_chtoken_ask(call: CallbackQuery, state: FSMContext):
    bot_id = call.data.split(":", 1)[1].strip()
    await state.set_state(UserManageBot.waiting_new_token)
    await state.update_data(manage_bot_id=bot_id)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ انصراف", callback_data=f"ubot_manage:{bot_id}")]
    ])
    await call.message.edit_text(
        f"🔑 <b>تغییر توکن ربات</b> (<code>{bot_id}</code>)\n\n"
        f"توکن جدید ربات را که از @BotFather گرفته‌اید بفرستید.\n"
        f"✅ تمام کاربران، موجودی‌ها، تنظیمات و دیتابیس بدون تغییر روی ربات جدید منتقل می‌شوند.",
        reply_markup=kb
    )
    await call.answer()

@dp.message(UserManageBot.waiting_new_token)
async def msg_ubot_chtoken(message: Message, state: FSMContext):
    try:
        token = (message.text or "").strip()
        if ":" not in token or len(token) < 25:
            await message.answer("❌ فرمت توکن نامعتبر است. توکن کامل را از @BotFather بفرستید:")
            return
        data = await state.get_data()
        old_bot_id = str(data.get("manage_bot_id", "")).strip()
        wait_msg = await message.answer("⏳ در حال بررسی توکن جدید و انتقال کامل دیتابیس و تنظیمات...")

        async with aiohttp.ClientSession() as sess:
            async with sess.get(f"https://api.telegram.org/bot{token}/getMe", timeout=10) as resp:
                res = await resp.json()

        if not res.get("ok"):
            await wait_msg.edit_text("❌ توکن ارسالی نامعتبر یا باطل شده است. یک توکن سالم از @BotFather بفرستید:")
            return

        new_bot_id = str(res["result"]["id"])
        new_username = res["result"]["username"]
        row = get_license_by_bot_id(old_bot_id)
        if not row:
            await state.clear()
            await wait_msg.edit_text("❌ اطلاعات لایسنس ربات قبلی پیدا نشد.")
            return

        exp_ts = int(row.get("expires_at") or 0)
        rem_days = max(1, int((exp_ts - int(time.time())) / 86400)) if exp_ts > time.time() else 30
        buyer_id_val = int(row.get("buyer_id") or message.from_user.id)
        _res_lic = sign_license(new_bot_id, new_username, buyer_id_val, exp_ts)
        new_lic = _res_lic[0] if isinstance(_res_lic, tuple) else _res_lic

        old_dir = f"/root/hosted_bots/bot_{old_bot_id}"
        new_dir = f"/root/hosted_bots/bot_{new_bot_id}"
        subprocess.run(["systemctl", "stop", f"hosted_bot_{old_bot_id}"], check=False)
        subprocess.run(["systemctl", "disable", f"hosted_bot_{old_bot_id}"], check=False)

        if old_dir != new_dir:
            if os.path.exists(new_dir):
                shutil.rmtree(new_dir)
            if os.path.exists(old_dir):
                shutil.copytree(old_dir, new_dir)
            else:
                os.makedirs(new_dir, exist_ok=True)
            old_svc = f"/etc/systemd/system/hosted_bot_{old_bot_id}.service"
            if os.path.exists(old_svc):
                os.remove(old_svc)

        with open(os.path.join(new_dir, ".bot_license"), "w", encoding="utf-8") as f:
            f.write(new_lic)
        for _fn in os.listdir(new_dir):
            _fp = os.path.join(new_dir, _fn)
            if os.path.isfile(_fp) and _fn.endswith((".py", ".json", ".env", ".txt")):
                _txt = open(_fp, encoding="utf-8", errors="ignore").read()
                _ntxt = re.sub(r"\b\d{8,12}:[A-Za-z0-9_-]{30,50}\b", token, _txt)
                if _ntxt != _txt:
                    open(_fp, "w", encoding="utf-8").write(_ntxt)

        for cfg_name in ("settings.json", "config.json"):
            cfg_p = os.path.join(new_dir, cfg_name)
            if os.path.exists(cfg_p):
                try:
                    cfg_d = json.load(open(cfg_p, encoding="utf-8"))
                    for k in ("bot_token", "BOT_TOKEN", "token"):
                        if k in cfg_d:
                            cfg_d[k] = token
                    if "license_key" in cfg_d:
                        cfg_d["license_key"] = new_lic
                    json.dump(cfg_d, open(cfg_p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
                except Exception:
                    pass

        env_p = os.path.join(new_dir, ".env")
        if os.path.exists(env_p):
            env_txt = open(env_p, encoding="utf-8").read()
            env_txt = re.sub(r"(?m)^BOT_TOKEN=.*$", f"BOT_TOKEN={token}", env_txt)
            env_txt = re.sub(r"(?m)^LICENSE_KEY=.*$", f"LICENSE_KEY={new_lic}", env_txt)
            open(env_p, "w", encoding="utf-8").write(env_txt)

        svc_content = f"""[Unit]
Description=Hosted Bot @{new_username} ({new_bot_id})
After=network.target

[Service]
Type=simple
WorkingDirectory={new_dir}
Environment=BOT_TOKEN={token}
Environment=LICENSE_KEY={new_lic}
ExecStart=/usr/bin/python3 {new_dir}/bot.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
"""
        with open(f"/etc/systemd/system/hosted_bot_{new_bot_id}.service", "w", encoding="utf-8") as f:
            f.write(svc_content)

        subprocess.run(["systemctl", "daemon-reload"], check=False)
        subprocess.run(["systemctl", "enable", "--now", f"hosted_bot_{new_bot_id}"], check=False)

        conn = sqlite3.connect(DB_PATH)
        conn.execute(
            "UPDATE issued_licenses_v3 SET bot_username=?, license_key=? WHERE license_key=?",
            (new_username, new_lic, row.get("license_key", ""))
        )
        conn.commit()
        conn.close()

        await state.clear()
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=f"⚙️ مدیریت @{new_username}", callback_data=f"ubot_manage:{new_bot_id}")],
            [InlineKeyboardButton(text="🔙 بازگشت به ربات‌های من", callback_data="user_my_bots")]
        ])
        await wait_msg.edit_text(
            f"✅ <b>توکن ربات با موفقیت تغییر کرد و ربات جدید روشن شد!</b>\n\n"
            f"🤖 ربات جدید: @{new_username}\n"
            f"📦 تمام کاربران، موجودی‌ها، تنظیمات و دیتابیس بدون تغییر منتقل شدند.",
            reply_markup=kb
        )
    except Exception as e:
        import traceback
        await message.answer(f"❌ خطا در تغییر توکن:\n<pre>{traceback.format_exc()[-500:]}</pre>")


async def _run_sms():
    app = web.Application()
    sms_auto.setup_sms_routes(app, bot, DB_PATH, ADMIN_ID, change_balance)
    r = web.AppRunner(app)
    await r.setup()
    await web.TCPSite(r, "0.0.0.0", 8088).start()

async def main():
    init_db()
    asyncio.create_task(six_hour_backup_task())
    asyncio.create_task(_run_sms())
    await dp.start_polling(bot)


# ================= افزونه رنگ دکمه‌ها، آموزش دوگانه و تست ۱ روزه =================

class UserTrial(StatesGroup):
    waiting_trial_token = State()

def _ensure_extra_tables():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS trial_bots (
        user_id INTEGER PRIMARY KEY,
        bot_id TEXT,
        bot_username TEXT,
        created_at INTEGER,
        expires_at INTEGER
    )""")
    cur.execute("""CREATE TABLE IF NOT EXISTS bot_ui_prefs (
        k TEXT PRIMARY KEY,
        v TEXT
    )""")
    conn.commit()
    conn.close()

def _get_btn_style():
    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("SELECT v FROM bot_ui_prefs WHERE k='btn_style'")
        row = cur.fetchone()
        conn.close()
        return row[0] if row and row[0] in ("primary", "success", "danger") else None
    except Exception:
        return None

def _set_btn_style(val):
    _ensure_extra_tables()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("INSERT OR REPLACE INTO bot_ui_prefs (k, v) VALUES ('btn_style', ?)", (val,))
    conn.commit()
    conn.close()
    os.makedirs("/root/panel_shop_bot", exist_ok=True)
    open("/root/panel_shop_bot/.btn_style", "w", encoding="utf-8").write(val or "")

class _ButtonColorMiddleware(BaseRequestMiddleware):
    async def __call__(self, make_request, bot, method):
        style = _get_btn_style()
        if style and hasattr(method, "reply_markup") and getattr(method.reply_markup, "inline_keyboard", None):
            for row in method.reply_markup.inline_keyboard:
                for btn in row:
                    if not getattr(btn, "style", None) and not any(x in (btn.text or "") for x in ("❌", "انصراف", "حذف", "✅", "تایید")):
                        try:
                            btn.style = style
                        except Exception:
                            pass
        return await make_request(bot, method)

@dp.callback_query(F.data == "adm_btn_color")
async def cb_adm_btn_color(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return await call.answer("دسترسی ندارید", show_alert=True)
    cur_s = _get_btn_style() or "none"
    names = {"primary": "🔵 آبی (Primary)", "success": "🟢 سبز (Success)", "danger": "🔴 قرمز (Danger)", "none": "⚪ بدون رنگ (پیش‌فرض)"}
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔵 آبی (Primary)", callback_data="set_bcol:primary")],
        [InlineKeyboardButton(text="🟢 سبز (Success)", callback_data="set_bcol:success")],
        [InlineKeyboardButton(text="🔴 قرمز (Danger)", callback_data="set_bcol:danger")],
        [InlineKeyboardButton(text="⚪ بدون رنگ (پیش‌فرض)", callback_data="set_bcol:none")],
        [InlineKeyboardButton(text="🔙 بازگشت به پنل ادمین", callback_data="admin_panel")]
    ])
    await call.message.edit_text(
        f"🎨 <b>مدیریت رنگ دکمه‌های ربات</b>\n\n"
        f"رنگ فعلی دکمه‌ها: <b>{names.get(cur_s, cur_s)}</b>\n\n"
        f"رنگ مورد نظر را انتخاب کنید تا روی دکمه‌های ربات مادر و ربات‌های مشتریان اعمال شود:",
        reply_markup=kb, parse_mode="HTML"
    )

@dp.callback_query(F.data.startswith("set_bcol:"))
async def cb_set_bcol(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        return
    val = call.data.split(":", 1)[1]
    _set_btn_style("" if val == "none" else val)
    await call.answer("✅ رنگ دکمه‌ها با موفقیت تغییر کرد!", show_alert=True)
    await cb_adm_btn_color(call)

@dp.callback_query(F.data == "user_install_guide")
async def cb_user_install_guide(call: CallbackQuery):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🖥 سرور شخصی دارم (نصب با دستور)", callback_data="guide_self_srv")],
        [InlineKeyboardButton(text="☁️ سرور ندارم (نصب روی سرور ما)", callback_data="guide_our_srv")],
        [InlineKeyboardButton(text="🔙 بازگشت به منوی اصلی", callback_data="back_home")]
    ])
    await call.message.edit_text(
        "📚 <b>راهنمای جامع نصب و راه‌اندازی ربات</b>\n\n"
        "لطفاً نوع سرویس خود را انتخاب کنید تا مراحل دقیق راه‌اندازی نمایش داده شود:",
        reply_markup=kb, parse_mode="HTML"
    )

@dp.callback_query(F.data == "guide_self_srv")
async def cb_guide_self_srv(call: CallbackQuery):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 بازگشت به آموزش‌ها", callback_data="user_install_guide")],
        [InlineKeyboardButton(text="🏠 بازگشت به منوی اصلی", callback_data="back_home")]
    ])
    txt = (
        "🖥 <b>آموزش نصب روی سرور شخصی (Ubuntu)</b>\n\n"
        "۱. ابتدا از بخش <b>خرید لایسنس / ربات</b> گزینه <b>«سرور دارم (خرید فقط لایسنس)»</b> را انتخاب و خرید خود را تکمیل کنید.\n"
        "۲. وارد ترمینال (SSH) سرور مجازی خود شوید و دستور نصب زیر را اجرا کنید:\n"
        "<code>bash &lt;(curl -Ls https://raw.githubusercontent.com/mehdi12211390/Bot-net-tel/main/install.sh)</code>\n\n"
        "۳. هنگام اجرای اسکریپت در ترمینال، به ترتیب از شما خواسته می‌شود:\n"
        "   • <b>توکن ربات:</b> توکنی که از @BotFather گرفته‌اید را وارد و Enter بزنید.\n"
        "   • <b>آیدی عددی ادمین:</b> آیدی عددی تلگرام خودتان را وارد کنید تا پنل مدیریت برای شما باز شود.\n"
        "   • <b>کد لایسنس:</b> کلید لایسنس تحویل داده شده را وارد کنید.\n\n"
        "✅ پس از پایان نصب، ربات به‌صورت خودکار روشن می‌شود و با زدن /start آماده استفاده است."
    )
    await call.message.edit_text(txt, reply_markup=kb, parse_mode="HTML")

@dp.callback_query(F.data == "guide_our_srv")
async def cb_guide_our_srv(call: CallbackQuery):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 بازگشت به آموزش‌ها", callback_data="user_install_guide")],
        [InlineKeyboardButton(text="🏠 بازگشت به منوی اصلی", callback_data="back_home")]
    ])
    txt = (
        "☁️ <b>آموزش راه‌اندازی روی سرور ما (بدون نیاز به سرور)</b>\n\n"
        "۱. وارد ربات رسمی @BotFather در تلگرام شوید و دستور <code>/newbot</code> را بفرستید.\n"
        "۲. یک نام و یک یوزرنیم (که به bot ختم شود) انتخاب کنید تا <b>توکن ربات</b> به شما داده شود.\n"
        "۳. در همین ربات وارد بخش <b>خرید لایسنس / ربات</b> (یا <b>دریافت ربات تست ۱ روزه</b>) شوید و گزینه <b>«سرور ندارم»</b> را بزنید.\n"
        "۴. توکن ربات را برای ما ارسال کنید؛ نیازی به آیدی عددی یا سرور نیست و آیدی شما به‌صورت خودکار به‌عنوان ادمین اصلی ثبت می‌شود.\n\n"
        "🚀 ربات شما ظرف چند ثانیه روی سرورهای پرسرعت ما روشن می‌شود و با زدن /start در ربات خودتان فعال است!"
    )
    await call.message.edit_text(txt, reply_markup=kb, parse_mode="HTML")

@dp.callback_query(F.data == "user_get_trial")
async def cb_user_get_trial(call: CallbackQuery, state: FSMContext):
    _ensure_extra_tables()
    uid = call.from_user.id
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT bot_username, expires_at FROM trial_bots WHERE user_id=?", (uid,))
    row = cur.fetchone()
    conn.close()
    if row and uid != ADMIN_ID:
        rem_h = max(0, int((row[1] - time.time()) // 3600))
        return await call.answer(f"⚠️ شما قبلاً از تست رایگان استفاده کرده‌اید! (@{row[0]} - {rem_h} ساعت باقیمانده)", show_alert=True)
    await state.set_state(UserTrial.waiting_trial_token)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="❌ انصراف", callback_data="back_home")]])
    await call.message.edit_text(
        "🧪 <b>دریافت ربات تست رایگان (۲۴ ساعته)</b>\n\n"
        "ربات شما به‌صورت کامل روی سرور ما راه‌اندازی می‌شود و به مدت <b>۱ روز (۲۴ ساعت)</b> فعال خواهد بود.\n"
        "⚠️ پس از اتمام ۲۴ ساعت، ربات تست به‌صورت خودکار از سرور حذف می‌شود.\n\n"
        "لطفاً <b>توکن ربات</b> خود را که از @BotFather گرفته‌اید ارسال کنید:",
        reply_markup=kb, parse_mode="HTML"
    )

@dp.message(UserTrial.waiting_trial_token)
async def msg_user_trial_token(message: Message, state: FSMContext):
    token = (message.text or "").strip()
    if not re.match(r"^\d{8,12}:[A-Za-z0-9_-]{30,50}$", token):
        return await message.answer("❌ فرمت توکن نامعتبر است! لطفاً توکن صحیح را از @BotFather ارسال کنید:")
    wait_m = await message.answer("⏳ در حال بررسی توکن و راه‌اندازی ربات تست ۱ روزه روی سرور...")
    try:
        async with aiohttp.ClientSession() as sess:
            async with sess.get(f"https://api.telegram.org/bot{token}/getMe", timeout=10) as resp:
                data = await resp.json()
        if not data.get("ok"):
            return await wait_m.edit_text("❌ توکن نامعتبر یا باطل شده است! دوباره ارسال کنید:")
        bot_id = str(data["result"]["id"])
        bot_user = data["result"]["username"]
        uid = message.from_user.id
        now_ts = int(time.time())
        exp_ts = now_ts + 86400

        res_lic = sign_license(bot_id, bot_user, uid, exp_ts)
        lic_key = res_lic[0] if isinstance(res_lic, tuple) else str(res_lic)

        bdir = f"/root/hosted_bots/bot_{bot_id}"
        os.makedirs(bdir, exist_ok=True)
        shutil.copytree("/root/panel_shop_bot", bdir, dirs_exist_ok=True)
        with open(f"{bdir}/.bot_license", "w", encoding="utf-8") as f:
            f.write(lic_key)

        cfg_p = f"{bdir}/settings.json"
        cfg = json.load(open(cfg_p, encoding="utf-8")) if os.path.exists(cfg_p) else {}
        cfg["BOT_TOKEN"] = token
        cfg["ADMINS"] = [uid]
        cfg["license_key"] = lic_key
        json.dump(cfg, open(cfg_p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

        svc_content = f"""[Unit]
Description=Hosted Trial Bot @{bot_user} ({bot_id})
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory={bdir}
Environment=BOT_TOKEN={token}
Environment=LICENSE_KEY={lic_key}
ExecStart=/usr/bin/python3 {bdir}/bot.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
"""
        open(f"/etc/systemd/system/hosted_bot_{bot_id}.service", "w", encoding="utf-8").write(svc_content)
        subprocess.run(["systemctl", "daemon-reload"], check=False)
        subprocess.run(["systemctl", "enable", "--now", f"hosted_bot_{bot_id}.service"], check=False)

        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("INSERT OR REPLACE INTO trial_bots (user_id, bot_id, bot_username, created_at, expires_at) VALUES (?,?,?,?,?)",
                    (uid, bot_id, bot_user, now_ts, exp_ts))
        cur.execute("INSERT INTO issued_licenses_v3 (buyer_id, bot_id, bot_username, license_key, plan_days, created_at, expires_at) VALUES (?,?,?,?,?,?,?)",
                    (uid, bot_id, bot_user, lic_key, 1, now_ts, exp_ts))
        conn.commit()
        conn.close()

        await state.clear()
        await wait_m.edit_text(
            f"✅ <b>ربات تست ۱ روزه شما با موفقیت راه‌اندازی شد!</b>\n\n"
            f"🤖 آیدی ربات: @{bot_user}\n"
            f"⏳ مدت اعتبار: <b>۲۴ ساعت (۱ روز)</b>\n"
            f"👤 ادمین اصلی: <code>{uid}</code>\n\n"
            f"⚠️ پس از پایان ۲۴ ساعت، ربات تست به‌طور خودکار از سرور حذف می‌شود.\n"
            f"همین الان وارد @{bot_user} شوید و /start را بزنید!",
            parse_mode="HTML"
        )
    except Exception as e:
        await wait_m.edit_text(f"❌ خطا در راه‌اندازی ربات تست: <code>{e}</code>", parse_mode="HTML")

async def _trial_cleanup_worker():
    while True:
        try:
            _ensure_extra_tables()
            now_ts = int(time.time())
            conn = sqlite3.connect(DB_PATH)
            cur = conn.cursor()
            cur.execute("SELECT user_id, bot_id FROM trial_bots WHERE expires_at <= ?", (now_ts,))
            expired = cur.fetchall()
            for uid, bid in expired:
                svc = f"hosted_bot_{bid}.service"
                subprocess.run(["systemctl", "stop", svc], check=False)
                subprocess.run(["systemctl", "disable", svc], check=False)
                svc_file = f"/etc/systemd/system/{svc}"
                if os.path.exists(svc_file):
                    os.remove(svc_file)
                bdir = f"/root/hosted_bots/bot_{bid}"
                if os.path.exists(bdir):
                    shutil.rmtree(bdir, ignore_errors=True)
                cur.execute("DELETE FROM issued_licenses_v3 WHERE bot_id=?", (bid,))
                cur.execute("DELETE FROM trial_bots WHERE user_id=?", (uid,))
            if expired:
                subprocess.run(["systemctl", "daemon-reload"], check=False)
                conn.commit()
            conn.close()
        except Exception:
            pass
        await asyncio.sleep(300)

@dp.startup()
async def _on_startup_addons(bot: Bot):
    _ensure_extra_tables()
    bot.session.middleware(_ButtonColorMiddleware())
    asyncio.create_task(_trial_cleanup_worker())


# ================= هشدار خودکار ۴ روز قبل از انقضا =================

async def _expiry_warning_worker(bot: Bot):
    while True:
        try:
            conn = sqlite3.connect(DB_PATH)
            cur = conn.cursor()
            cur.execute("""CREATE TABLE IF NOT EXISTS expiry_notifs (
                notif_key TEXT PRIMARY KEY,
                sent_at INTEGER
            )""")
            now_ts = int(time.time())
            warn_threshold = now_ts + (4 * 86400)

            cur.execute("""
                SELECT buyer_id, bot_id, bot_username, license_key, expires_at, plan_days
                FROM issued_licenses_v3
                WHERE expires_at > ? AND expires_at <= ? AND buyer_id > 0
            """, (now_ts, warn_threshold))
            rows = cur.fetchall()

            for buyer_id, bot_id, bot_user, lic_key, exp_ts, plan_days in rows:
                if plan_days and int(plan_days) <= 1:
                    continue
                nkey = f"{bot_id}_{exp_ts}"
                cur.execute("SELECT 1 FROM expiry_notifs WHERE notif_key=?", (nkey,))
                if cur.fetchone():
                    continue

                rem_secs = max(0, exp_ts - now_ts)
                rem_days = rem_secs // 86400
                rem_hours = (rem_secs % 86400) // 3600
                time_str = f"{rem_days} روز و {rem_hours} ساعت" if rem_days > 0 else f"{rem_hours} ساعت"

                kb = InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="🔄 تمدید اشتراک ربات", callback_data="user_my_bots")],
                    [InlineKeyboardButton(text="💰 شارژ کیف پول", callback_data="wallet_charge")]
                ])
                msg_text = (
                    f"⚠️ <b>هشدار نزدیک شدن به پایان اشتراک</b>\n\n"
                    f"🤖 ربات: <b>@{str(bot_user).lstrip('@')}</b> (<code>{bot_id}</code>)\n"
                    f"⏳ زمان باقیمانده: <b>{time_str}</b>\n\n"
                    f"لطفاً پیش از اتمام مهلت اشتراک، از بخش <b>«🤖 ربات‌های من»</b> نسبت به تمدید آن اقدام کنید تا ربات شما متوقف نشود."
                )
                try:
                    await bot.send_message(chat_id=int(buyer_id), text=msg_text, reply_markup=kb, parse_mode="HTML")
                    cur.execute("INSERT INTO expiry_notifs (notif_key, sent_at) VALUES (?, ?)", (nkey, now_ts))
                    conn.commit()
                except Exception:
                    pass
            conn.close()
        except Exception:
            pass
        await asyncio.sleep(1800)

@dp.startup()
async def _on_startup_expiry_warn(bot: Bot):
    asyncio.create_task(_expiry_warning_worker(bot))
    asyncio.create_task(_run_sms())

if __name__ == "__main__":
    asyncio.run(main())
