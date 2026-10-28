# Expense Tracker — V0

A small command-line program to record shared expenses and income.

## Files

| File | Owner | What it does |
|------|-------|--------------|
| `models.py` | A | The `Record` class and the allowed types, currencies and categories |
| `storage.py` | B | Reads and writes `data/records.csv` *(not uploaded yet)* |
| `main.py` | Erica | The menu: everything the user sees and types |
| `test_main.py` | Erica | Tests for `main.py` |

## Requirements

Python 3.7 or later. No other library is needed.

## How to run

From inside the `V0/` folder:

```
python main.py
```

Until `storage.py` is ready, `main.py` starts with two sample records and
nothing is saved when you quit.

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
python -m unittest test_main -v
```

## When `storage.py` arrives

1. Delete the temporary `next_id` and `find_by_id` functions in `main.py`.
2. Remove the `#` from the `from storage import ...` line.
3. Replace the sample records in `main()` with `records = load_all(DATA_PATH)`.
4. Remove the `#` from the `save_all(records, DATA_PATH)` lines.
5. Run the tests again.
