"""Ham CSV dosyalarını bellekteki bir DuckDB veritabanına yükler.

DuckDB, dosya kurmadan çalışan bir SQL motorudur. 1,9 milyon satırlık
appearances tablosunu pandas ile birleştirmek yavaş ve bellek yiyici olurdu;
DuckDB aynı işi saniyeler içinde SQL ile yapar.
"""

from __future__ import annotations

from pathlib import Path

import duckdb

PROJECT_ROOT = Path(__file__).resolve().parents[3]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

REQUIRED_TABLES = (
    "players",
    "transfers",
    "player_valuations",
    "appearances",
    "games",
    "competitions",
)


def connect(raw_dir: Path = RAW_DIR) -> duckdb.DuckDBPyConnection:
    """Gerekli tabloları yükler ve bağlantıyı döndürür.

    Eksik dosya varsa hangi dosyanın eksik olduğunu söyleyerek durur.
    """
    missing = [t for t in REQUIRED_TABLES if not (raw_dir / f"{t}.csv").exists()]
    if missing:
        raise FileNotFoundError(
            f"{raw_dir} içinde eksik dosyalar: {', '.join(f'{t}.csv' for t in missing)}. "
            "Kaggle'daki 'davidcariboo/player-scores' veri setini bu klasöre açın."
        )
    con = duckdb.connect()
    for table in REQUIRED_TABLES:
        path = (raw_dir / f"{table}.csv").as_posix()
        con.execute(
            f"CREATE TABLE {table} AS SELECT * FROM read_csv_auto(?, header = true)",
            [path],
        )
    con.execute(
        "CREATE TABLE leagues AS "
        "SELECT competition_id FROM competitions WHERE type = 'domestic_league'"
    )
    return con
