"""Idempotent bootstrap for data/case.duckdb, CSR graph arrays, and data/cases.db.

Used in clean environments (such as cloud containers where data/ is gitignored)
to seed a verified sample dataset if data/case.duckdb is absent or incomplete.
Leaves an existing valid database untouched.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

import duckdb

ENGINE_DIR = Path(__file__).resolve().parent
ROOT = ENGINE_DIR.parent

if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))

import case_store  # noqa: E402
import graph  # noqa: E402
import ingest  # noqa: E402
import seed_profile  # noqa: E402

DEFAULT_DB = ROOT / "data" / "case.duckdb"
DEFAULT_CASES_DB = ROOT / "data" / "cases.db"
DEFAULT_CSV = ROOT / "api" / "static" / "sample_transactions.csv"


def is_ready(db: Path) -> bool:
    """Return True when db exists, has active scoring + ingest rows, and valid graph arrays."""
    if not db.is_file():
        return False
    con = duckdb.connect(str(db), read_only=True)
    try:
        tables = {
            r[0]
            for r in con.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main'"
            ).fetchall()
        }
        required = {"ingest_meta", "scoring_profiles", "scores", "accounts", "tx"}
        if not required.issubset(tables):
            return False
        has_ingest = con.execute("SELECT count(*) FROM ingest_meta").fetchone()[0] > 0
        has_profile = con.execute(
            "SELECT count(*) FROM scoring_profiles WHERE is_active"
        ).fetchone()[0] > 0
        has_scores = con.execute("SELECT count(*) FROM scores").fetchone()[0] > 0
        if not (has_ingest and has_profile and has_scores):
            return False
    except duckdb.Error:
        return False
    finally:
        con.close()
    return not graph.validate(db)


def ensure_initialized(
    db: Path = DEFAULT_DB,
    cases_db: Path = DEFAULT_CASES_DB,
    csv_path: Path = DEFAULT_CSV,
    force: bool = False,
) -> bool:
    """Initialize sample DB + CSR graph if missing/incomplete. Returns True if built."""
    db = Path(db)
    cases_db = Path(cases_db)
    csv_path = Path(csv_path)

    case_store.connect(cases_db).close()

    if not force and is_ready(db):
        print(f"bootstrap    : already initialized ({db})")
        return False

    if not csv_path.is_file():
        raise SystemExit(f"bootstrap sample CSV not found: {csv_path}")

    print(f"bootstrap    : seeding {db} from {csv_path.name}")
    ingest.run_ingest(csv_path, db)
    seed_profile.seed(db, quiet=True)

    py = sys.executable
    stages = [
        [py, str(ENGINE_DIR / "seed_banks.py"), "--db", str(db)],
        [py, str(ENGINE_DIR / "features.py"), "--db", str(db)],
        [py, str(ENGINE_DIR / "scoring.py"), "--pass", "1", "--db", str(db)],
        [py, str(ENGINE_DIR / "links.py"), "--db", str(db)],
        [py, str(ENGINE_DIR / "scoring.py"), "--pass", "2", "--db", str(db)],
        [py, str(ENGINE_DIR / "rings.py"), "--db", str(db)],
        [py, str(ENGINE_DIR / "graph.py"), "--db", str(db), "--force"],
    ]
    for cmd in stages:
        p = subprocess.run(cmd, capture_output=True, text=True)
        if p.returncode != 0:
            err = p.stderr.strip() or p.stdout.strip()
            raise SystemExit(f"bootstrap failed at {Path(cmd[1]).name}: {err}")

    print(f"bootstrap    : ready ({db})")
    return True


def main() -> None:
    ap = argparse.ArgumentParser(description="Bootstrap sample DuckDB + CSR graph if missing.")
    ap.add_argument("--db", type=Path, default=Path(os.environ.get("ABHEDYA_DB") or DEFAULT_DB))
    ap.add_argument(
        "--cases-db", type=Path, default=Path(os.environ.get("ABHEDYA_CASES_DB") or DEFAULT_CASES_DB)
    )
    ap.add_argument(
        "--csv", type=Path, default=Path(os.environ.get("ABHEDYA_SAMPLE_CSV") or DEFAULT_CSV)
    )
    ap.add_argument("--force", action="store_true", help="Rebuild even if database is already ready")
    args = ap.parse_args()
    ensure_initialized(args.db, args.cases_db, args.csv, force=args.force)


if __name__ == "__main__":
    main()
