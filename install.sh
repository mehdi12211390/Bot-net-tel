#!/bin/bash
set -e
echo "=========================================="
echo "  نصب خودکار ربات فروشگاهی (سرور شخصی)"
echo "=========================================="

apt-get update -y && apt-get install -y python3 python3-pip curl unzip
pip3 install --break-system-packages --ignore-installed aiogram aiohttp psutil aiosqlite cryptography requests httpx

read -p "1. توکن ربات (@BotFather) را وارد کنید: " BOT_TOKEN
read -p "2. آیدی عددی ادمین را وارد کنید: " ADMIN_ID
read -p "3. کلید لایسنس خریداری شده را وارد کنید: " LICENSE_KEY

mkdir -p /root/panel_shop_bot
BASE_URL="https://raw.githubusercontent.com/mehdi12211390/Bot-net-tel/main/panel_shop_bot"
for f in bot.py config.py database.py panel_api.py license_guard.py; do
    curl -fsSL "$BASE_URL/$f" -o "/root/panel_shop_bot/$f"
done

echo "$LICENSE_KEY" > /root/panel_shop_bot/.bot_license
cat << JSON > /root/panel_shop_bot/settings.json
{
  "BOT_TOKEN": "$BOT_TOKEN",
  "ADMINS": [$ADMIN_ID],
  "license_key": "$LICENSE_KEY"
}
JSON

cat << SVC > /etc/systemd/system/panel_shop_bot.service
[Unit]
Description=Panel Shop Telegram Bot
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/root/panel_shop_bot
Environment=BOT_TOKEN=$BOT_TOKEN
Environment=LICENSE_KEY=$LICENSE_KEY
ExecStart=/usr/bin/python3 /root/panel_shop_bot/bot.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
SVC

systemctl daemon-reload
systemctl enable --now panel_shop_bot.service
echo "✅ نصب با موفقیت انجام شد و ربات روشن است"
