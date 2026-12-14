"""Configuration for Phase 3D Financial Image and Meme Analysis."""
from __future__ import annotations

from pathlib import Path

MODULE_DIR = Path(__file__).resolve().parent
TRAINING_DIR = MODULE_DIR.parent
BACKEND_DIR = TRAINING_DIR.parent
REPO_ROOT = BACKEND_DIR.parent

RAW_IMAGES_DIR = BACKEND_DIR / "datasets" / "raw" / "images"
RAW_STICKERS_DIR = BACKEND_DIR / "datasets" / "raw" / "stickers"

COIN_MEME_DIR = RAW_IMAGES_DIR / "coin_meme"
REACTION_GIF_DIR = RAW_STICKERS_DIR / "reaction_gif"
TELEGRAM_STICKERS_DIR = RAW_STICKERS_DIR / "telegram_stickers_examples"

REPORTS_DIR = MODULE_DIR / "reports"

RANDOM_SEED = 42
OCR_SAMPLE_PER_ZIP = 50       # 50 * 10 zips = 500 stratified images (~14% of CoinMeme)
ANNOTATION_SAMPLE_SIZE = 120  # Balanced dual-annotator pilot sample

ANNOTATION_SCHEMA = {
    "visual_content_category": [
        "financial_chart",
        "crypto_logo_symbol",
        "company_brand_logo",
        "meme_with_caption",
        "mascot_or_character_avatar",
        "text_poster_or_screenshot",
        "general_reaction_image",
        "other_or_unclear",
    ],
    "financial_relevance": [
        "direct_market_or_chart",
        "crypto_token_meme",
        "non_financial_visual",
        "unclear",
    ],
    "visual_sentiment": [
        "positive_bullish",
        "negative_bearish",
        "neutral_descriptive",
        "not_applicable_or_ambiguous",
    ],
    "confidence": ["high", "medium", "low"],
}
