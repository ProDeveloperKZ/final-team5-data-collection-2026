import json
import logging
from pathlib import Path
import sqlite3

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CLEAN_PATH = PROJECT_ROOT / "data" / "clean_reviews.json"
DB_PATH = PROJECT_ROOT / "data" / "output.db"
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"
MIN_DB_RECORDS = 200

# Replace existing row by review_id so re-runs do not create duplicates
INSERT_SQL = """
INSERT OR REPLACE INTO game_reviews (
    review_id,
    review_url,
    game_slug,
    game_title,
    author,
    rating,
    review_text,
    likes_count,
    review_date,
    is_spoiler
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
"""

logger = logging.getLogger(__name__)


def init_db(conn, schema_path=SCHEMA_PATH):
    schema_sql = Path(schema_path).read_text(encoding="utf-8")
    conn.executescript(schema_sql)


def run_loader(input_path=None, db_path=None, schema_path=None):
    src_path = Path(input_path) if input_path else CLEAN_PATH
    target_db = Path(db_path) if db_path else DB_PATH
    target_schema = Path(schema_path) if schema_path else SCHEMA_PATH

    if not src_path.exists():
        raise FileNotFoundError(f"Cleaned data file not found: {src_path}")
    if not target_schema.exists():
        raise FileNotFoundError(f"Schema file not found: {target_schema}")

    with open(src_path, "r", encoding="utf-8") as f:
        records = json.load(f)

    if not isinstance(records, list) or not records:
        raise ValueError("Cleaned dataset is empty")

    target_db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target_db)
    try:
        init_db(conn, target_schema)

        existing_ids = {
            row[0] for row in conn.execute("SELECT review_id FROM game_reviews").fetchall()
        }
        before_count = len(existing_ids)

        rows = [
            (
                r["review_id"],
                r["review_url"],
                r["game_slug"],
                r["game_title"],
                r["author"],
                r["rating"],
                r["review_text"],
                r["likes_count"],
                r["review_date"],
                1 if r["is_spoiler"] else 0,
            )
            for r in records
        ]

        inserted = sum(1 for r in records if r["review_id"] not in existing_ids)
        updated = len(records) - inserted

        with conn:
            conn.executemany(INSERT_SQL, rows)

        total_count = conn.execute("SELECT COUNT(*) FROM game_reviews").fetchone()[0]
    finally:
        conn.close()

    if total_count < MIN_DB_RECORDS:
        raise ValueError(
            f"Database has only {total_count} records, minimum required is {MIN_DB_RECORDS}"
        )

    logger.info(
        "Loader finished: before=%d, processed=%d, inserted=%d, updated=%d, total_in_db=%d, saved to %s",
        before_count,
        len(records),
        inserted,
        updated,
        total_count,
        target_db,
    )
    return str(target_db)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    run_loader()
