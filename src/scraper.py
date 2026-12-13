"""
scraper.py - collects video game reviews from Backloggd with Playwright.
Reviews are loaded by JavaScript (infinite scroll), so a real browser is needed.
"""
import json
import logging
import re
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE_URL = "https://backloggd.com"
PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_PATH = PROJECT_ROOT / "data" / "raw_reviews.json"

# Games to scrape (slug = the part of the URL: backloggd.com/games/<slug>/)
GAMES = [
    "persona-3",
    "persona-4",
    "persona-5",
    "persona-3-fes",
    "persona-3-portable",
    "persona-3-reload",
    "persona-3-reload-episode-aigis",
    "persona-4-golden",
    "persona-4-golden--1",
    "persona-5-royal",
]
REVIEWS_PER_GAME = 50    # target reviews per game
PAUSE = 2                # seconds to wait after scroll / between games

logger = logging.getLogger(__name__)


def get_text(card, selector):
    """Text of the first matching element, or None if it doesn't exist."""
    el = card.locator(selector)
    if el.count() == 0:
        return None
    return el.first.text_content().strip()


def get_attr(card, selector, attr):
    """Attribute of the first matching element, or None if it doesn't exist."""
    el = card.locator(selector)
    if el.count() == 0:
        return None
    return el.first.get_attribute(attr)


def parse_review(card):
    """Turn one .review-card element into a dict with raw values."""
    link = get_attr(card, "a.open-review-link", "href")    # "/u/name/review/5626942/"
    match = re.search(r"/review/(\d+)", link or "")

    return {
        "review_id": match.group(1) if match else None,
        "review_url": BASE_URL + link if link else None,
        "game_title": get_text(card, ".review-game-name"),
        "author": get_text(card, ".username-link p"),
        "rating_raw": get_attr(card, ".stars-top", "style"),   # "width:90%" -> 4.5 stars
        "review_text": get_text(card, ".card-text"),
        "likes_raw": get_text(card, ".like-counter"),          # "12 Likes"
        "review_date": get_attr(card, "time.local-time-tooltip", "datetime"),
        "is_spoiler": card.locator(".spoiler-warning").count() > 0,
    }


def scrape_game_reviews(page, slug):
    """Open the game's reviews page, scroll to load more, parse all cards."""
    page.goto(f"{BASE_URL}/games/{slug}/reviews/liked/", wait_until="domcontentloaded")
    page.wait_for_selector(".review-card")        # reviews are loaded by JS

    prev_count = 0
    while True:
        count = page.locator(".review-card").count()
        if count >= REVIEWS_PER_GAME or count == prev_count:
            break                                 # enough reviews, or nothing new loaded
        prev_count = count
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")   # infinite scroll
        page.wait_for_timeout(PAUSE * 1000)

    cards = page.locator(".review-card").all()
    reviews = [parse_review(card) for card in cards]
    for r in reviews:
        r["game_slug"] = slug
    logger.info("%s: %d reviews scraped", slug, len(reviews))
    return reviews


def run_scraper(games=None, headless=False):
    """Main function (called by Airflow). Returns path to the raw JSON."""
    games = games or GAMES                        # given list, or the default one
    logger.info("Scraper started, games: %s", games)
    RAW_PATH.parent.mkdir(parents=True, exist_ok=True)
    all_reviews = []

    with sync_playwright() as p:
        # headless=False: the site blocks headless browsers (BotStopper)
        browser = p.chromium.launch(headless=headless)
        page = browser.new_page()
        page.route(
            "**/*.{png,jpg,jpeg,webp,gif,woff,woff2}",
            lambda route: route.abort(),
            )
        page.set_default_timeout(120000)           # 60 s, gives time for the bot check

        for slug in games:
            try:
                all_reviews.extend(scrape_game_reviews(page, slug))
            except Exception as e:
                logger.error("Failed on %s: %s", slug, e)
            time.sleep(PAUSE)                     # be polite to the site

        browser.close()

    if not all_reviews:
        raise RuntimeError("No reviews scraped")  # makes the Airflow task fail -> retry

    with open(RAW_PATH, "w", encoding="utf-8") as f:
        json.dump(all_reviews, f, ensure_ascii=False, indent=2)

    logger.info("Scraper finished: %d reviews saved to %s", len(all_reviews), RAW_PATH)
    if len(all_reviews) < 300:
        logger.warning("Less than 300 raw reviews, consider more games")
    return str(RAW_PATH)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    run_scraper()
