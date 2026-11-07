"""Storage of the expense tracker: read and write records in a CSV file.

Each row of data/records.csv is one Record (see models.py). The columns
are models.CSV_COLUMNS. Since V1 this module also reads the settings
(user name, exchange rates, budgets) from config.json.
"""

import copy
import csv
import json
import logging
import math
import os

from models import CSV_COLUMNS, CURRENCIES, EXPENSE_CATEGORIES, Record

logger = logging.getLogger(__name__)

DEFAULT_PATH = os.path.join("data", "records.csv")
COLUMNS = CSV_COLUMNS  # defined once, in models.py

# Next to storage.py, so the same file is used wherever the program is started from.
CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "config.json")

# Used when config.json is missing, or for each value in it that is wrong.
DEFAULT_CONFIG = {
    "user_name": "Erica",
    "base_currency": "EUR",
    "rates_to_eur": {"EUR": 1.0, "CNY": 0.13, "USD": 0.92, "GBP": 1.17},
    "monthly_budget": {"food": 300.0, "transport": 40.0, "leisure": 80.0},
}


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


# ---------- Settings (config.json) ----------

def _is_positive_number(value):
    """Return True if ``value`` is a finite number greater than 0."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False  # True/False are ints in Python, but not valid numbers here
    try:
        return math.isfinite(value) and value > 0
    except OverflowError:  # an integer too large for a float
        return False


def load_config(path=CONFIG_PATH):
    """Read the settings from config.json.

    If the file is missing or is not valid JSON, all the default settings
    are used. If only some values are missing or wrong, only those values
    are replaced by their default. Each time, a warning is printed: the
    program never stops because of this file.

    Args:
        path: Path of the JSON file.

    Returns:
        A dict with the same 4 keys as DEFAULT_CONFIG. ``rates_to_eur`` has
        a rate for every currency of CURRENCIES. ``monthly_budget`` only has
        the categories written in the file. ``base_currency`` is always
        "EUR" in V1.
    """
    config = copy.deepcopy(DEFAULT_CONFIG)
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        print(f"Warning: {path} not found, using the default settings.")
        return config
    except (OSError, ValueError) as exc:  # ValueError: invalid JSON
        print(f"Warning: cannot read {path} ({exc}), using the default settings.")
        return config
    if not isinstance(data, dict):
        print(f"Warning: {path} is not a JSON object, using the default settings.")
        return config

    name = data.get("user_name")
    if isinstance(name, str) and name.strip():
        config["user_name"] = name.strip()
    else:
        print(f"Warning: user_name is missing or empty, using '{config['user_name']}'.")

    if data.get("base_currency", "EUR") != "EUR":
        print("Warning: V1 only works in EUR, base_currency set to EUR.")

    rates = data.get("rates_to_eur")
    if not isinstance(rates, dict):
        rates = {}
    for currency in CURRENCIES:
        if currency == "EUR":
            continue  # 1 EUR is always 1 EUR
        rate = rates.get(currency)
        if _is_positive_number(rate):
            config["rates_to_eur"][currency] = float(rate)
        else:
            print(f"Warning: rate for {currency} is missing or invalid, "
                  f"using {config['rates_to_eur'][currency]}.")

    budgets = data.get("monthly_budget")
    if isinstance(budgets, dict):
        defaults = config["monthly_budget"]
        config["monthly_budget"] = {}
        for category, limit in budgets.items():
            if category in EXPENSE_CATEGORIES and _is_positive_number(limit):
                config["monthly_budget"][category] = float(limit)
            elif category in defaults:
                print(f"Warning: budget for {category} is invalid, "
                      f"using {defaults[category]}.")
                config["monthly_budget"][category] = defaults[category]
            else:
                print(f"Warning: budget '{category}': {limit} is invalid, ignored.")
    else:
        print("Warning: monthly_budget is missing or invalid, "
              "using the default budgets.")

    return config
