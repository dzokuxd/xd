# EasyAge Bot

## Windows (komputer)
1. Python 3.10+ z python.org (zaznacz Add Python to PATH)
2. Odpal install.bat
3. Otworz .env w notatniku i wklej token z Discord Developer Portal
4. Odpal start.bat

## Linux / VPS (24/7)
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
nano .env   (wklej token)
python bot.py

## Usluga systemd (VPS)
sudo nano /etc/systemd/system/easyage-bot.service

[Unit]
Description=EasyAge Bot
After=network.target
[Service]
User=root
WorkingDirectory=/root/easyage-bot
ExecStart=/root/easyage-bot/venv/bin/python /root/easyage-bot/bot.py
Restart=always
RestartSec=10
[Install]
WantedBy=multi-user.target

sudo systemctl daemon-reload
sudo systemctl enable --now easyage-bot
sudo journalctl -u easyage-bot -f

## Discord Developer Portal
Bot -> Privileged Gateway Intents -> wlacz:
SERVER MEMBERS INTENT, PRESENCE INTENT, MESSAGE CONTENT INTENT

## Pierwsze uzycie
Na serwerze: /setup (tworzy wszystko), potem /help
