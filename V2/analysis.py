"""Analysis of the expense tracker (V2): import of external CSV files,
pie chart and yearly report.

The functions here only read, check and calculate; main.py prints the
results and saves the records.
"""

import csv
import logging
from datetime import date

from models import Record
from storage import StorageError

logger = logging.getLogger(__name__)
logger.addHandler(logging.NullHandler())  # silent until setup_logging() is called

# Columns an imported file must have. note, payer and participants are optional.
REQUIRED_COLUMNS = ["date", "type", "amount", "currency", "category"]


# ---------- CSV import (A) ----------

def _cell(row, column):
    """Return the text of ``column`` in ``row`` without spaces ("" if empty)."""
    return (row.get(column) or "").strip()


def _parse_amount(text):
    """Read an amount written as 12.50, 12,50, 1 234,50, 1,234.50 or 1.234,50."""
    text = "".join(text.split())  # remove every space, also the French "1 234"
    if "," in text and "." in text:
        # Both marks are used: the last one is the decimal mark.
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    else:
        text = text.replace(",", ".")
    return float(text)


def _row_to_record(row, record_id, user_name):
    """Build a Record from one CSV row, or raise ValueError with the reason."""
    for column in REQUIRED_COLUMNS:
        if not _cell(row, column):
            raise ValueError(f"missing {column}")

    day_text = _cell(row, "date")
    try:
        day = date.fromisoformat(day_text)
    except ValueError:
        raise ValueError(f'invalid date "{day_text}"')

    amount_text = _cell(row, "amount")
    try:
        amount = _parse_amount(amount_text)
    except ValueError:
        raise ValueError(f'invalid amount "{amount_text}"')

    # Record checks the type, amount, currency and category itself.
    return Record(
        id=record_id,
        date=day,
        type=_cell(row, "type"),
        amount=amount,
        currency=_cell(row, "currency"),
        category=_cell(row, "category"),
        note=_cell(row, "note"),
        payer=_cell(row, "payer") or user_name,
        participants=(_cell(row, "participants") or user_name).split(";"),
    )


def import_csv(path, start_id, user_name):
    """Read an external CSV file and check it row by row.

    The file needs the columns of REQUIRED_COLUMNS; note, payer and
    participants are optional (payer and participants default to
    ``user_name``). Other columns, such as id, are ignored. The columns can
    be separated by "," or ";", and amounts can use a decimal comma. Wrong
    rows are skipped. Nothing is saved here.

    Returns:
        (new_records, skipped, row_count): the new records get the ids
        start_id, start_id + 1, ...; ``skipped`` is a list of
        (line number in the file, reason), the header being line 1.

    Raises:
        StorageError: If the file cannot be read or a required column is missing.
    """
    new_records = []
    skipped = []
    row_count = 0
    try:
        # utf-8-sig also reads the "CSV UTF-8" files saved by Excel.
        with open(path, newline="", encoding="utf-8-sig") as f:
            # French banks and Excel often separate the columns with ";".
            header = f.readline()
            f.seek(0)
            delimiter = ";" if header.count(";") > header.count(",") else ","
            reader = csv.DictReader(f, delimiter=delimiter)
            # A header such as "Date " or "DATE" is read as "date".
            columns = reader.fieldnames or []  # None if the file is empty
            reader.fieldnames = [name.strip().lower() for name in columns]
            missing = [c for c in REQUIRED_COLUMNS if c not in reader.fieldnames]
            if missing:
                raise StorageError(f"{path}: missing column(s) {', '.join(missing)}")
            for row in reader:
                row_count += 1
                try:
                    record = _row_to_record(row, start_id + len(new_records), user_name)
                except ValueError as exc:
                    skipped.append((reader.line_num, str(exc)))
                else:
                    new_records.append(record)
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        raise StorageError(f"Cannot read {path}: {exc}") from exc

    logger.info("Import %s: %d rows, %d imported, %d skipped",
                path, row_count, len(new_records), len(skipped))
    for line, reason in skipped:
        logger.warning("Import %s: line %d skipped: %s", path, line, reason)
    return new_records, skipped, row_count


# ---------- Pie chart and yearly report (B) ----------
