import os
import shutil
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_FILE = BASE_DIR / 'backend' / 'db.sqlite3'
BACKUP_DIR = BASE_DIR / 'backups'

def restore(backup_filename):
    target = BACKUP_DIR / backup_filename
    if not target.exists():
        print(f"Backup file not found at {target}")
        return

    shutil.copy2(target, DB_FILE)
    print(f"Successfully restored database from: {target}")

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python restore_db.py <backup_filename>")
        backups = sorted(BACKUP_DIR.glob("*.sqlite3"), reverse=True)
        if backups:
            print("Available backups:")
            for b in backups[:5]:
                print(f"  - {b.name}")
    else:
        restore(sys.argv[1])

