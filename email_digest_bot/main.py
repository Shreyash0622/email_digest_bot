"""
Email Digest Bot - main entry point.

Pipeline for one run:
  1. Fetch from all accounts CONCURRENTLY (fetcher.py)
  2. Process (summarize + categorize) all fetched emails CONCURRENTLY (processor.py)
  3. Persist results + run stats (storage.py)
  4. Print a categorized digest report

Run it directly for a one-off digest:
    python main.py

Run it on a schedule (e.g. every 12 hours) with scheduler.py instead.
"""

import logging
import time
from collections import defaultdict

import config
import storage
from fetcher import fetch_all_accounts_concurrently
from processor import process_emails_concurrently

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(message)s")
logger = logging.getLogger("main")


def run_digest_once():
    storage.init_db()
    run_id = storage.start_run()
    overall_start = time.time()

    logger.info("Fetching accounts concurrently: %s", [a["name"] for a in config.ACCOUNTS])
    fetch_results = fetch_all_accounts_concurrently()

    accounts_ok = sum(1 for r in fetch_results if r.success)
    accounts_failed = sum(1 for r in fetch_results if not r.success)

    all_emails = []
    for r in fetch_results:
        status = "OK" if r.success else f"FAILED ({r.error})"
        logger.info(
            "  [%s] %s - %d email(s), %.2fs, %d attempt(s)",
            r.account, status, len(r.emails), r.duration_seconds, r.attempts,
        )
        all_emails.extend(r.emails)

    if not all_emails:
        logger.warning("No emails fetched from any account this run.")
        processed = []
    else:
        logger.info("Processing %d email(s) concurrently...", len(all_emails))
        processed = process_emails_concurrently(all_emails)

    emails_failed = sum(1 for p in processed if p.summary.startswith("[FAILED"))
    emails_ok = len(processed) - emails_failed

    storage.save_emails(run_id, processed)
    duration = time.time() - overall_start
    storage.finish_run(run_id, duration, accounts_ok, accounts_failed, emails_ok, emails_failed)

    _print_digest(processed, duration, accounts_ok, accounts_failed)


def _print_digest(processed, duration, accounts_ok, accounts_failed):
    print("\n" + "=" * 60)
    print("  EMAIL DIGEST")
    print("=" * 60)
    print(f"Run completed in {duration:.2f}s | Accounts OK: {accounts_ok} | Accounts failed: {accounts_failed}")
    print(f"Emails processed: {len(processed)}\n")

    by_category = defaultdict(list)
    for p in processed:
        by_category[p.category].append(p)

    # Show most actionable categories first
    priority_order = ["Urgent", "Internship/Placement", "Academic", "Club/Volunteering", "Other", "Spam/Promotional"]
    for category in priority_order:
        items = by_category.get(category, [])
        if not items:
            continue
        print(f"--- {category} ({len(items)}) ---")
        for item in items:
            print(f"  [{item.account}] {item.subject}")
            print(f"    -> {item.summary}")
        print()

    print("=" * 60 + "\n")


if __name__ == "__main__":
    run_digest_once()
