# Expense Tracker — V0

A small command-line program to record shared expenses and income.

## Files

| File | Owner | What it does |
|------|-------|--------------|
| `models.py` | A | The `Record` class and the allowed types, currencies and categories |
| `storage.py` | B | Reads and writes `data/records.csv` |
| `main.py` | Erica | The menu: everything the user sees and types |
| `test_main.py` | Erica | Tests for `main.py` |
| `test_storage.py` | B | Tests for `storage.py` |

## Requirements

Python 3.7 or later. No other library is needed.

## How to run

From inside the `V0/` folder:

```
python main.py
```

Records are saved to `data/records.csv` after every add, edit and delete,
so they are still there the next time you start the program. The file and
its folder are created automatically the first time you save.

If a line of `records.csv` is invalid, the program stops with a message
giving the line number, so you can fix the file. Bad lines are never
skipped silently, because the next save would erase them.

## Menu

```
1. Add a record
2. List all records
3. Manage a record (edit / delete)
4. Quit
```

- **Add a record**: asks for type, amount, currency, category, note, date,
  payer and participants. Press Enter to accept the default shown in `[ ]`
  (today's date, payer `Erica`, participants `Erica`).
  Participants are separated with `;`, e.g. `Erica;Leo;Mia`.
- **List all records**: shows all records sorted by date, then the total
  income and expense for each currency.
- **Manage a record**: first choose a record by its ID, then choose
  `delete`, `edit` or `cancel`.
  - Delete asks for confirmation (`yes` / `no`).
  - Edit can change 8 fields: type, amount, currency, category, date, note,
    payer, participants. The ID cannot be changed. Changing the type also
    asks for a new category.

Allowed values (from `models.py`):

- Type: `expense`, `income`
- Currency: `EUR`, `CNY`, `USD`, `GBP`
- Expense categories: `food`, `transport`, `rent`, `shopping`, `leisure`, `other`
- Income categories: `salary`, `scholarship`, `gift`, `other`

## Tests

From inside the `V0/` folder:

```
python -m unittest -v
```

This runs `test_main.py` and `test_storage.py`.
