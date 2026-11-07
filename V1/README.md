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
# Expense Tracker - V1

V1 = V0 + statistics. Everything of V0 still works; the menu has two new
items (monthly report, AA split) and the calculations are in `stats.py`.

## Requirements
Python 3.7 or later. No other library is needed.

## Run
```bash
cd v1
python main.py
```
Records are saved to `data/records.csv` after every add, edit and delete.
The settings are read from `config.json` (same folder).

## Menu
```
1. Add a record        5. Monthly report
2. List all records    6. AA split
3. Edit a record       7. Quit
4. Delete a record
```

## What is new compared with V0
- **Currency conversion** to euros with the fixed rates of `config.json`.
- **Monthly report** (5): income, expense and balance of a month, expenses
  per category, and "spent / budget" for each category.
- **Budget warning**: after adding an expense, a warning is printed if its
  category is over the monthly budget.
- **AA split** (6): all expenses with several participants are shared
  equally; for each person: paid, share, balance (+ = should receive,
  - = should pay). The shares are computed in cents and always add up to
  the exact amount.
- **config.json**: user name, exchange rates, monthly budgets. If the file
  is missing or wrong, default values are used and a warning is printed.
- Menu: "Manage a record" of V0 is split into "Edit" (3) and "Delete" (4).

## config.json
```json
{
  "user_name": "Erica",
  "base_currency": "EUR",
  "rates_to_eur": {"EUR": 1.0, "CNY": 0.13, "USD": 0.92, "GBP": 1.17},
  "monthly_budget": {"food": 300, "transport": 40, "leisure": 80}
}
```
The rates are examples: update them before real use.

## Files
| File | Role |
|---|---|
| `main.py` | menu and dialogue with the user |
| `models.py` | `Record` class, allowed values, input checks |
| `storage.py` | read / write `records.csv` and `config.json` |
| `stats.py` | conversion, monthly report, budget check, AA split |
| `test_*.py` | unit tests |

## Tests
```bash
cd v1
python -m unittest -v
```

## Known limitations
- The monthly report counts a shared expense for its full amount for the
  person who paid it (the fair shares are only in the AA split).
- The AA split shows who is owed or owes how much, not who pays whom
  (planned for V2) and it cannot record that a debt was paid back.
- Exchange rates are fixed, also for old records.
