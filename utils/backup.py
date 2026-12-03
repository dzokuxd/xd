"""Backupy bazy."""
import shutil
from datetime import datetime
from config import DATABASE_FILE, BACKUP_DIR, CONFIG, logger

def create_backup():
    if not DATABASE_FILE.exists():
        return None
    p = BACKUP_DIR / f"easyage_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
    shutil.copy2(DATABASE_FILE, p)
    backups = sorted(BACKUP_DIR.glob("easyage_*.db"))
    for old in backups[:max(0, len(backups) - CONFIG["backup"]["max_backups"])]:
        old.unlink()
    logger.info("Backup: %s", p.name)
    return p

def list_backups():
    return sorted(BACKUP_DIR.glob("easyage_*.db"), reverse=True)

def restore_backup(path):
    if not path.exists():
        return False
    create_backup()
    shutil.copy2(path, DATABASE_FILE)
    return True
