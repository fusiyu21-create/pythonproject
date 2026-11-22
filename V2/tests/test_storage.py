"""Unit tests for storage.py. Run from the V2 folder:
    python -m unittest discover tests -v
"""

import io
import logging
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from decimal import Decimal

from models import Record
import storage


def make_record(rid=1, amount="12.50", note="lunch"):
    """Build a valid Record through the CSV-row path used by storage."""
    return Record.from_row({
        "id": str(rid), "date": "2026-10-14", "type": "expense",
        "amount": amount, "currency": "EUR", "category": "food",
        "note": note, "payer": "Erica",
        "participants": "Erica;Tom",
    })


class StorageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "data", "records.csv")

    def tearDown(self):
        self.tmp.cleanup()

    def test_missing_file_gives_empty_list(self):
        self.assertEqual(storage.load_records(self.path), [])

    def test_round_trip_keeps_everything(self):
        original = [make_record(1, "12.50"), make_record(2, "0.10", "a, b \"c\" 午饭")]
        storage.save_records(original, self.path)
        loaded = storage.load_records(self.path)
        self.assertEqual(loaded, original)
        self.assertEqual(Decimal(loaded[1].to_row()["amount"]), Decimal("0.10"))

    def test_save_creates_folder_and_leaves_no_tmp_file(self):
        storage.save_records([make_record()], self.path)
        self.assertTrue(os.path.exists(self.path))
        self.assertFalse(os.path.exists(self.path + ".tmp"))

    def test_next_id(self):
        self.assertEqual(storage.next_id([]), 1)
        self.assertEqual(storage.next_id([make_record(1), make_record(5)]), 6)

    def test_find_by_id(self):
        records = [make_record(1), make_record(2)]
        self.assertEqual(storage.find_by_id(records, 2).id, 2)
        self.assertIsNone(storage.find_by_id(records, 9))

    def test_bad_row_raises_storage_error_with_line_number(self):
        storage.save_records([make_record()], self.path)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write("2,not-a-date,expense,5.00,EUR,food,x,Erica,Erica\n")
        with self.assertRaises(storage.StorageError) as ctx:
            storage.load_records(self.path)
        self.assertIn("line 3", str(ctx.exception))


class SetupLoggingTest(unittest.TestCase):
    # setup_logging changes the root logger, so the old one is put back after.

    def setUp(self):
        self.root = logging.getLogger()
        self.old_handlers = self.root.handlers
        self.old_level = self.root.level
        self.root.handlers = []
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "app.log")

    def tearDown(self):
        for handler in self.root.handlers:
            handler.close()  # Windows cannot delete an open file
        self.root.handlers = self.old_handlers
        self.root.setLevel(self.old_level)
        self.tmp.cleanup()

    def read_log(self):
        """Return the text written to the test app.log."""
        with open(self.path, encoding="utf-8") as f:
            return f.read()

    def test_messages_go_to_the_log_file(self):
        storage.setup_logging(self.path)
        storage.logger.info("hello from the test")
        self.assertIn("INFO storage: hello from the test", self.read_log())

    def test_config_warning_is_logged(self):
        storage.setup_logging(self.path)
        with redirect_stdout(io.StringIO()):
            storage.load_config(os.path.join(self.tmp.name, "missing.json"))
        self.assertIn("WARNING storage:", self.read_log())


if __name__ == "__main__":
    unittest.main()
