#!/bin/bash
set -e
echo "=== راه‌اندازی و بازگردانی سرور مادر پنل‌ساز ==="
apt-get update -y && apt-get install -y python3 python3-pip curl unzip
pip3 install --break-system-packages aiogram aiohttp psutil

mkdir -p /root/license_manager_bot /root/panel_shop_bot /root/hosted_bots
curl -Ls https://raw.githubusercontent.com/mehdi12211390/Bot-net-tel/main/lic_bot.py -o /root/license_manager_bot/lic_bot.py
curl -Ls https://raw.githubusercontent.com/mehdi12211390/Bot-net-tel/main/panel_shop_bot/bot.py -o /root/panel_shop_bot/bot.py

cat << SVC > /etc/systemd/system/license_manager_bot.service
[Unit]
Description=Offline License Manager Bot
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/root/license_manager_bot
ExecStart=/usr/bin/python3 /root/license_manager_bot/lic_bot.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
SVC

systemctl daemon-reload
systemctl enable --now license_manager_bot.service
echo "✅ سرور مادر نصب شد! حالا فایل FULL_SERVER_BACKUP.zip را در ربات بازیابی کنید."
