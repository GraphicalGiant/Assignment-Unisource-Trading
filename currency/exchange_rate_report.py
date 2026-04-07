"""
exchange_rate_report.py
=======================
Fetches today's and yesterday's USD-based exchange rates from the
exchangerate.host API (https://exchangerate.host), calculates percentage
change, flags significant moves, writes a dated CSV report, and logs each run.

Usage
-----
    python exchange_rate_report.py

Outputs
-------
    reports/exchange_rates_YYYYMMDD.csv   — daily snapshot
    logs/exchange_rate.log                — append-only run log

Dependencies
------------
    requests  (pip install requests)
    All other imports are stdlib.

Windows Task Scheduler (Bonus)
-------------------------------
To run this script automatically every morning at 08:00, open an
elevated Command Prompt and run:

    schtasks /Create /SC DAILY /TN "ExchangeRateReport" /TR "python D:/Assignments/Unisource_trading/currency/exchange_rate_report.py" /ST 08:00 /F

Linux / macOS cron equivalent:
    0 8 * * * /usr/bin/python3 /path/to/exchange_rate_report.py
"""

import csv
import logging
import os
import sys
import time
from datetime import date, timedelta

import requests
from dotenv import load_dotenv

load_dotenv()   # loads variables from .env into os.environ

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# Currencies to track. USD is the base; it will show rate = 1.0 vs itself.
# All currencies below are supported by exchangerate.host (including AED).
TARGET_CURRENCIES = ["INR", "AED", "USD", "EUR", "GBP", "BRL", "MXN"]

# A move larger than this (absolute %) is labelled "significant"
SIGNIFICANT_THRESHOLD_PCT = 0.5

# Paths are relative to this script's directory so the script works
# wherever Python is invoked from.
SCRIPT_DIR   = os.path.dirname(os.path.abspath(__file__))
REPORTS_DIR  = os.path.join(SCRIPT_DIR, "reports")
LOGS_DIR     = os.path.join(SCRIPT_DIR, "logs")
LOG_FILE     = os.path.join(LOGS_DIR, "exchange_rate.log")

# exchangerate.host API (supports AED and 170+ currencies)
API_BASE     = "https://api.exchangerate.host"
API_KEY      = os.environ.get("EXCHANGE_RATE_API_KEY", "")

if not API_KEY:
    sys.exit("ERROR: EXCHANGE_RATE_API_KEY not set. Copy .env.example to .env and add your key.")

# ---------------------------------------------------------------------------
# Logging setup — append to the same log file on every run
# ---------------------------------------------------------------------------

os.makedirs(REPORTS_DIR, exist_ok=True)
os.makedirs(LOGS_DIR,    exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),  # persistent log
        logging.StreamHandler(sys.stdout),                # also print to console
    ],
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# API helpers
# ---------------------------------------------------------------------------

def fetch_rates(target_date: date) -> dict:
    """
    Fetch exchange rates from exchangerate.host for a given date.

    Returns a dict mapping currency code → rate (USD as base = 1.0).
    Raises requests.HTTPError on non-200 responses.

    exchangerate.host response format:
        { "quotes": { "USDINR": 93.1, "USDAED": 3.67, ... } }
    Keys are prefixed with the source currency (e.g. "USDINR"),
    so we strip the first 3 characters to get the plain currency code.
    """
    if target_date == date.today():
        url = f"{API_BASE}/live"
    else:
        url = f"{API_BASE}/historical"

    params = {
        "access_key": API_KEY,
        "source":     "USD",
        "currencies": ",".join(c for c in TARGET_CURRENCIES if c != "USD"),
    }
    if target_date != date.today():
        params["date"] = target_date.isoformat()

    logger.info("Fetching rates for %s from %s", target_date, url)

    response = requests.get(url, params=params, timeout=10)
    response.raise_for_status()

    data = response.json()
    if not data.get("success", False):
        raise requests.HTTPError(f"API error: {data.get('error', {}).get('info', 'unknown')}")

    # Strip the 3-char source prefix: "USDINR" -> "INR"
    quotes = data.get("quotes", {})
    rates = {code[3:]: value for code, value in quotes.items()}
    rates["USD"] = 1.0
    return rates


def get_previous_business_date(ref_date: date) -> date:
    """
    Return yesterday's date. Frankfurter skips weekends automatically,
    so we just subtract 1 day — the API will return the last available rate.
    """
    return ref_date - timedelta(days=1)


# ---------------------------------------------------------------------------
# Core logic
# ---------------------------------------------------------------------------

def build_report(today_rates: dict, yesterday_rates: dict) -> list[dict]:
    """
    Compare today's vs yesterday's rates for each target currency and
    return a list of row dicts ready to write to CSV.
    """
    rows = []
    for currency in TARGET_CURRENCIES:
        today_rate     = today_rates.get(currency)
        yesterday_rate = yesterday_rates.get(currency)

        if today_rate is None or yesterday_rate is None:
            # Currency not available from the API for this date
            logger.warning("Rate unavailable for %s — skipping", currency)
            continue

        # Percentage change: positive = currency weakened against USD (more units/USD)
        pct_change = ((today_rate - yesterday_rate) / yesterday_rate) * 100

        significant = "Yes" if abs(pct_change) > SIGNIFICANT_THRESHOLD_PCT else "No"

        rows.append({
            "currency":        currency,
            "today_rate":      round(today_rate,     6),
            "yesterday_rate":  round(yesterday_rate, 6),
            "pct_change":      round(pct_change,     4),
            "significant":     significant,
        })

    return rows


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

def write_csv(rows: list[dict], report_date: date) -> str:
    """Write rows to a dated CSV file and return the file path."""
    filename = f"exchange_rates_{report_date.strftime('%Y%m%d')}.csv"
    filepath = os.path.join(REPORTS_DIR, filename)

    fieldnames = ["currency", "today_rate", "yesterday_rate", "pct_change", "significant"]

    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    return filepath


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    today     = date.today()
    yesterday = get_previous_business_date(today)

    logger.info("=" * 60)
    logger.info("Exchange rate report run started  (date: %s)", today)

    # --- Fetch rates (handle errors individually so one failure doesn't abort) ---
    try:
        today_rates = fetch_rates(today)
        logger.info("Today's rates fetched for %d currencies", len(today_rates))
    except requests.RequestException as exc:
        logger.error("Failed to fetch today's rates: %s", exc)
        sys.exit(1)

    time.sleep(2)   # avoid 429 rate-limit between consecutive API calls

    try:
        yesterday_rates = fetch_rates(yesterday)
        logger.info("Yesterday's rates fetched for %d currencies", len(yesterday_rates))
    except requests.RequestException as exc:
        logger.error("Failed to fetch yesterday's rates: %s", exc)
        sys.exit(1)

    # --- Build report rows ---
    rows = build_report(today_rates, yesterday_rates)
    fetched_currencies = [r["currency"] for r in rows]
    logger.info("Currencies in report: %s", ", ".join(fetched_currencies))

    # --- Identify significant movers ---
    significant = [r["currency"] for r in rows if r["significant"] == "Yes"]
    if significant:
        logger.info("Significant movers (>%.1f%%): %s",
                    SIGNIFICANT_THRESHOLD_PCT, ", ".join(significant))
    else:
        logger.info("No significant movers this run (threshold: %.1f%%)",
                    SIGNIFICANT_THRESHOLD_PCT)

    # --- Write CSV ---
    csv_path = write_csv(rows, today)
    logger.info("CSV report written -> %s", csv_path)

    # --- Print table to console for quick review ---
    header = f"{'Currency':<12} {'Today':>12} {'Yesterday':>12} {'% Change':>10} {'Significant'}"
    print("\n" + header)
    print("-" * len(header))
    for row in rows:
        print(
            f"{row['currency']:<12} "
            f"{row['today_rate']:>12.6f} "
            f"{row['yesterday_rate']:>12.6f} "
            f"{row['pct_change']:>9.4f}%  "
            f"{row['significant']}"
        )
    print()

    logger.info("Run completed successfully.")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
