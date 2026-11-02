"""Storage of the expense tracker: read and write records in a CSV file.

Each row of data/records.csv is one Record (see models.py). The columns
are models.CSV_COLUMNS.
"""

import csv
import logging
import os

from models import CSV_COLUMNS, Record

logger = logging.getLogger(__name__)

DEFAULT_PATH = os.path.join("data", "records.csv")
COLUMNS = CSV_COLUMNS  # defined once, in models.py


class StorageError(Exception):
    """Raised when the data file cannot be read, parsed or written."""


def load_records(path=DEFAULT_PATH):
    """Read all records from the CSV file.

    Args:
        path: Path of the CSV file.

    Returns:
        A list of ``Record`` objects in file order. If the file does not
        exist or is empty, returns an empty list.

    Raises:
        StorageError: If the file cannot be read, or a row is invalid.
            The message includes the line number so the user can fix it.
            Bad rows are never skipped silently, because the next save
            would then erase them from the file.
    """
    if not os.path.exists(path):
        logger.info("Data file %s not found, starting with an empty ledger", path)
        return []

    records = []
    try:
        with open(path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    records.append(Record.from_row(row))
                except (ValueError, KeyError, TypeError, AttributeError) as exc:
                    raise StorageError(
                        f"{path}, line {reader.line_num}: invalid record ({exc})"
                    ) from exc
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        raise StorageError(f"Cannot read {path}: {exc}") from exc

    logger.info("Loaded %d records from %s", len(records), path)
    return records


def save_records(records, path=DEFAULT_PATH):
    """Write all records to the CSV file, replacing its previous content.

    The parent folder is created if needed. The write is atomic (temporary
    file + ``os.replace``).

    Args:
        records: Iterable of ``Record`` objects.
        path: Path of the CSV file.

    Raises:
        StorageError: If the file cannot be written.
    """
    folder = os.path.dirname(path)
    tmp_path = path + ".tmp"
    try:
        if folder:
            os.makedirs(folder, exist_ok=True)
        with open(tmp_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=COLUMNS)
            writer.writeheader()
            count = 0
            for record in records:
                writer.writerow(record.to_row())
                count += 1
        os.replace(tmp_path, path)
    except OSError as exc:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise StorageError(f"Cannot write {path}: {exc}") from exc

    logger.info("Saved %d records to %s", count, path)


def next_id(records):
    """Return a new record id: the largest existing id plus one (1 if empty).

    Note: if the record with the highest id is deleted, that id will be
    reused later. This is acceptable for a personal ledger (known limitation).
    """
    return max((r.id for r in records), default=0) + 1


def find_by_id(records, record_id):
    """Return the record whose id equals ``record_id``, or ``None``."""
    for record in records:
        if record.id == record_id:
            return record
    return None
