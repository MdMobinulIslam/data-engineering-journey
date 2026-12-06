#!/usr/bin/env python3
"""Module 5 Level 1: resilient CSV report with exceptions and dual logging."""

import csv
import logging
from datetime import date
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
INPUT_CSV = BASE_DIR / "sales_week3_dirty.csv"
OUTPUT_DIR = BASE_DIR / "output"
LOG_FILE = OUTPUT_DIR / "pipeline.log"
REJECTED_CSV = OUTPUT_DIR / "rejected.csv"

COLUMNS = [
    "order_id",
    "order_date",
    "customer_name",
    "item_name",
    "quantity",
    "amount",
    "payment",
    "status",
]
PAYMENTS = {"bkash", "nagad", "rocket", "card", "cash on delivery"}
FAILURE_LIMIT = 0.05


class BadRecordError(Exception):
    """Base exception for any invalid record in the pipeline."""


class MissingFieldError(BadRecordError):
    """Raised when column count is wrong or a required field is empty."""


class BadValueError(BadRecordError):
    """Raised when a field value has an invalid type, date, number, or choice."""


class DuplicateOrderError(BadRecordError):
    """Raised when an order_id was already seen earlier in the dataset."""


def setup_logging(log_path: Path = LOG_FILE) -> logging.Logger:
    """Configure DEBUG file logging and WARNING+ console logging."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("module5.pipeline")
    logger.setLevel(logging.DEBUG)
    logger.handlers.clear()

    file_handler = logging.FileHandler(log_path, mode="w", encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(
        logging.Formatter("%(asctime)s  %(levelname)-8s  %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
    )

    screen_handler = logging.StreamHandler()
    screen_handler.setLevel(logging.WARNING)
    screen_handler.setFormatter(logging.Formatter("   %(levelname)-8s  %(message)s"))

    logger.addHandler(file_handler)
    logger.addHandler(screen_handler)
    return logger


def parse_row(row: list[str], seen_ids: set[str]) -> dict:
    """Validate a single row and return a cleaned dict, or raise BadRecordError."""
    if len(row) != len(COLUMNS):
        raise MissingFieldError(f"expected {len(COLUMNS)} columns, got {len(row)}")

    rec = {col: val.strip() for col, val in zip(COLUMNS, row)}

    if not rec["order_id"]:
        raise MissingFieldError("order_id is empty")
    if not rec["customer_name"]:
        raise MissingFieldError("customer_name is empty")
    if rec["order_id"] in seen_ids:
        raise DuplicateOrderError(f"order_id {rec['order_id']} appears twice")

    try:
        date.fromisoformat(rec["order_date"])
    except ValueError as err:
        raise BadValueError(f"bad date: {rec['order_date']!r}") from err

    try:
        rec["quantity"] = int(rec["quantity"])
    except ValueError as err:
        raise BadValueError(f"quantity is not a whole number: {rec['quantity']!r}") from err
    if rec["quantity"] <= 0:
        raise BadValueError(f"quantity is zero or negative: {rec['quantity']}")

    try:
        rec["amount"] = float(rec["amount"])
    except ValueError as err:
        raise BadValueError(f"amount is not a number: {rec['amount']!r}") from err

    rec["payment"] = rec["payment"].lower()
    if rec["payment"] not in PAYMENTS:
        raise BadValueError(f"unknown payment method: {rec['payment']!r}")

    rec["status"] = rec["status"].lower()
    return rec


def write_rejected(path: Path, rejected: list[tuple[int, str, str]]) -> None:
    """Write rejected rows to CSV with columns line_no, error_type, reason."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["line_no", "error_type", "reason"])
        writer.writerows(rejected)


def print_summary(
    title: str,
    total_rows: int,
    records: list[dict],
    rejected: list[tuple[int, str, str]],
    logger: logging.Logger,
) -> float:
    """Print summary stats, payment totals (excluding cancelled), and failure rate."""
    active_sales = [r for r in records if r["status"] != "cancelled"]
    cancelled_count = len(records) - len(active_sales)

    totals: dict[str, float] = {}
    for rec in active_sales:
        method = rec["payment"]
        totals[method] = round(totals.get(method, 0.0) + rec["amount"], 2)

    grand_total = round(sum(totals.values()), 2)
    failure_rate = (len(rejected) / total_rows) if total_rows else 0.0
    above_limit = failure_rate > FAILURE_LIMIT
    flag = "ABOVE LIMIT - check before publishing" if above_limit else "ok"

    print("=" * 60)
    print(f"  {title}")
    print("=" * 60)
    print(f"  Total rows     : {total_rows}")
    print(f"  Good rows      : {len(records)}  (of which cancelled: {cancelled_count})")
    print(f"  Rejected rows  : {len(rejected)}")
    print(f"  Sales amount   : Tk {grand_total:.2f}   (cancelled not counted)")
    print()
    print("  Rejected")
    for line_no, err_type, reason in rejected:
        print(f"    line {line_no:>3}  {err_type:<20} {reason}")
    print()
    print("  Sales by payment")
    for method in sorted(totals):
        print(f"    {method:<18} Tk {totals[method]:.2f}")
    print()
    print(f"  Failure rate   : {failure_rate:.1%}  (limit 5%) -> {flag}")
    print("=" * 60)

    if above_limit:
        logger.warning(
            "Failure rate %.1f%% exceeds limit %.1f%%",
            failure_rate * 100,
            FAILURE_LIMIT * 100,
        )

    return grand_total


def level_1(input_csv: Path = INPUT_CSV, rejected_csv: Path = REJECTED_CSV) -> float:
    """Execute Level 1 pipeline without crashing on bad rows."""
    logger = setup_logging()
    with input_csv.open("r", encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))

    data_rows = rows[1:]
    records: list[dict] = []
    rejected: list[tuple[int, str, str]] = []
    seen_ids: set[str] = set()

    logger.debug("Level 1 started - %d rows", len(data_rows))

    for line_no, row in enumerate(data_rows, start=2):
        try:
            rec = parse_row(row, seen_ids)
        except BadRecordError as err:
            err_type = type(err).__name__
            reason = str(err)
            rejected.append((line_no, err_type, reason))
            logger.error("Line %d rejected - %s: %s", line_no, err_type, reason)
        else:
            records.append(rec)
            seen_ids.add(rec["order_id"])
            logger.debug("Line %d OK", line_no)

    write_rejected(rejected_csv, rejected)
    return print_summary("Level 1 - ThelaGari week 3", len(data_rows), records, rejected, logger)


if __name__ == "__main__":
    level_1()
