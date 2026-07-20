"""
Processes raw emails into (summary, category) pairs.

Two things happen here that matter for the "concurrency + reliability"
story:
  1. Multiple emails are summarized IN PARALLEL (batched), not one by one.
  2. Each individual LLM call has its own retry/backoff/timeout, so one
     slow or failed call doesn't stall the whole batch.

If no GEMINI_API_KEY is set, a deterministic mock summarizer is used
instead, so you can exercise the whole pipeline offline.
"""

import random
import time
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass

import config
from fetcher import RawEmail

logger = logging.getLogger("processor")

_client = None
if not config.USE_MOCK_LLM:
    import google.generativeai as genai

    genai.configure(api_key=config.GEMINI_API_KEY)
    _client = genai.GenerativeModel(config.GEMINI_MODEL)


@dataclass
class ProcessedEmail:
    account: str
    subject: str
    summary: str
    category: str
    attempts: int = 0
    duration_seconds: float = 0.0


def _mock_summarize(email: RawEmail) -> tuple[str, str]:
    """Offline stand-in for the LLM call, used when no API key is set."""
    time.sleep(random.uniform(0.1, 0.3))
    lower = email.subject.lower()
    if any(k in lower for k in ["deadline", "exam", "assignment"]):
        category = "Academic"
    elif any(k in lower for k in ["internship", "placement", "google"]):
        category = "Internship/Placement"
    elif any(k in lower for k in ["mentor", "algomaniax", "club"]):
        category = "Club/Volunteering"
    elif any(k in lower for k in ["off", "%", "order", "statement"]):
        category = "Spam/Promotional"
    else:
        category = "Other"
    summary = f"Mock summary: '{email.subject}' from {email.sender}."
    return summary, category


def _real_summarize(email: RawEmail) -> tuple[str, str]:
    prompt = f"""Summarize this email in one sentence and classify it into
exactly one of these categories: {", ".join(config.CATEGORIES)}.

Subject: {email.subject}
From: {email.sender}
Body: {email.body}

Respond in this exact format:
Summary: <one sentence>
Category: <one of the categories above>"""

    response = _client.generate_content(
        prompt,
        request_options={"timeout": config.LLM_TIMEOUT_SECONDS},
    )
    text = response.text.strip()

    summary, category = "Unable to parse", "Other"
    for line in text.splitlines():
        if line.lower().startswith("summary:"):
            summary = line.split(":", 1)[1].strip()
        elif line.lower().startswith("category:"):
            category = line.split(":", 1)[1].strip()
    return summary, category


def _summarize_with_retry(email: RawEmail) -> ProcessedEmail:
    start = time.time()
    attempts = 0
    last_error = None

    while attempts < config.LLM_MAX_RETRIES:
        attempts += 1
        try:
            fn = _mock_summarize if config.USE_MOCK_LLM else _real_summarize
            summary, category = fn(email)
            return ProcessedEmail(
                account=email.account,
                subject=email.subject,
                summary=summary,
                category=category,
                attempts=attempts,
                duration_seconds=time.time() - start,
            )
        except Exception as e:
            last_error = e
            logger.warning(f"LLM call failed (attempt {attempts}) for '{email.subject}': {e}")
            if attempts < config.LLM_MAX_RETRIES:
                backoff = (config.LLM_BACKOFF_BASE ** attempts) + random.uniform(0, 0.5)
                time.sleep(backoff)

    # All retries exhausted -> return a permanent-failure placeholder,
    # but never raise, so one bad email can't crash the whole batch.
    return ProcessedEmail(
        account=email.account,
        subject=email.subject,
        summary=f"[FAILED after {attempts} attempts: {last_error}]",
        category="Other",
        attempts=attempts,
        duration_seconds=time.time() - start,
    )


def process_emails_concurrently(emails: list[RawEmail], max_workers: int = 5) -> list[ProcessedEmail]:
    """Summarize/categorize a batch of emails in parallel."""
    results = []
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = [executor.submit(_summarize_with_retry, e) for e in emails]
        for future in as_completed(futures):
            results.append(future.result())
    return results
