"""Shared helpers: every test gets an empty database and a temporary data file."""
import tempfile
import unittest
from pathlib import Path

import app


class AppTestCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        old_file = app.DATA_FILE
        app.DATA_FILE = Path(tmp.name) / "data.json"
        self.addCleanup(setattr, app, "DATA_FILE", old_file)
        app.db["customers"] = []
        app.db["bookings"] = []

    # small shortcuts used by many tests
    def customer(self, name="Ana", age=30):
        app.add_customer({"name": name, "age": age})
        return app.db["customers"][-1]["id"]

    def booking(self, customer_id=None, train_id=2, **extra):
        customer_id = customer_id or self.customer()
        return app.create_booking({"customer_id": customer_id, "train_id": train_id, **extra})
