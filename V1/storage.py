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


# ---------- Settings (config.json, since V1) ----------

def _is_positive_number(value):
    """Return True if ``value`` is a finite int or float greater than 0."""
    # bool is a subclass of int, but "true" is not a valid rate or budget.
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(value) and value > 0


def _read_rates(rates, path):
    """Return a rate for every currency: the valid ones from ``rates``, else the default."""
    result = dict(DEFAULT_CONFIG["rates_to_eur"])
    for currency, rate in rates.items():
        if currency not in CURRENCIES:
            logger.warning("%s: unknown currency '%s' in rates_to_eur, ignored",
                           path, currency)
        elif currency == "EUR" and rate != 1:
            logger.warning("%s: the EUR rate must be 1, using 1.0", path)
        elif not _is_positive_number(rate):
            logger.warning("%s: invalid rate for %s (%r), using the default %.2f",
                           path, currency, rate, result[currency])
        else:
            result[currency] = float(rate)
    for currency in CURRENCIES:
        if currency not in rates:
            logger.warning("%s: no rate for %s, using the default %.2f",
                           path, currency, result[currency])
    return result


def _read_budget(budget, path):
    """Return the valid budgets of ``budget``; a wrong one is replaced by its default.

    Categories that are not in the file have no budget: the file decides
    which categories are watched.
    """
    defaults = DEFAULT_CONFIG["monthly_budget"]
    result = {}
    for category, limit in budget.items():
        if category not in EXPENSE_CATEGORIES:
            logger.warning("%s: unknown expense category '%s' in monthly_budget, "
                           "ignored", path, category)
        elif _is_positive_number(limit):
            result[category] = float(limit)
        elif category in defaults:
            logger.warning("%s: invalid budget for %s (%r), using the default %.2f",
                           path, category, limit, defaults[category])
            result[category] = defaults[category]
        else:
            logger.warning("%s: invalid budget for %s (%r), ignored",
                           path, category, limit)
    return result


def load_config(path=CONFIG_PATH):
    """Read the settings from config.json.

    The program must always be able to start, so this function never
    raises: if the file is missing or is not valid JSON, all the defaults
    of ``DEFAULT_CONFIG`` are used; if only one value is missing or wrong,
    only that value is replaced by its default. Each replacement is
    reported with a warning.

    Args:
        path: Path of the JSON file.

    Returns:
        A new dict with 4 keys:
        ``user_name`` (str): default payer and participant;
        ``base_currency`` (str): always "EUR" in V1;
        ``rates_to_eur`` (dict): {currency: value of 1 unit in EUR},
        with a rate for every currency of models.CURRENCIES;
        ``monthly_budget`` (dict): {expense category: monthly limit in EUR}.
    """
    config = copy.deepcopy(DEFAULT_CONFIG)
    try:
        # utf-8-sig also accepts the BOM that Windows Notepad may add.
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
    except FileNotFoundError:
        logger.warning("Config file %s not found, using the default settings", path)
        return config
    except (OSError, ValueError) as exc:  # ValueError: bad JSON or bad encoding
        logger.warning("Cannot read config file %s (%s), using the default settings",
                       path, exc)
        return config
    if not isinstance(data, dict):
        logger.warning("%s must contain a JSON object {...}, using the default settings",
                       path)
        return config

    for key in data:
        if key not in DEFAULT_CONFIG:
            logger.warning("%s: unknown setting '%s', ignored", path, key)
    for key in DEFAULT_CONFIG:
        if key not in data:
            logger.warning("%s: '%s' is missing, using the default %r",
                           path, key, DEFAULT_CONFIG[key])

    name = data.get("user_name")
    if isinstance(name, str) and name.strip():
        config["user_name"] = name.strip()
    elif "user_name" in data:
        logger.warning("%s: user_name must be a non-empty text, using the default %r",
                       path, config["user_name"])

    # Every statistic of V1 is in euros, so only EUR is accepted for now.
    if "base_currency" in data and data["base_currency"] != "EUR":
        logger.warning("%s: base_currency %r is not supported yet, using 'EUR'",
                       path, data["base_currency"])

    rates = data.get("rates_to_eur")
    if isinstance(rates, dict):
        config["rates_to_eur"] = _read_rates(rates, path)
    elif "rates_to_eur" in data:
        logger.warning("%s: rates_to_eur must be an object {...}, using the default rates",
                       path)

    budget = data.get("monthly_budget")
    if isinstance(budget, dict):
        config["monthly_budget"] = _read_budget(budget, path)
    elif "monthly_budget" in data:
        logger.warning("%s: monthly_budget must be an object {...}, "
                       "using the default budgets", path)

    logger.info("Loaded settings from %s", path)
    return config
