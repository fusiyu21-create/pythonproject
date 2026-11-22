# Analysis of the expense tracker (V2): import of external CSV files, pie chart and yearly report.

# The functions here only read, check and calculate; main.py prints the results and saves the records.

import csv
import importlib
import logging
import os
import re
from datetime import date

from models import Record
from stats import monthly_report
from storage import StorageError

logger = logging.getLogger(__name__)
logger.addHandler(logging.NullHandler())  # silent until setup_logging() is called

# Columns an imported file must have. note, payer and participants are optional.
REQUIRED_COLUMNS = ["date", "type", "amount", "currency", "category"]


# CSV import (A) 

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


#  Pie chart and yearly report (B) 

# The charts are written here, next to the code (folder created when needed).
REPORTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reports")


def check_month(text):
    """Return ``text`` if it is a month written YYYY-MM, else raise ValueError."""
    text = str(text).strip()
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", text):
        raise ValueError("month must be YYYY-MM, e.g. 2026-10")
    return text


def check_year(text):
    """Return the year as an int if ``text`` has 4 digits, else raise ValueError."""
    text = str(text).strip()
    if not re.fullmatch(r"\d{4}", text):
        raise ValueError("year must have 4 digits, e.g. 2026")
    return int(text)


def _import(name):
    """Import a third-party module only when a feature needs it.

    pandas and matplotlib are loaded here, not at the top of the file, so the
    CSV import and the menu still work when they are not installed.

    Raises:
        RuntimeError: If the module is not installed.
    """
    try:
        return importlib.import_module(name)
    except ImportError as exc:
        raise RuntimeError(
            f"{name} is needed for this feature: pip install -r requirements.txt"
        ) from exc


def _pyplot():
    """Return matplotlib.pyplot, set up to draw into files (no window)."""
    _import("matplotlib").use("Agg")
    return _import("matplotlib.pyplot")


def _save_figure(plt, fig, path):
    """Save ``fig`` as a PNG file, close it, and return ``path``.

    Raises:
        StorageError: If the folder or the file cannot be written.
    """
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        fig.savefig(path, dpi=150, bbox_inches="tight")
    except OSError as exc:
        raise StorageError(f"Cannot write {path}: {exc}") from exc
    finally:
        plt.close(fig)  # always free the figure, also after an error
    return path


def save_pie_chart(records, month, config, out_dir=REPORTS_DIR):
    """Draw the expenses of one month, by category, as a pie chart (PNG).

    The amounts are the ones of ``stats.monthly_report`` (expenses paid by
    the user, in euros), so the chart always agrees with the monthly report.
    The file is ``<out_dir>/<month>_categories.png``.

    Args:
        records: List of ``Record``.
        month: Month as "YYYY-MM".
        config: Settings from ``storage.load_config()``.
        out_dir: Folder of the PNG file.

    Returns:
        The path of the PNG file.

    Raises:
        ValueError: If ``month`` is not YYYY-MM, or there is no expense in it.
        RuntimeError: If matplotlib is not installed.
        StorageError: If the file cannot be written.
    """
    month = check_month(month)
    report = monthly_report(records, month, config)
    spent = sorted(report["by_category"].items(), key=lambda item: item[1],
                   reverse=True)
    if not spent:
        raise ValueError(f"no expenses in {month}")

    plt = _pyplot()
    fig, ax = plt.subplots(figsize=(7, 4.5))
    wedges, _ = ax.pie([value for _, value in spent], startangle=90,
                       counterclock=False,
                       wedgeprops={"edgecolor": "white", "linewidth": 1})
    # The legend gives the name and the amount, so small slices need no label.
    total = report["expense"]
    ax.legend(wedges,
              [f"{name}  {value:.2f} EUR  ({value / total:.0%})"
               for name, value in spent],
              title="Category", loc="center left", bbox_to_anchor=(1.0, 0.5),
              frameon=False)
    ax.set_title(f"Expenses {month}: {total:.2f} EUR")

    path = _save_figure(plt, fig, os.path.join(out_dir, f"{month}_categories.png"))
    logger.info("Saved pie chart %s", path)
    return path


def yearly_report(records, year, config):
    """Return the income, expense and balance of every month of a year.

    The numbers come from ``stats.monthly_report`` (money paid by the user,
    in euros). The table runs from the first to the last month that has a
    record, so a month without any record in between is shown with zeros.

    Args:
        records: List of ``Record``.
        year: The year, as an int.
        config: Settings from ``storage.load_config()``.

    Returns:
        A pandas DataFrame indexed by month ("2026-10") with the columns
        income, expense and balance. It is empty if the year has no record.

    Raises:
        RuntimeError: If pandas is not installed.
    """
    pd = _import("pandas")
    user = config["user_name"]
    months = {r.date.month for r in records
              if r.date.year == year and r.payer == user}
    rows = {}
    if months:
        for number in range(min(months), max(months) + 1):
            month = f"{year}-{number:02d}"
            report = monthly_report(records, month, config)
            rows[month] = {"income": report["income"],
                           "expense": report["expense"],
                           "balance": report["balance"]}
    table = pd.DataFrame.from_dict(rows, orient="index",
                                   columns=["income", "expense", "balance"])
    table.index.name = "month"
    return table


def yearly_totals(table):
    """Return {"income", "expense", "balance"}: the column sums of the table."""
    return {column: round(float(table[column].sum()), 2)
            for column in ("income", "expense", "balance")}


def format_yearly_table(table, year):
    """Return the yearly table as text: one line per month, then the Total.

    Example:
        === Report for 2026 (in EUR) ===
        Month     Income   Expense   Balance
        2026-09   500.00    410.20     89.80
        Total     500.00    410.20     89.80
    """
    lines = [f"=== Report for {year} (in EUR) ===",
             f"{'Month':<7}{'Income':>9}{'Expense':>10}{'Balance':>10}"]
    if table.empty:
        lines.append(f"No records in {year}.")
        return "\n".join(lines)
    for month, row in table.iterrows():
        lines.append(f"{month:<7}{row['income']:>9.2f}"
                     f"{row['expense']:>10.2f}{row['balance']:>10.2f}")
    totals = yearly_totals(table)
    lines.append(f"{'Total':<7}{totals['income']:>9.2f}"
                 f"{totals['expense']:>10.2f}{totals['balance']:>10.2f}")
    return "\n".join(lines)


def save_line_chart(records, year, config, out_dir=REPORTS_DIR):
    """Draw the expense of every month of a year as a line chart (PNG).

    The file is ``<out_dir>/<year>_monthly.png``; the months are those of
    ``yearly_report``.

    Returns:
        The path of the PNG file.

    Raises:
        ValueError: If the year has no record.
        RuntimeError: If pandas or matplotlib is not installed.
        StorageError: If the file cannot be written.
    """
    table = yearly_report(records, year, config)
    if table.empty:
        raise ValueError(f"no records in {year}")

    plt = _pyplot()
    fig, ax = plt.subplots(figsize=(8, 4.5))
    positions = list(range(len(table)))
    ax.plot(positions, table["expense"], marker="o")
    for x, value in zip(positions, table["expense"]):
        ax.annotate(f"{value:.0f}", (x, value), textcoords="offset points",
                    xytext=(0, 8), ha="center", fontsize=8)
    ax.set_xticks(positions)
    ax.set_xticklabels(table.index, rotation=45, ha="right")
    ax.set_ylim(0, max(float(table["expense"].max()) * 1.15, 1.0))  # room for the labels
    ax.set_ylabel("EUR")
    ax.set_title(f"Monthly expenses {year}")
    ax.grid(axis="y", alpha=0.3)

    path = _save_figure(plt, fig, os.path.join(out_dir, f"{year}_monthly.png"))
    logger.info("Saved line chart %s", path)
    return path
