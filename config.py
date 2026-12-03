"""Konfiguracja + logging."""
import os
import json
import logging
from pathlib import Path
from logging.handlers import RotatingFileHandler
from dotenv import load_dotenv

load_dotenv()

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
if not DISCORD_TOKEN or DISCORD_TOKEN.startswith("tutaj"):
    raise ValueError("Brak tokena! Skopiuj .env.example jako .env i wklej DISCORD_TOKEN.")

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
BACKUP_DIR = DATA_DIR / "backups"
BACKUP_DIR.mkdir(exist_ok=True)
DATABASE_FILE = DATA_DIR / "easyage.db"
CONFIG_FILE = BASE_DIR / "config.json"

def load_config():
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

CONFIG = load_config()

def reload_config():
    global CONFIG
    CONFIG = load_config()
    return CONFIG

logger = logging.getLogger("EasyAgeBot")
logger.setLevel(getattr(logging, CONFIG["logging"]["level"].upper(), logging.INFO))
_fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
_fh = RotatingFileHandler(BASE_DIR / CONFIG["logging"]["file"],
                          maxBytes=CONFIG["logging"]["max_bytes"],
                          backupCount=CONFIG["logging"]["backup_count"], encoding="utf-8")
_fh.setFormatter(_fmt)
_ch = logging.StreamHandler()
_ch.setFormatter(_fmt)
logger.addHandler(_fh)
logger.addHandler(_ch)
logging.getLogger("discord").setLevel(logging.WARNING)
