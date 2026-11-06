"""
CALDIM IntelliSolve AI — Production Database Backup Utility
Supports dual-mode: PostgreSQL (via pg_dump / DATABASE_URL) and SQLite (via online backup API).
Generates SHA256 checksums and backup verification metadata.
"""

import os
import sys
import json
import hashlib
import sqlite3
import subprocess
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
BACKUP_DIR = BASE_DIR / 'backups'
BACKUP_DIR.mkdir(parents=True, exist_ok=True)

def calculate_sha256(filepath: Path) -> str:
    """Compute SHA-256 hash of a file."""
    hasher = hashlib.sha256()
    with open(filepath, 'rb') as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()

def backup_sqlite(source_path: Path, dest_dir: Path) -> Path:
    """Use SQLite's native online backup API to ensure snapshot consistency."""
    if not source_path.exists():
        raise FileNotFoundError(f"SQLite database not found at {source_path}")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest_path = dest_dir / f"caldim_db_backup_{timestamp}.sqlite3"

    print(f"[INFO] Performing consistent online backup of SQLite DB: {source_path}")
    src_conn = sqlite3.connect(source_path)
    dest_conn = sqlite3.connect(dest_path)
    try:
        with dest_conn:
            src_conn.backup(dest_conn, pages=100)
    finally:
        dest_conn.close()
        src_conn.close()

    print(f"[SUCCESS] SQLite backup written to {dest_path} ({dest_path.stat().st_size} bytes)")
    return dest_path

def backup_postgres(database_url: str, dest_dir: Path) -> Path:
    """Perform pg_dump for PostgreSQL databases."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest_path = dest_dir / f"caldim_pg_backup_{timestamp}.dump"

    print(f"[INFO] Executing pg_dump for PostgreSQL database...")
    cmd = [
        "pg_dump",
        "--format=custom",
        "--compress=9",
        f"--dbname={database_url}",
        f"--file={dest_path}"
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"pg_dump failed with code {result.returncode}: {result.stderr}")

    print(f"[SUCCESS] PostgreSQL backup written to {dest_path}")
    return dest_path

def perform_backup() -> dict:
    """Execute backup based on environment configuration."""
    db_url = os.environ.get("DATABASE_URL", "").strip()
    sqlite_path = Path(os.environ.get("SQLITE_DB_PATH", BASE_DIR / 'backend' / 'db.sqlite3'))

    is_postgres = db_url.startswith("postgres://") or db_url.startswith("postgresql://")

    if is_postgres:
        backup_file = backup_postgres(db_url, BACKUP_DIR)
        engine = "postgresql"
    else:
        backup_file = backup_sqlite(sqlite_path, BACKUP_DIR)
        engine = "sqlite3"

    sha256 = calculate_sha256(backup_file)
    meta = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "engine": engine,
        "backup_file": backup_file.name,
        "backup_path": str(backup_file.resolve()),
        "file_size_bytes": backup_file.stat().st_size,
        "sha256": sha256,
        "version": "1.0",
        "verified": False
    }

    meta_file = backup_file.with_suffix(backup_file.suffix + ".meta.json")
    with open(meta_file, 'w', encoding='utf-8') as f:
        json.dump(meta, f, indent=2)

    print(f"[INFO] Backup metadata written to {meta_file.name}")
    print(f"[INFO] SHA256: {sha256}")
    return meta

if __name__ == '__main__':
    try:
        perform_backup()
    except Exception as e:
        print(f"[ERROR] Backup failed: {e}", file=sys.stderr)
        sys.exit(1)
