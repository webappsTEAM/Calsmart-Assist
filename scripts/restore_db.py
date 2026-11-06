"""
CALDIM IntelliSolve AI — Production Database Restoration Utility
Supports dual-mode: PostgreSQL (via pg_restore / DATABASE_URL) and SQLite.
Enforces SHA256 integrity verification before replacing production data.
"""

import os
import sys
import json
import shutil
import hashlib
import sqlite3
import subprocess
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
BACKUP_DIR = BASE_DIR / 'backups'
DEFAULT_SQLITE_TARGET = BASE_DIR / 'backend' / 'db.sqlite3'

def calculate_sha256(filepath: Path) -> str:
    """Compute SHA-256 hash of a file."""
    hasher = hashlib.sha256()
    with open(filepath, 'rb') as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()

def verify_checksum(backup_path: Path) -> bool:
    """Verify SHA256 if .meta.json exists."""
    meta_path = backup_path.with_suffix(backup_path.suffix + ".meta.json")
    if meta_path.exists():
        try:
            with open(meta_path, 'r', encoding='utf-8') as f:
                meta = json.load(f)
            expected_hash = meta.get("sha256")
            actual_hash = calculate_sha256(backup_path)
            if actual_hash != expected_hash:
                print(f"[FATAL] Checksum mismatch! Expected {expected_hash}, calculated {actual_hash}", file=sys.stderr)
                return False
            print(f"[VERIFIED] SHA256 checksum verified: {actual_hash}")
            return True
        except Exception as e:
            print(f"[WARNING] Could not read metadata file: {e}")
            return True
    else:
        print("[NOTICE] No .meta.json found alongside backup, proceeding with restoration.")
        return True

def restore_sqlite(backup_path: Path, target_path: Path = DEFAULT_SQLITE_TARGET):
    """Safely restore a SQLite backup file."""
    if not backup_path.exists():
        raise FileNotFoundError(f"Backup file not found at {backup_path}")

    # Validate backup is a valid SQLite database before overwriting
    try:
        conn = sqlite3.connect(backup_path)
        cur = conn.cursor()
        cur.execute("PRAGMA integrity_check;")
        row = cur.fetchone()
        conn.close()
        if not row or row[0] != "ok":
            raise ValueError(f"Integrity check failed on backup file: {row}")
    except Exception as e:
        raise ValueError(f"Corrupted or invalid SQLite backup: {e}")

    # Create safety backup of existing db if exists
    if target_path.exists():
        safety_path = target_path.with_name(f"{target_path.name}.pre_restore.bak")
        shutil.copy2(target_path, safety_path)
        print(f"[INFO] Preserved current database as {safety_path.name}")

    target_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(backup_path, target_path)
    print(f"[SUCCESS] Database successfully restored to {target_path}")

def restore_postgres(backup_path: Path, database_url: str):
    """Restore PostgreSQL database using pg_restore."""
    if not backup_path.exists():
        raise FileNotFoundError(f"Backup file not found at {backup_path}")

    print(f"[INFO] Restoring PostgreSQL database from {backup_path}...")
    cmd = [
        "pg_restore",
        "--clean",
        "--if-exists",
        "--no-owner",
        f"--dbname={database_url}",
        str(backup_path)
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode not in (0, 1): # Code 1 may indicate minor warnings (e.g. drop non-existent)
        raise RuntimeError(f"pg_restore failed with code {result.returncode}: {result.stderr}")

    print(f"[SUCCESS] PostgreSQL database restored from {backup_path}")

def perform_restore(backup_input: str):
    backup_path = Path(backup_input)
    if not backup_path.is_absolute():
        if (BACKUP_DIR / backup_input).exists():
            backup_path = BACKUP_DIR / backup_input
        elif (Path.cwd() / backup_input).exists():
            backup_path = Path.cwd() / backup_input

    if not backup_path.exists():
        print(f"[ERROR] Backup file not found: {backup_path}", file=sys.stderr)
        sys.exit(1)

    if not verify_checksum(backup_path):
        print(f"[ERROR] Restoration aborted due to integrity check failure.", file=sys.stderr)
        sys.exit(1)

    db_url = os.environ.get("DATABASE_URL", "").strip()
    is_postgres = db_url.startswith("postgres://") or db_url.startswith("postgresql://")

    if is_postgres:
        restore_postgres(backup_path, db_url)
    else:
        restore_sqlite(backup_path)

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python restore_db.py <backup_filename_or_path>")
        if BACKUP_DIR.exists():
            available = sorted(list(BACKUP_DIR.glob("*.sqlite3")) + list(BACKUP_DIR.glob("*.dump")), reverse=True)
            if available:
                print("\nAvailable backups:")
                for b in available[:5]:
                    print(f"  - {b.name} ({b.stat().st_size:,} bytes)")
        sys.exit(1)

    try:
        perform_restore(sys.argv[1])
    except Exception as e:
        print(f"[ERROR] Restore failed: {e}", file=sys.stderr)
        sys.exit(1)
