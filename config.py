import os

TELEGRAM_TOKEN = os.environ["TELEGRAM_TOKEN"]

AVALAI_API_KEY = os.environ["AVALAI_API_KEY"]
AVALAI_BASE_URL = "https://api.avalai.ir/v1"
AVALAI_MODEL = "anthropic.claude-sonnet-4-5-20250929-v1:0"

DB_DSN = os.environ["DB_DSN"]

API_BASE_URL = os.environ.get("API_BASE_URL", "http://localhost:5000")
