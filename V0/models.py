"""Data model of the expense tracker: what one record looks like.

A Record is one income or one expense. This module also defines the allowed values (types, currencies, categories) and how a Record is converted to and from one row of records.csv.
"""

import math
from dataclasses import dataclass
from datetime import date

# -- Allowed values(shared with storage.py and main.py)--
RECORD_TYPES = ["expense", "income"]
CURRENCIES = ["EUR", "CNY", "USD", "GBP"]
EXPENSE_CATEGORIES = ["food", "transport", "rent", "shopping", "leisure", "other"]
INCOME_CATEGORIES = ["salary", "scholarship", "gift", "other"]

# Column names of records.csv, in the order they appear in the file.
CSV_COLUMNS = ["id", "date", "type", "amount", "currency", "category", "note", "payer", "participants" ]

@dataclass
class Record:
    """One income or expense.

    Attributes:
        id: Unique number of the record, given by storage.next_id().
        date: Day of the income or expense.
        type: "expense" or "income".
        amount: Positive amount, in ``currency``.
        currency: One of CURRENCIES.
        category: One of EXPENSE_CATEGORIES or INCOME_CATEGORIES,
            depending on ``type``.
        payer: Name of the person who paid.
        participants: Names of everyone who shares this record.
        note: Optional free text.
    """

    id: int
    date: date
    type: str
    amount: float
    currency: str
    category: str
    payer: str
    participants: list
    note: str = ""

    def __post_init__(self):
        """Clean and check the values; raise ValueError if one is invalid."""
        # Clean: remove extra spaces, keep amounts at 2 decimals.
        self.payer = self.payer.strip()
        self.participants = [p.strip() for p in self.participants if p.strip()]
        self.note = self.note.strip()
        self.amount = round(float(self.amount), 2)

        # Check: each rule gives a clear message that main.py can display.
        if self.type not in RECORD_TYPES:
            raise ValueError(f"Type must be expense or income, got '{self.type}'")
        # isfinite refuses "inf" and "nan" (nan <= 0 is False, so it would pass).
        if not math.isfinite(self.amount) or self.amount <= 0:
            raise ValueError(f"Amount must be positive, got {self.amount}")
        if self.currency not in CURRENCIES:
            raise ValueError(f"Unknown currency '{self.currency}'")
        allowed = EXPENSE_CATEGORIES if self.type == "expense" else INCOME_CATEGORIES
        if self.category not in allowed:
            raise ValueError(f"'{self.category}' is not a valid {self.type} category")
        if not self.payer:
            raise ValueError("Payer cannot be empty")
        if not self.participants:
            raise ValueError("There must be at least one participant")

    def __str__(self) -> str:
        """Return one line such as '#3 2026-10-15 expense 60.00 EUR food dinner'."""
        return (f"#{self.id} {self.date} {self.type} "
                f"{self.amount:.2f} {self.currency} {self.category} {self.note}")

    def to_row(self) -> dict:
        """Convert the record to a dict of strings, ready for csv.DictWriter."""
        return {
            "id": str(self.id),
            "date": self.date.isoformat(),
            "type": self.type,
            "amount": f"{self.amount:.2f}",
            "currency": self.currency,
            "category": self.category,
            "note": self.note,
            "payer": self.payer,
            "participants": ";".join(self.participants),
        }
    
    @classmethod
    def from_row(cls, row: dict) -> "Record":
        """Build a Record from one row read by csv.DictReader.
        
        Raises:
            ValueError if a value cannot be converted or is invalid.
        """
        return cls(
            id=int(row["id"]),
            date=date.fromisoformat(row["date"]),
            type=row["type"],
            amount=float(row["amount"]),
            currency=row["currency"],
            category=row["category"],
            note=row["note"],
            payer=row["payer"],
            participants=row["participants"].split(";")
        )
    