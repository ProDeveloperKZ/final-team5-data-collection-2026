from datetime import datetime
import json
import logging
from pathlib import Path
import re

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_PATH = PROJECT_ROOT / "data" / "raw_reviews.json"
CLEAN_PATH = PROJECT_ROOT / "data" / "clean_reviews.json"
MIN_CLEAN_RECORDS = 200

logger = logging.getLogger(__name__)


def clean_text(value):
    if value is None:
        return ""
    text = str(value).replace("\u00a0", " ")
    text = re.sub(r"[\u200b-\u200d\ufeff]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def parse_review_id(value):
    if value is None:
        return None
    text = str(value).strip()
    if not text.isdigit():
        return None
    review_id = int(text)
    return review_id if review_id > 0 else None


def parse_rating(raw):
    # Keep unrated reviews as None instead of dropping or inventing a score
    if raw is None:
        return None
    if isinstance(raw, (int, float)):
        rating = round(float(raw), 2)
        return rating if 0.5 <= rating <= 5.0 else None

    match = re.search(r"(\d+(?:\.\d+)?)\s*%", str(raw))
    if not match:
        return None
    rating = round(float(match.group(1)) / 20.0, 2)
    return rating if 0.5 <= rating <= 5.0 else None


def parse_likes(raw):
    if raw is None:
        return 0
    if isinstance(raw, int):
        return max(0, raw)
    match = re.search(r"(\d[\d,]*)", str(raw))
    if not match:
        return 0
    return int(match.group(1).replace(",", ""))


def parse_date(raw):
    if not raw:
        return None
    text = str(raw).strip().replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(text).strftime("%Y-%m-%d")
    except ValueError:
        return None


def clean_record(raw):
    if not isinstance(raw, dict):
        return None

    review_id = parse_review_id(raw.get("review_id"))
    review_url = clean_text(raw.get("review_url"))
    game_slug = clean_text(raw.get("game_slug"))
    game_title = clean_text(raw.get("game_title"))
    author = clean_text(raw.get("author"))
    review_text = clean_text(raw.get("review_text"))
    review_date = parse_date(raw.get("review_date"))

    if not all([review_id, review_url, game_slug, game_title, author, review_text, review_date]):
        return None
    # Drop symbol-only noise like "✓" that has no letters or digits
    if not any(ch.isalnum() for ch in review_text):
        return None

    return {
        "review_id": review_id,
        "review_url": review_url,
        "game_slug": game_slug,
        "game_title": game_title,
        "author": author,
        "rating": parse_rating(raw.get("rating_raw")),
        "review_text": review_text,
        "likes_count": parse_likes(raw.get("likes_raw")),
        "review_date": review_date,
        "is_spoiler": bool(raw.get("is_spoiler")),
    }


def run_cleaner(input_path=None, output_path=None):
    src_path = Path(input_path) if input_path else RAW_PATH
    dst_path = Path(output_path) if output_path else CLEAN_PATH

    if not src_path.exists():
        raise FileNotFoundError(f"Raw data file not found: {src_path}")

    with open(src_path, "r", encoding="utf-8") as f:
        raw_records = json.load(f)

    if not isinstance(raw_records, list):
        raise ValueError("Expected a JSON list of review records")

    cleaned = []
    seen_ids = set()
    seen_urls = set()
    seen_texts = set()
    dropped = 0
    duplicates = 0
    normalized_texts = 0
    no_rating = 0

    for raw in raw_records:
        record = clean_record(raw)
        if record is None:
            dropped += 1
            continue

        text_key = (record["game_slug"], record["review_text"].lower())
        if (
            record["review_id"] in seen_ids
            or record["review_url"] in seen_urls
            or text_key in seen_texts
        ):
            duplicates += 1
            continue

        seen_ids.add(record["review_id"])
        seen_urls.add(record["review_url"])
        seen_texts.add(text_key)

        if record["review_text"] != raw.get("review_text"):
            normalized_texts += 1
        if record["rating"] is None:
            no_rating += 1

        cleaned.append(record)

    if len(cleaned) < MIN_CLEAN_RECORDS:
        raise ValueError(
            f"Only {len(cleaned)} clean records left, minimum required is {MIN_CLEAN_RECORDS}"
        )

    dst_path.parent.mkdir(parents=True, exist_ok=True)
    with open(dst_path, "w", encoding="utf-8") as f:
        json.dump(cleaned, f, ensure_ascii=False, indent=2)

    logger.info(
        "Cleaner finished: raw=%d, clean=%d, dropped=%d, duplicates=%d, "
        "normalized_texts=%d, no_rating=%d, saved to %s",
        len(raw_records),
        len(cleaned),
        dropped,
        duplicates,
        normalized_texts,
        no_rating,
        dst_path,
    )
    return str(dst_path)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    run_cleaner()
