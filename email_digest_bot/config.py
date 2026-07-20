"""
Central configuration for the email digest bot.
"""

import os

# --- LLM settings ---
# Get a free Gemini API key at https://aistudio.google.com/apikey
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = "gemini-2.5-flash"  # fast + free-tier friendly

# If no API key is set, the bot falls back to a offline mock summarizer
# so you can test the full pipeline without any credentials.
USE_MOCK_LLM = not bool(GEMINI_API_KEY)

# --- Retry / resilience settings ---
FETCH_MAX_RETRIES = 3
FETCH_TIMEOUT_SECONDS = 10
FETCH_BACKOFF_BASE = 1.5  # seconds, exponential base

LLM_MAX_RETRIES = 3
LLM_TIMEOUT_SECONDS = 20
LLM_BACKOFF_BASE = 1.5

# --- Accounts to fetch from (simulated for now) ---
# Later: swap these for real Gmail API / IMAP credentials
ACCOUNTS = [
    {"name": "personal", "type": "gmail"},
    {"name": "school", "type": "imap"},
]

# --- Categories the LLM should classify emails into ---
CATEGORIES = [
    "Academic",
    "Internship/Placement",
    "Club/Volunteering",
    "Urgent",
    "Spam/Promotional",
    "Other",
]

DB_PATH = "digest.db"
