"""Command-line menu of the expense tracker: what the user sees and types.
main.py only talks to the user. It builds Record objects (models.py)
and asks storage.py to read and write data/records.csv.
"""

import dataclasses
import math
import os
from datetime import date

from models import (Record, RECORD_TYPES, CURRENCIES,
                    EXPENSE_CATEGORIES, INCOME_CATEGORIES)
from storage import (StorageError, load_records, save_records,
                     next_id, find_by_id)

USER_NAME = "Erica"            # Default payer and participant.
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

def ask_record(new_id):
    """Ask every field in turn and return a new Record with id ``new_id``."""
    record_type = ask_option("Type", RECORD_TYPES)
    amount = ask_amount("Amount")
    currency = ask_option("Currency", CURRENCIES)
    category = ask_category(record_type)
    note = input("Note: ").strip()
    day = ask_date("Date")
    payer = ask_payer(USER_NAME)
    participants = ask_participants([USER_NAME])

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
    answer = input(f"Delete {record}? (yes/no): ")
    choice = answer.strip().lower()
    if choice in ("y", "yes"):
        records.remove(record)
        print("Deleted.")
    else:
        print("Canceled.")


def manage_record(records):
    """Let the user pick a record, then delete or edit it."""
    record = ask_record_id(records, "Record ID")
    if record is None:
        return
    action = ask_option("What do you want to do?", ["delete", "edit", "cancel"])
    if action == "delete":
        delete_record(records, record)
    elif action == "edit":
        edit_record(records, record)


def show_menu():
    """Print the main menu."""
    print("\n=== Expense Tracker ===")
    print("1. Add a record")
    print("2. List all records")
    print("3. Manage a record (edit / delete)")
    print("4. Quit")


def save(records):
    """Write ``records`` to the data file; on failure, warn and keep running."""
    try:
        save_records(records, DATA_PATH)
    except StorageError as error:
        print("Warning: the change could not be saved.", error)


def main():
    """Load the records, then show the menu until the user quits."""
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
                record = ask_record(next_id(records))
                records.append(record)
                save(records)
                print("Saved:", record)
            elif choice == "2":
                list_records(records)
            elif choice == "3":
                manage_record(records)
                save(records)
            elif choice == "4":
                print("Goodbye!")
                break
            else:
                print("Invalid option. Please choose 1 to 4.")
    except (KeyboardInterrupt, EOFError):
        # Ctrl+C or end of input: leave quietly; changes are already saved.
        print("\nGoodbye!")


if __name__ == "__main__":
    main()

