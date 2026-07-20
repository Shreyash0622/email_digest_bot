# Email Digest Bot

Fetches emails from multiple accounts **concurrently**, summarizes and
categorizes each one with an LLM, and prints a categorized digest —
with retry/backoff and isolated-failure handling throughout.

## Why it's built this way

- **Concurrent fetching**: personal and school accounts are fetched at
  the same time via a thread pool. One account failing (even after
  retries) never blocks or delays the other.
- **Concurrent processing**: emails are summarized/categorized in
  parallel batches instead of one-by-one, since each LLM call is I/O-bound.
- **Resilience**: every fetch and every LLM call has its own timeout and
  exponential backoff retry. A permanently failed email/account is
  recorded, not silently dropped or allowed to crash the run.
- **Persistence**: every run and every processed email is stored in
  SQLite (`digest.db`), so you have execution history over time.

## Quick start (no API key needed)

```bash
pip install -r requirements.txt
python3 main.py
```

This runs with simulated email data and a rule-based mock summarizer,
so you can see the whole pipeline (concurrent fetch → concurrent
process → store → digest) working immediately.

## Using a real LLM (free tier)

1. Get a free Gemini API key: https://aistudio.google.com/apikey
2. `export GEMINI_API_KEY="your-key-here"`
3. Run `python3 main.py` again — it will automatically switch from the
   mock summarizer to real Gemini 2.5 Flash calls.

## Running on a schedule

```bash
python3 scheduler.py
```

Runs once immediately, then automatically at 08:00 and 20:00 daily.

## Going from simulated to real inboxes

Right now `fetcher.py`'s `_simulated_fetch()` generates sample data.
To connect real accounts:

- **Gmail**: use the Gmail API (OAuth2) — replace `_simulated_fetch`
  for the `"personal"` account with a call to
  `users.messages.list` / `users.messages.get`.
- **School (IMAP)**: use Python's built-in `imaplib` to connect to
  your school's mail server and fetch recent messages.

The rest of the pipeline (concurrency, retries, storage, digest
formatting) doesn't need to change — only the fetch function per
account.

## Project structure

```
email_digest_bot/
├── config.py      # settings: accounts, categories, retry/timeout tuning
├── fetcher.py      # concurrent fetch + retry/backoff per account
├── processor.py    # concurrent LLM summarize/categorize + retry/backoff
├── storage.py      # SQLite persistence for emails + run history
├── main.py         # orchestrates one full run + prints digest
├── scheduler.py    # runs main.py automatically twice a day
└── requirements.txt
```
