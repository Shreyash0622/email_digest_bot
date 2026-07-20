"""
Fetches emails from multiple accounts CONCURRENTLY.

Each account is fetched independently: if one account's fetch fails
(even after retries), it must not block or delay the other account's
results. This mirrors real distributed-fetch behavior you'd see with
Gmail API + IMAP running side by side.

For now, fetching is SIMULATED with sample data + randomized latency
and occasional failures, so the whole pipeline can be tested without
real credentials. Swap `_simulated_fetch` for a real Gmail API / IMAP
call when you're ready to go live.
"""

import random
import time
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import List

import config

logger = logging.getLogger("fetcher")

# --- Sample data pools, used only in simulation mode ---
_SAMPLE_SUBJECTS_PERSONAL = [
    "Your Amazon order has shipped",
    "Reminder: gym membership renewal",
    "Weekend trip plans?",
    "Your bank statement is ready",
    "50% off - today only!",
]
_SAMPLE_SUBJECTS_SCHOOL = [
    "DBMS Assignment 3 deadline extended",
    "PMP Mentor meeting - reschedule",
    "Placement Cell: Google internship applications open",
    "Mid-sem exam hall ticket available",
    "AlgoManiax weekly contest this Sunday",
]


@dataclass
class RawEmail:
    account: str
    subject: str
    sender: str
    body: str


@dataclass
class FetchResult:
    account: str
    success: bool
    emails: List[RawEmail] = field(default_factory=list)
    error: str = ""
    duration_seconds: float = 0.0
    attempts: int = 0


def _simulated_fetch(account_name: str) -> List[RawEmail]:
    """Pretend to hit an API/IMAP server. Randomly slow or fails."""
    time.sleep(random.uniform(0.3, 1.2))  # simulate network latency

    # ~20% simulated transient failure rate to exercise retry logic
    if random.random() < 0.2:
        raise ConnectionError(f"simulated timeout talking to {account_name} server")

    subjects = (
        _SAMPLE_SUBJECTS_PERSONAL if account_name == "personal" else _SAMPLE_SUBJECTS_SCHOOL
    )
    count = random.randint(3, 5)
    return [
        RawEmail(
            account=account_name,
            subject=subj,
            sender=f"sender{i}@example.com",
            body=f"(simulated body for '{subj}')",
        )
        for i, subj in enumerate(random.sample(subjects, min(count, len(subjects))))
    ]


def fetch_account_with_retry(account: dict) -> FetchResult:
    """Fetch a single account, retrying with exponential backoff on failure."""
    name = account["name"]
    start = time.time()
    attempts = 0
    last_error = ""

    while attempts < config.FETCH_MAX_RETRIES:
        attempts += 1
        try:
            emails = _simulated_fetch(name)
            return FetchResult(
                account=name,
                success=True,
                emails=emails,
                duration_seconds=time.time() - start,
                attempts=attempts,
            )
        except Exception as e:
            last_error = str(e)
            logger.warning(f"[{name}] attempt {attempts} failed: {last_error}")
            if attempts < config.FETCH_MAX_RETRIES:
                backoff = (config.FETCH_BACKOFF_BASE ** attempts) + random.uniform(0, 0.5)
                time.sleep(backoff)

    return FetchResult(
        account=name,
        success=False,
        error=last_error,
        duration_seconds=time.time() - start,
        attempts=attempts,
    )


def fetch_all_accounts_concurrently() -> List[FetchResult]:
    """
    Fetch every configured account in parallel. One account's failure
    (even after exhausting retries) never blocks another account's result.
    """
    results = []
    with ThreadPoolExecutor(max_workers=len(config.ACCOUNTS)) as executor:
        futures = {
            executor.submit(fetch_account_with_retry, acct): acct["name"]
            for acct in config.ACCOUNTS
        }
        for future in as_completed(futures):
            results.append(future.result())
    return results
