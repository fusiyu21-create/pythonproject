"""Unit tests for the CSV import of analysis.py. Run from the V2 folder:
    python -m unittest discover tests -v
"""

import os
import tempfile
import unittest
from datetime import date

import analysis
from storage import StorageError

# Line 1 is the header, so the wrong rows are on lines 4 and 6.
BANK_CSV = """date,type,amount,currency,category,note,payer,participants
2026-11-02,expense,12.50,EUR,food,lunch,,
2026-11-03,income,500,EUR,salary,job,Erica,Erica
31/02/2026,expense,8,EUR,transport,metro,,
2026-11-05,expense,60,EUR,food,dinner,Erica,Erica;Tom;Lina
2026-11-06,expense,,EUR,food,coffee,,
"""


class ImportCsvTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = os.path.join(self.tmp.name, "bank.csv")

    def run_import(self, text, encoding="utf-8"):
        """Write ``text`` to the test file and import it with start_id 10."""
        with open(self.path, "w", encoding=encoding, newline="") as f:
            f.write(text)
        return analysis.import_csv(self.path, 10, "Erica")

    def test_good_rows_are_imported_wrong_rows_skipped(self):
        records, skipped, row_count = self.run_import(BANK_CSV)
        self.assertEqual(row_count, 5)
        self.assertEqual([r.id for r in records], [10, 11, 12])
        self.assertEqual(records[0].date, date(2026, 11, 2))
        self.assertEqual(records[2].participants, ["Erica", "Tom", "Lina"])
        self.assertEqual(skipped, [(4, 'invalid date "31/02/2026"'),
                                   (6, "missing amount")])

    def test_empty_payer_and_participants_use_user_name(self):
        records, _, _ = self.run_import(BANK_CSV)
        self.assertEqual(records[0].payer, "Erica")
        self.assertEqual(records[0].participants, ["Erica"])

    def test_record_checks_give_the_reason(self):
        text = ("date,type,amount,currency,category\n"
                "2026-11-02,expense,abc,EUR,food\n"
                "2026-11-02,expense,-5,EUR,food\n"
                "2026-11-02,expense,5,JPY,food\n"
                "2026-11-02,expense,5,EUR,salary\n")
        records, skipped, _ = self.run_import(text)
        self.assertEqual(records, [])
        reasons = [reason for _, reason in skipped]
        self.assertEqual(reasons[0], 'invalid amount "abc"')
        self.assertIn("positive", reasons[1])
        self.assertIn("JPY", reasons[2])
        self.assertIn("salary", reasons[3])

    def test_optional_and_extra_columns(self):
        # No note/payer/participants; an id column is ignored.
        text = ("id,date,type,amount,currency,category\n"
                "99,2026-11-02,expense,5,EUR,food\n")
        records, skipped, _ = self.run_import(text)
        self.assertEqual(skipped, [])
        self.assertEqual(records[0].id, 10)
        self.assertEqual(records[0].note, "")

    def test_amount_formats(self):
        for text, amount in [("12.50", 12.5), ("12,50", 12.5), ("1 234,50", 1234.5),
                             ("1 234,50", 1234.5), ("1,234.50", 1234.5),
                             ("1.234,50", 1234.5), ("-3", -3)]:
            self.assertEqual(analysis._parse_amount(text), amount, msg=text)
        with self.assertRaises(ValueError):
            analysis._parse_amount("12 EUR")

    def test_french_bank_file(self):
        # ";" between columns, decimal comma, header with capitals and spaces,
        # participants in quotes because they contain ";".
        text = ("Date;Type;Amount;Currency;Category;Participants\n"
                '2026-11-02;expense;1 234,50;EUR;rent;"Erica;Tom"\n'
                "2026-11-03;expense;12,5;EUR;food;\n")
        records, skipped, _ = self.run_import(text)
        self.assertEqual(skipped, [])
        self.assertEqual(records[0].amount, 1234.5)
        self.assertEqual(records[0].participants, ["Erica", "Tom"])
        self.assertEqual(records[1].amount, 12.5)

    def test_file_saved_by_excel_is_read(self):
        records, _, _ = self.run_import(BANK_CSV, encoding="utf-8-sig")
        self.assertEqual(len(records), 3)

    def test_missing_column_raises_storage_error(self):
        with self.assertRaises(StorageError) as ctx:
            self.run_import("date,type,currency,category\n"
                            "2026-11-02,expense,EUR,food\n")
        self.assertIn("amount", str(ctx.exception))

    def test_missing_file_raises_storage_error(self):
        with self.assertRaises(StorageError):
            analysis.import_csv(os.path.join(self.tmp.name, "nothing.csv"), 1, "Erica")

    def test_skipped_rows_are_logged(self):
        with self.assertLogs(analysis.logger, "INFO") as logs:
            self.run_import(BANK_CSV)
        text = "\n".join(logs.output)
        self.assertIn("5 rows, 3 imported, 2 skipped", text)
        self.assertIn("line 4 skipped", text)


if __name__ == "__main__":
    unittest.main()
