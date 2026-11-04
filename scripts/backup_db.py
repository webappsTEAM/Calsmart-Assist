import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_FILE = BASE_DIR / 'backend' / 'db.sqlite3'
BACKUP_DIR = BASE_DIR / 'backups'

def backup():
    BACKUP_DIR.mkdir(exist_ok=True)
    if not DB_FILE.exists():
        print(f"Database file not found at {DB_FILE}")
        return

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = BACKUP_DIR / f"caldim_db_backup_{timestamp}.sqlite3"
    shutil.copy2(DB_FILE, backup_path)
    print(f"Successfully created database backup: {backup_path}")

if __name__ == '__main__':
    backup()

