CREATE TABLE IF NOT EXISTS game_reviews (
    review_id INTEGER PRIMARY KEY,
    review_url TEXT NOT NULL UNIQUE,
    game_slug TEXT NOT NULL,
    game_title TEXT NOT NULL,
    author TEXT NOT NULL,
    rating REAL CHECK (rating IS NULL OR (rating >= 0.5 AND rating <= 5.0)),
    review_text TEXT NOT NULL,
    likes_count INTEGER NOT NULL CHECK (likes_count >= 0),
    review_date TEXT NOT NULL,
    is_spoiler INTEGER NOT NULL CHECK (is_spoiler IN (0, 1)),
    loaded_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_game_reviews_slug ON game_reviews (game_slug);
CREATE INDEX IF NOT EXISTS idx_game_reviews_date ON game_reviews (review_date);
CREATE INDEX IF NOT EXISTS idx_game_reviews_rating ON game_reviews (rating);
