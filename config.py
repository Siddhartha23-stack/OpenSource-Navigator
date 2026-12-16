"""Central configuration for OpenSource Navigator."""
import os
from dotenv import load_dotenv

load_dotenv()

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN") or None
GITHUB_TIMEOUT = max(5, int(os.getenv("GITHUB_TIMEOUT", "30")))
GITHUB_API_BASE = "https://api.github.com"

DEFAULT_PER_PAGE = min(100, max(1, int(os.getenv("GITHUB_PER_PAGE", "100"))))
MAX_SEARCH_PAGES = max(1, int(os.getenv("GITHUB_MAX_SEARCH_PAGES", "2")))
GITHUB_REQUEST_DELAY_SECONDS = max(
    0.0, float(os.getenv("GITHUB_REQUEST_DELAY_SECONDS", "7"))
)
MAX_EMAIL_ISSUES = max(1, int(os.getenv("MAX_EMAIL_ISSUES", "15")))
MIN_RECOMMENDATION_SCORE = min(
    10.0, max(0.0, float(os.getenv("MIN_RECOMMENDATION_SCORE", "4.5")))
)
DATABASE_PATH = os.getenv("NAVIGATOR_DATABASE", "data/navigator.db")
USER_ID = os.getenv("NAVIGATOR_USER_ID", "Siddhartha23-stack")

DIFFICULTY_LABEL_WEIGHTS = {
    "good first issue": -2,
    "help wanted": -1,
    "documentation": -1,
    "bug": 0.5,
    "complex": 2,
    "advanced": 3,
    "expert": 4,
}
