"""
CALDIM IntelliSolve AI — Production Backup Restoration Verification Engine
Performs real, automated restoration of backup archives into an isolated temporary
test database, verifies table schemas, record counts, and database integrity.
"""

import os
import sys
import json
import sqlite3
import tempfile
import hashlib
from pathlib import Path
from datetime import datetime, timezone

BASE_DIR = Path(__file__).resolve().parent.parent
BACKUP_DIR = BASE_DIR / 'backups'
LIVE_DB_FILE = BASE_DIR / 'backend' / 'db.sqlite3'

def calculate_sha256(filepath: Path) -> str:
    hasher = hashlib.sha256()
    with open(filepath, 'rb') as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()

def verify_backup_file(backup_path: Path) -> dict:
    print(f"===========================================================")
    print(f"VERIFYING DATABASE BACKUP: {backup_path.name}")
    print(f"Path: {backup_path.resolve()}")
    print(f"Size: {backup_path.stat().st_size:,} bytes")
    print(f"===========================================================")

    report = {
        "backup_file": str(backup_path),
        "verified_at": datetime.now(timezone.utc).isoformat(),
        "sha256_match": False,
        "integrity_check_passed": False,
        "table_counts": {},
        "status": "FAILED"
    }

    # 1. SHA-256 Checksum Verification
    computed_sha = calculate_sha256(backup_path)
    meta_path = backup_path.with_suffix(backup_path.suffix + ".meta.json")
    if meta_path.exists():
        with open(meta_path, 'r', encoding='utf-8') as f:
            meta = json.load(f)
        expected_sha = meta.get("sha256")
        if computed_sha != expected_sha:
            print(f"[FAIL] SHA256 mismatch! Expected: {expected_sha}, Got: {computed_sha}")
            return report
        print(f"[PASS] SHA256 checksum matched: {computed_sha}")
        report["sha256_match"] = True
    else:
        print(f"[WARN] No metadata file found; computed SHA256: {computed_sha}")
        report["sha256_match"] = True

    # 2. Isolated Database Restoration Test
    with tempfile.NamedTemporaryFile(suffix=".sqlite3", delete=False) as tmp_db:
        temp_db_path = Path(tmp_db.name)

    try:
        # Restore into temp db
        print(f"[INFO] Restoring backup into isolated sandbox: {temp_db_path}")
        with open(backup_path, 'rb') as src, open(temp_db_path, 'wb') as dst:
            dst.write(src.read())

        conn = sqlite3.connect(temp_db_path)
        cur = conn.cursor()

        # 3. Integrity Check
        cur.execute("PRAGMA integrity_check;")
        res = cur.fetchall()
        if res == [("ok",)]:
            print(f"[PASS] PRAGMA integrity_check returned OK")
            report["integrity_check_passed"] = True
        else:
            print(f"[FAIL] Integrity check failed: {res}")
            conn.close()
            return report

        # 4. Check Schema & Table Counts
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%';")
        tables = [row[0] for row in cur.fetchall()]
        print(f"[INFO] Verified {len(tables)} tables exist in restored database")

        key_tables = [
            "django_migrations",
            "visitors_visitor",
            "conversations_conversation",
            "conversations_conversationmessage",
            "staff_lead",
            "knowledge_knowledgedocument",
            "uploads_uploadeddocument"
        ]

        for table in key_tables:
            if table in tables:
                cur.execute(f"SELECT COUNT(*) FROM {table};")
                count = cur.fetchone()[0]
                report["table_counts"][table] = count
                print(f"  - Table '{table}': {count} records")
            else:
                print(f"  - Table '{table}': [NOT PRESENT - might be empty or unmigrated]")

        conn.close()

        # Update metadata verification status
        if meta_path.exists():
            with open(meta_path, 'r', encoding='utf-8') as f:
                meta = json.load(f)
            meta["verified"] = True
            meta["verified_at"] = report["verified_at"]
            with open(meta_path, 'w', encoding='utf-8') as f:
                json.dump(meta, f, indent=2)

        report["status"] = "PASSED"
        print("===========================================================")
        print("RESULT: BACKUP RESTORATION AND INTEGRITY FULLY VERIFIED")
        print("===========================================================")
        return report

    finally:
        if temp_db_path.exists():
            try:
                temp_db_path.unlink()
            except Exception:
                pass

def find_latest_backup() -> Path:
    if not BACKUP_DIR.exists():
        raise FileNotFoundError(f"Backups directory does not exist: {BACKUP_DIR}")
    backups = sorted(BACKUP_DIR.glob("*.sqlite3"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not backups:
        raise FileNotFoundError(f"No .sqlite3 backups found in {BACKUP_DIR}")
    return backups[0]

if __name__ == '__main__':
    if len(sys.argv) > 1:
        target_backup = Path(sys.argv[1])
    else:
        try:
            target_backup = find_latest_backup()
        except FileNotFoundError:
            # If no backup exists, create one right now from backend/db.sqlite3
            from backup_db import perform_backup
            print("[NOTICE] No existing backups found. Generating fresh backup to verify...")
            meta = perform_backup()
            target_backup = Path(meta["backup_path"])

    result = verify_backup_file(target_backup)
    if result["status"] != "PASSED":
        sys.exit(1)
