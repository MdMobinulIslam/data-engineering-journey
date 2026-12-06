#!/usr/bin/env python3
"""Module 5 Level 2 & Level 3: class-based ETL pipeline with retry and JSON loader."""

import csv
import json
import time
from abc import ABC, abstractmethod
from pathlib import Path

from robust_report import (
    BadRecordError,
    COLUMNS,
    INPUT_CSV,
    OUTPUT_DIR,
    REJECTED_CSV,
    parse_row,
    print_summary,
    setup_logging,
    write_rejected,
)

CLEAN_CSV = OUTPUT_DIR / "orders_week3_clean.csv"
CLEAN_JSON = OUTPUT_DIR / "orders_week3_clean.json"


class Extractor(ABC):
    """Abstract base class for extractors."""

    def __init__(self, source: Path) -> None:
        self.source = source
        self.rows_read = 0

    @abstractmethod
    def extract(self) -> list[tuple[int, list[str]]]:
        """Return (line_no, row) pairs."""


class Transformer(ABC):
    """Abstract base class for transformers."""

    def __init__(self) -> None:
        self.rejected: list[tuple[int, str, str]] = []

    @abstractmethod
    def transform(self, rows: list[tuple[int, list[str]]]) -> list[dict]:
        """Transform raw rows into cleaned record dictionaries."""


class Loader(ABC):
    """Abstract base class for loaders."""

    def __init__(self, target: Path) -> None:
        self.target = target
        self.rows_written = 0

    @abstractmethod
    def load(self, records: list[dict]) -> None:
        """Write records to target destination."""


class CsvExtractor(Extractor):
    """Reads CSV rows and returns (line_no, row) pairs."""

    def extract(self) -> list[tuple[int, list[str]]]:
        """Extract data rows after header and set rows_read."""
        with self.source.open("r", encoding="utf-8", newline="") as fh:
            rows = list(csv.reader(fh))
        data = [(line_no, row) for line_no, row in enumerate(rows[1:], start=2)]
        self.rows_read = len(data)
        return data


class WeekTransformer(Transformer):
    """Applies Level 1 validation rules while tracking seen_ids and rejected rows."""

    def __init__(self) -> None:
        super().__init__()
        self.seen_ids: set[str] = set()
        self.logger = setup_logging()

    def transform(self, rows: list[tuple[int, list[str]]]) -> list[dict]:
        """Validate rows using parse_row and return valid records."""
        self.rejected = []
        good: list[dict] = []
        for line_no, row in rows:
            try:
                rec = parse_row(row, self.seen_ids)
            except BadRecordError as err:
                err_type = type(err).__name__
                reason = str(err)
                self.rejected.append((line_no, err_type, reason))
                self.logger.error("Line %d rejected - %s: %s", line_no, err_type, reason)
            else:
                good.append(rec)
                self.seen_ids.add(rec["order_id"])
        return good


class CsvLoader(Loader):
    """Writes clean records to orders_week3_clean.csv."""

    def load(self, records: list[dict]) -> None:
        """Write good order records to CSV."""
        self.target.parent.mkdir(parents=True, exist_ok=True)
        with self.target.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(records)
        self.rows_written = len(records)


class RejectLoader(Loader):
    """Writes rejected rows to rejected.csv."""

    def load(self, records: list[dict]) -> None:
        """Write rejected tuples to CSV."""
        write_rejected(self.target, records)  # type: ignore[arg-type]
        self.rows_written = len(records)


class Pipeline:
    """Composed pipeline coordinating extractor, transformer, loaders, and reject_loader."""

    def __init__(
        self,
        extractor: Extractor,
        transformer: Transformer,
        loaders: list[Loader],
        reject_loader: Loader,
    ) -> None:
        self.extractor = extractor
        self.transformer = transformer
        self.loaders = loaders
        self.reject_loader = reject_loader

    def run(self) -> list[dict]:
        """Execute extract, transform, load good records, and load rejected records."""
        rows = self.extractor.extract()
        records = self.transformer.transform(rows)
        for loader in self.loaders:
            loader.load(records)
        self.reject_loader.load(self.transformer.rejected)  # type: ignore[arg-type]
        return records


def level_2() -> float:
    """Run Level 2 pipeline and print summary."""
    logger = setup_logging()
    pipeline = Pipeline(
        extractor=CsvExtractor(INPUT_CSV),
        transformer=WeekTransformer(),
        loaders=[CsvLoader(CLEAN_CSV)],
        reject_loader=RejectLoader(REJECTED_CSV),
    )
    records = pipeline.run()
    return print_summary(
        "Level 2 - same job, built from classes",
        pipeline.extractor.rows_read,
        records,
        pipeline.transformer.rejected,
        logger,
    )


class TransientError(Exception):
    """Raised for temporary extraction errors that may succeed on retry."""


class FlakyCsvExtractor(CsvExtractor):
    """Fails the first fail_times calls to extract() with TransientError."""

    def __init__(self, source: Path, fail_times: int = 2) -> None:
        super().__init__(source)
        self.fail_times = fail_times
        self.calls = 0

    def extract(self) -> list[tuple[int, list[str]]]:
        """Raise TransientError on initial attempts, then delegate to CsvExtractor."""
        self.calls += 1
        if self.calls <= self.fail_times:
            raise TransientError("network drive not available")
        return super().extract()


class RetryingExtractor(Extractor):
    """Wraps an inner Extractor and retries TransientError with exponential backoff."""

    def __init__(self, inner: Extractor, tries: int = 4, base: float = 0.1) -> None:
        super().__init__(inner.source)
        self.inner = inner
        self.tries = tries
        self.base = base
        self.logger = setup_logging()

    def extract(self) -> list[tuple[int, list[str]]]:
        """Call inner.extract() with 0.1s, 0.2s, 0.4s... backoff up to tries attempts."""
        for attempt in range(1, self.tries + 1):
            try:
                data = self.inner.extract()
                self.rows_read = self.inner.rows_read
                return data
            except TransientError as err:
                if attempt == self.tries:
                    raise
                delay = self.base * (2 ** (attempt - 1))
                self.logger.warning(
                    "Attempt %d failed (%s) - retrying in %.1f s",
                    attempt,
                    err,
                    delay,
                )
                time.sleep(delay)
        raise TransientError("Retry attempts exhausted")


class JsonLoader(Loader):
    """Writes clean records to a JSON file."""

    def load(self, records: list[dict]) -> None:
        """Write good records as formatted JSON."""
        self.target.parent.mkdir(parents=True, exist_ok=True)
        with self.target.open("w", encoding="utf-8") as fh:
            json.dump(records, fh, indent=2, ensure_ascii=False)
        self.rows_written = len(records)


def level_3() -> None:
    """Run Level 3 with RetryingExtractor(FlakyCsvExtractor(...)) and CsvLoader + JsonLoader."""
    flaky = FlakyCsvExtractor(INPUT_CSV, fail_times=2)
    retrying = RetryingExtractor(flaky, tries=4, base=0.1)
    pipeline = Pipeline(
        extractor=retrying,
        transformer=WeekTransformer(),
        loaders=[CsvLoader(CLEAN_CSV), JsonLoader(CLEAN_JSON)],
        reject_loader=RejectLoader(REJECTED_CSV),
    )
    records = pipeline.run()
    print(
        f"  Level 3: {retrying.rows_read} rows read after {flaky.calls} attempts, "
        f"{len(records)} good rows"
    )


if __name__ == "__main__":
    level_2()
    print()
    level_3()
