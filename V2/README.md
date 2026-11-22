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
