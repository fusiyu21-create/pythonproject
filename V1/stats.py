"""Statistics of the expense tracker (V1): currency conversion, monthly
report, budget check and AA split.

The functions here only calculate and return values; main.py prints them.
Every amount is converted to euros with the fixed rates of config.json.
"""

from decimal import Decimal, ROUND_HALF_UP

from models import EXPENSE_CATEGORIES


# ---------- Currency conversion (A) ----------

def to_eur(amount, currency, rates):
    """Convert ``amount`` from ``currency`` to euros, rounded to 2 decimals.

    Args:
        amount: The amount (int or float), in ``currency``.
        currency: A currency code, e.g. "CNY".
        rates: {currency: value of 1 unit in EUR}, for example
            ``load_config()["rates_to_eur"]`` from storage.py.

    Returns:
        The amount in euros, as a float: to_eur(150, "CNY", rates) -> 19.5
        when the CNY rate is 0.13.

    Raises:
        ValueError: If ``rates`` has no rate for ``currency``.
    """
    if currency not in rates:
        raise ValueError(f"No exchange rate for '{currency}'")
    # With floats, round() sometimes rounds 0.005 down: 0.50 GBP x 1.17 = 0.585
    # gives 0.58. Decimal gives 0.59.
    euros = Decimal(str(amount)) * Decimal(str(rates[currency]))
    return float(euros.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


# ---------- Monthly report and budget (B) ----------

def monthly_report(records, month, config):
    """Summarise the money of the user in one month, in euros.

    Only the records paid by ``config["user_name"]`` are counted, and a
    shared record counts for its full amount (simplification of V1, see
    ``aa_split`` for the fair shares).

    Args:
        records: List of ``Record``.
        month: Month as "YYYY-MM".
        config: Settings from ``storage.load_config()``; the keys
            ``user_name`` and ``rates_to_eur`` are used.

    Returns:
        {"month": str, "income": float, "expense": float, "balance": float,
         "by_category": {category: spent}} where by_category only has the
        categories with at least one expense.
    """
    user = config["user_name"]
    rates = config["rates_to_eur"]
    income = Decimal("0")
    expense = Decimal("0")
    by_category = {}
    for r in records:
        if r.payer != user or r.date.strftime("%Y-%m") != month:
            continue
        euros = Decimal(str(to_eur(r.amount, r.currency, rates)))
        if r.type == "income":
            income += euros
        else:
            expense += euros
            by_category[r.category] = by_category.get(r.category, Decimal("0")) + euros
    return {
        "month": month,
        "income": float(income),
        "expense": float(expense),
        "balance": float(income - expense),
        "by_category": {c: float(v) for c, v in by_category.items()},
    }


def check_budget(report, budgets):
    """Return the categories whose spending is above their monthly budget.

    Args:
        report: The dict returned by ``monthly_report``.
        budgets: {category: monthly limit in EUR}.

    Returns:
        A list of (category, spent, limit), in the order of
        EXPENSE_CATEGORIES. Spending equal to the limit is not over it.
    """
    over = []
    for category in EXPENSE_CATEGORIES:
        if category not in budgets or category not in report["by_category"]:
            continue
        spent = report["by_category"][category]
        limit = budgets[category]
        if Decimal(str(spent)) > Decimal(str(limit)):
            over.append((category, spent, limit))
    return over


def budget_rows(report, budgets):
    """Return one row per category for the monthly report table.

    Args:
        report: The dict returned by ``monthly_report``.
        budgets: {category: monthly limit in EUR}.

    Returns:
        A list of (category, spent, limit_or_None, status) with the
        categories that have spending or a budget, in the order of
        EXPENSE_CATEGORIES. ``status`` is "OVER by 13.80", "OK" or "-"
        (no budget for this category).
    """
    rows = []
    for category in EXPENSE_CATEGORIES:
        spent = report["by_category"].get(category, 0.0)
        limit = budgets.get(category)
        if category not in report["by_category"] and limit is None:
            continue
        if limit is None:
            status = "-"
        elif Decimal(str(spent)) > Decimal(str(limit)):
            status = f"OVER by {Decimal(str(spent)) - Decimal(str(limit)):.2f}"
        else:
            status = "OK"
        rows.append((category, spent, limit, status))
    return rows


# ---------- AA split (C) ----------

def _to_cents(euros):
    """Convert a euro amount with at most 2 decimals to an integer of cents."""
    return int((Decimal(str(euros)) * 100).to_integral_value())


def shared_expenses(records):
    """Return the expenses with more than one different participant.

    The list is sorted by date, then id. Income records are never shared.
    """
    shared = [r for r in records
              if r.type == "expense" and len(set(r.participants)) > 1]
    return sorted(shared, key=lambda r: (r.date, r.id))


def aa_split(records, rates):
    """Share every multi-person expense equally and compute who owes whom.

    Each shared expense (see ``shared_expenses``) is converted to euros and
    divided in cents, so the shares always add up to the exact amount; the
    extra cents of an uneven division go to different participants from one
    record to the next (starting point = record id), not always to the same
    person.

    Args:
        records: List of ``Record``.
        rates: {currency: value of 1 unit in EUR}.

    Returns:
        {name: (paid, share, balance)} in euros, in order of first
        appearance. ``balance`` = paid - share: positive means the person
        should receive money, negative means the person should pay. The
        balances add up to 0. Empty dict if nothing is shared.
    """
    cents = {}  # name -> [paid, share]
    for r in shared_expenses(records):
        amount = _to_cents(to_eur(r.amount, r.currency, rates))
        names = list(dict.fromkeys(r.participants))  # unique, keeps the order
        base, extra = divmod(amount, len(names))
        cents.setdefault(r.payer, [0, 0])[0] += amount
        for name in names:
            cents.setdefault(name, [0, 0])[1] += base
        for i in range(extra):
            cents[names[(r.id + i) % len(names)]][1] += 1

    return {name: (paid / 100, share / 100, (paid - share) / 100)
            for name, (paid, share) in cents.items()}
