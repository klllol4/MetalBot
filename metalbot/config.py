from pathlib import Path


# === General Bot Config ===
BASE_URL = "https://p-bandai.com/hk/item/"
ITEM_ID = "A2698829002"
TARGET_URL = f"{BASE_URL}{ITEM_ID}"

CHECK_INTERVAL = 1      # Seconds between checks
HEADLESS = True         # Show browser window for debugging
# HEADLESS = False
MAX_RETRIES = 3         # For transient errors

# === Login & Session ===
LOGIN_URL = "https://p-bandai.com/hk/login"
SESSION_CHECK_INTERVAL = 2       # seconds, periodically refresh session (optional)
SESSION_RETRY_LIMIT = 1          # max auto re-login attempts before aborting
STORAGE_STATE_PATH = "storage_state.json"

# === Browser Pool ===
BROWSER_POOL_SIZE = 1       # number of concurrent browser contexts

# === Logging Config ===
LOG_FILE = Path(__file__).parent / "../logs/metalbot.log"

# === Timeout Config ===
TIMEOUT = 10       # seconds

# Use .env or environment vars in production
ACCOUNT_EMAIL = ""
ACCOUNT_PASSWORD = ""
