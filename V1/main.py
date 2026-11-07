"""Command-line menu of the expense tracker: what the user sees and types.
main.py only talks to the user. It builds Record objects (models.py),
asks storage.py to read and write data/records.csv and the settings, and
asks stats.py for every calculation (monthly report, budget, AA split).
"""

import dataclasses
import math
import os
import re
from datetime import date

from models import (Record, RECORD_TYPES, CURRENCIES,
                    EXPENSE_CATEGORIES, INCOME_CATEGORIES)
from stats import (aa_split, budget_rows, check_budget, monthly_report,
                   shared_expenses, to_eur)
from storage import (StorageError, load_config, load_records, save_records,
                     next_id, find_by_id)

# Next to main.py, so the same file is used wherever the program is started from.
DATA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "data", "records.csv")


# ---------- Small input helpers ----------

def ask_option(question, options):
    """Show numbered options, ask until the user picks one, return it."""
    print(question)
    for i, opt in enumerate(options, 1):
        print(f"{i}. {opt}")

    while True:
        answer = input(">- ")
        try:
            number = int(answer)
        except ValueError:
            print("Please enter a valid number.")
            continue
        if 0 < number <= len(options):
            print(f"Your choice: {options[number - 1]}")
            return options[number - 1]
        print("Invalid choice")


def ask_amount(question):
    """Ask until the user enters a positive number, return it."""
    print(question)
    while True:
        answer = input(">- ")
        try:
            amount = float(answer)
        except ValueError:
            print("Please enter a valid number.")
            continue
        # isfinite refuses "inf" and "nan", which float() accepts.
        if math.isfinite(amount) and round(amount, 2) > 0:
            print(f"Your amount: {amount:.2f}")
            return amount
        print("Please enter a positive number.")


def ask_date(question):
    """Ask until the user enters a valid date, return it (Enter = today)."""
    today = date.today()
    print(f"{question} [{today}] (Enter = today)")
    while True:
        answer = input(">- ").strip()
        if answer == "":
            return today
        try:
            day = date.fromisoformat(answer)
        except ValueError:
            print("Please enter a valid date in YYYY-MM-DD format.")
            continue
        print(f"Your date: {day}")
        return day


def ask_month(question):
    """Ask until the user enters a month as YYYY-MM, return it (Enter = this month)."""
    this_month = date.today().strftime("%Y-%m")
    print(f"{question} (YYYY-MM) [{this_month}] (Enter = this month)")
    while True:
        answer = input(">- ").strip()
        if answer == "":
            return this_month
        if re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", answer):
            return answer
        print("Please enter a valid month in YYYY-MM format, e.g. 2026-10.")


def ask_record_id(records, question):
    """Show all records, ask until the user types an existing id; return that record.

    Return None if there is no record at all.
    """
    if not records:
        print("No records yet.")
        return None

    for record in records:
        print(record)

    while True:
        print(question)
        answer = input(">- ")
        try:
            choice = int(answer)
        except ValueError:
            print("Please enter a valid number.")
            continue
        record = find_by_id(records, choice)
        if record is None:
            print(f"Record #{choice} not found.")
        else:
            return record


def ask_category(record_type):
    """Ask for a category from the list that matches ``record_type``."""
    if record_type == "expense":
        return ask_option("Category", EXPENSE_CATEGORIES)
    return ask_option("Category", INCOME_CATEGORIES)


def ask_payer(default):
    """Ask who paid; pressing Enter keeps ``default``."""
    answer = input(f"Payer [{default}] (Enter = keep): ").strip()
    if answer == "":
        return default
    return answer


def ask_participants(default):
    """Ask who shares the record, names separated by ";".

    Pressing Enter keeps ``default`` (a list of names).
    """
    shown = ";".join(default)
    while True:
        answer = input(f"Participants [{shown}] (separate with ;): ").strip()
        if answer == "":
            return default
        names = []
        for name in answer.split(";"):
            if name.strip():
                names.append(name.strip())
        if names:
            return names
        print("Please enter at least one name.")


# ---------- Menu actions ----------

def ask_record(new_id, user_name):
    """Ask every field in turn and return a new Record with id ``new_id``.

    ``user_name`` (from config.json) is the default payer and participant.
    """
    record_type = ask_option("Type", RECORD_TYPES)
    amount = ask_amount("Amount")
    currency = ask_option("Currency", CURRENCIES)
    category = ask_category(record_type)
    note = input("Note: ").strip()
    day = ask_date("Date")
    payer = ask_payer(user_name)
    participants = ask_participants([user_name])

    return Record(
        id=new_id,
        date=day,
        type=record_type,
        amount=amount,
        currency=currency,
        category=category,
        payer=payer,
        participants=participants,
        note=note,
    )


def list_records(records):
    """Print all records sorted by date, then income/expense totals per currency."""
    if not records:
        print("No records yet.")
        return

    print(" ID  Date        Type        Amount       Category    Note")
    for r in sorted(records, key=lambda r: r.date):
        print(f"{r.id:>3}  {r.date}  {r.type:<8} {r.amount:>9.2f} {r.currency}   "
              f"{r.category:<10}  {r.note}")

    income = {}
    expense = {}
    for r in records:
        if r.type == "income":
            income[r.currency] = income.get(r.currency, 0) + r.amount
        else:
            expense[r.currency] = expense.get(r.currency, 0) + r.amount
    expense_parts = []
    for cur, total in expense.items():
        expense_parts.append(f"{total:.2f} {cur}")
    income_parts = []
    for cur, total in income.items():
        income_parts.append(f"{total:.2f} {cur}")

    print()
    print("Income: ", " | ".join(income_parts) or "0.00")
    print("Expense:", " | ".join(expense_parts) or "0.00")


def edit_record(records, record):
    """Ask which field to change, then change it in this record."""
    print(f"Current: {record}")
    field = ask_option("Which field?", ["type", "amount", "currency", "category",
                                        "date", "note", "payer", "participants"])
    try:
        if field == "type":
            # A new type needs a matching category, so ask both.
            new_type = ask_option("New type", RECORD_TYPES)
            new_category = ask_category(new_type)
            new_record = dataclasses.replace(record, type=new_type,
                                             category=new_category)
        elif field == "amount":
            new_record = dataclasses.replace(record, amount=ask_amount("New amount"))
        elif field == "currency":
            new_record = dataclasses.replace(record,
                                             currency=ask_option("New currency", CURRENCIES))
        elif field == "category":
            new_record = dataclasses.replace(record, category=ask_category(record.type))
        elif field == "date":
            new_record = dataclasses.replace(record, date=ask_date("New date"))
        elif field == "note":
            answer = input(f"New note [{record.note}] (Enter = keep): ").strip()
            if answer == "":
                answer = record.note
            new_record = dataclasses.replace(record, note=answer)
        elif field == "payer":
            new_record = dataclasses.replace(record, payer=ask_payer(record.payer))
        else:
            new_record = dataclasses.replace(
                record, participants=ask_participants(record.participants))
    except ValueError as error:
        print("Invalid choice, the record remains.", error)
        return

    position = records.index(record)
    records[position] = new_record
    print("Updated:", new_record)


def delete_record(records, record):
    """Ask the user to confirm, then remove ``record`` from ``records``."""
    answer = input(f"Delete {record}? (y/n): ")
    choice = answer.strip().lower()
    if choice in ("y", "yes"):
        records.remove(record)
        print("Deleted.")
    else:
        print("Canceled.")


def warn_if_over_budget(records, record, config):
    """Print a warning if ``record`` pushes its category over the monthly budget.

    Only the user's own expenses count, in the month of the record.
    """
    if record.type != "expense" or record.payer != config["user_name"]:
        return
    month = record.date.strftime("%Y-%m")
    when = "this month" if month == date.today().strftime("%Y-%m") else f"in {month}"
    report = monthly_report(records, month, config)
    for category, spent, limit in check_budget(report, config["monthly_budget"]):
        if category == record.category:
            print(f"Warning: {category} budget exceeded {when} "
                  f"({spent:.2f} / {limit:.2f} EUR).")


def show_monthly_report(records, config):
    """Ask for a month, then print income, expense, balance and the budget table."""
    month = ask_month("Month")
    report = monthly_report(records, month, config)
    print(f"\n=== Report for {month} (in EUR) ===")
    print(f"Income:  {report['income']:>9.2f}")
    print(f"Expense: {report['expense']:>9.2f}")
    print(f"Balance: {report['balance']:>9.2f}")

    rows = budget_rows(report, config["monthly_budget"])
    if not rows:
        print("\nNo expenses this month.")
        return
    print(f"\n{'Category':<10} {'Spent':>8} {'Budget':>9}   Status")
    for category, spent, limit, status in rows:
        budget = "-" if limit is None else f"{limit:.2f}"
        print(f"{category:<10} {spent:>8.2f} {budget:>9}   {status}")


def show_aa_split(records, config):
    """Print every shared expense, then what each person paid, owes and balance."""
    rates = config["rates_to_eur"]
    shared = shared_expenses(records)
    if not shared:
        print("No shared expenses yet.")
        return
    split = aa_split(records, rates)
    total = round(sum(paid for paid, _, _ in split.values()), 2)

    print(f"\nShared expenses: {len(shared)} (total {total:.2f} EUR)")
    for r in shared:
        euros = to_eur(r.amount, r.currency, rates)
        print(f"  #{r.id}  {r.note or r.category}  {euros:.2f} EUR  "
              f"paid by {r.payer}  shared by {', '.join(r.participants)}")

    print(f"\n{'Person':<10} {'Paid':>8} {'Share':>8} {'Balance':>9}")
    for name, (paid, share, balance) in split.items():
        if balance > 0:
            hint = "(should receive)"
        elif balance < 0:
            hint = "(should pay)"
        else:
            hint = "(settled)"
        print(f"{name:<10} {paid:>8.2f} {share:>8.2f} {balance:>+9.2f}  {hint}")


def show_menu():
    """Print the main menu."""
    print("\n=== Expense Tracker ===")
    print("1. Add a record")
    print("2. List all records")
    print("3. Edit a record")
    print("4. Delete a record")
    print("5. Monthly report")
    print("6. AA split")
    print("7. Quit")


def save(records):
    """Write ``records`` to the data file; on failure, warn and keep running."""
    try:
        save_records(records, DATA_PATH)
    except StorageError as error:
        print("Warning: the change could not be saved.", error)


def main():
    """Load the settings and records, then show the menu until the user quits."""
    config = load_config()
    try:
        records = load_records(DATA_PATH)
    except StorageError as error:
        print("Cannot open the data file:", error)
        print("Please fix or move the file, then start again.")
        return

    try:
        while True:
            show_menu()
            choice = input("Choose an option: ").strip()
            if choice == "1":
                record = ask_record(next_id(records), config["user_name"])
                records.append(record)
                save(records)
                print("Saved:", record)
                warn_if_over_budget(records, record, config)
            elif choice == "2":
                list_records(records)
            elif choice == "3":
                record = ask_record_id(records, "Record ID to edit")
                if record is not None:
                    edit_record(records, record)
                    save(records)
            elif choice == "4":
                record = ask_record_id(records, "Record ID to delete")
                if record is not None:
                    delete_record(records, record)
                    save(records)
            elif choice == "5":
                show_monthly_report(records, config)
            elif choice == "6":
                show_aa_split(records, config)
            elif choice == "7":
                print("Goodbye!")
                break
            else:
                print("Invalid option. Please choose 1 to 7.")
    except (KeyboardInterrupt, EOFError):
        # Ctrl+C or end of input: leave quietly; changes are already saved.
        print("\nGoodbye!")


if __name__ == "__main__":
    main()
