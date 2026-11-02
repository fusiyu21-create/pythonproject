"""Statistics of the expense tracker (V1): currency conversion, monthly
report, budget check and AA split.

The functions here only calculate and return values; main.py prints them.
Every amount is converted to euros with the fixed rates of config.json.
"""

from decimal import Decimal, ROUND_HALF_UP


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
    # Decimal(str(...)) rounds 0.005 up, as people expect; round() on a float
    # does not always (round(2.675, 2) gives 2.67).
    euros = Decimal(str(amount)) * Decimal(str(rates[currency]))
    return float(euros.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


# ---------- Monthly report and budget (B) ----------
# monthly_report(records, month, config) -> dict
# check_budget(report, budgets) -> list


# ---------- AA split (C) ----------
# aa_split(records, rates) -> dict
