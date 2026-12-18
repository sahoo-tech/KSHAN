"""Automated database backup, restore verification, and ledger integrity check for KSHAN."""
from __future__ import annotations

import argparse
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings


def verify_sqlite_backup_and_ledgers(db_path: Path, backup_dir: Path) -> Dict[str, Any]:
    if not db_path.exists():
        raise FileNotFoundError(f"SQLite database not found: {db_path}")
    backup_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_path = backup_dir / f"kshan_backup_{ts}.db"

    # Hot online backup
    src = sqlite3.connect(str(db_path))
    dst = sqlite3.connect(str(backup_path))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()

    # Restore into temporary file & verify PRAGMA integrity_check + ledger invariants
    with tempfile.TemporaryDirectory() as tmp:
        restored = Path(tmp) / "restored.db"
        shutil.copy2(backup_path, restored)
        conn = sqlite3.connect(str(restored))
        try:
            integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
            if integrity != "ok":
                raise RuntimeError(f"Backup integrity check failed: {integrity}")

            inv_rows = conn.execute(
                "SELECT id, on_hand_qty, reserved_qty FROM inventory_balances"
            ).fetchall()
            neg_reserved = sum(1 for _i, _oh, r in inv_rows if Decimal(str(r)) < 0)

            pay_rows = conn.execute("SELECT id, settled_amount FROM payments").fetchall()
            pay_mismatch = 0
            for pid, settled in pay_rows:
                comps = conn.execute(
                    "SELECT amount FROM payment_components WHERE payment_id = ? AND status IN ('CAPTURED', 'AUTHORIZED')",
                    (pid,),
                ).fetchall()
                comp_sum = sum((Decimal(str(a[0])) for a in comps), Decimal("0.00"))
                if comp_sum != Decimal(str(settled)):
                    pay_mismatch += 1
        finally:
            conn.close()

    return {
        "engine": "sqlite",
        "backup_file": str(backup_path),
        "integrity_check": integrity,
        "inventory_rows_checked": len(inv_rows),
        "negative_reserved_count": neg_reserved,
        "payment_rows_checked": len(pay_rows),
        "payment_discrepancies": pay_mismatch,
    }


def backup_postgres(sync_url: str, backup_dir: Path) -> Dict[str, Any]:
    pg_dump = shutil.which("pg_dump")
    pg_restore = shutil.which("pg_restore")
    if not pg_dump:
        raise RuntimeError("pg_dump binary not found on PATH.")
    backup_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dump_path = backup_dir / f"kshan_pg_{ts}.dump"
    clean_url = sync_url.replace("postgresql+psycopg2://", "postgresql://")
    subprocess.run([pg_dump, "-Fc", "-f", str(dump_path), clean_url], check=True)
    verified_toc = False
    if pg_restore:
        subprocess.run([pg_restore, "--list", str(dump_path)], check=True, stdout=subprocess.DEVNULL)
        verified_toc = True
    return {"engine": "postgresql", "backup_file": str(dump_path), "toc_verified": verified_toc}


def main() -> None:
    parser = argparse.ArgumentParser(description="KSHAN Backup & Restore Verification")
    parser.add_argument("--sqlite-path", type=str, default=None, help="Path to SQLite database file")
    parser.add_argument("--backup-dir", type=str, default="./backups", help="Output backup directory")
    args = parser.parse_args()

    backup_dir = Path(args.backup_dir)
    if args.sqlite_path:
        result = verify_sqlite_backup_and_ledgers(Path(args.sqlite_path), backup_dir)
    else:
        settings = get_settings()
        if settings.database_sync_url.startswith("sqlite:///"):
            db_p = Path(settings.database_sync_url.removeprefix("sqlite:///"))
            result = verify_sqlite_backup_and_ledgers(db_p, backup_dir)
        else:
            result = backup_postgres(settings.database_sync_url, backup_dir)
    print(result)


if __name__ == "__main__":
    main()
