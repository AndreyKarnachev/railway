"""TC-07 Data persistence and id generation."""
import json
import unittest

import app
from app import ApiError
from tests.helpers import AppTestCase


class Persistence(AppTestCase):
    def test_load_without_file_keeps_empty_database(self):
        app.load()
        self.assertEqual(app.db, {"customers": [], "bookings": []})

    def test_save_writes_readable_json(self):
        self.customer("Ana", 30)
        data = json.loads(app.DATA_FILE.read_text(encoding="utf-8"))
        self.assertEqual(data["customers"], [{"id": 1, "name": "Ana", "age": 30}])
        self.assertEqual(data["bookings"], [])

    def test_data_survives_restart(self):
        cid = self.customer("Ana", 30)
        self.booking(cid, train_id=2, ticket="round-trip")
        saved = {k: list(v) for k, v in app.db.items()}
        app.db["customers"], app.db["bookings"] = [], []        # simulate a fresh start
        app.load()
        self.assertEqual(app.db, saved)

    def test_non_ascii_names_survive(self):
        self.customer("Иван Петров", 40)
        app.db["customers"] = []
        app.load()
        self.assertEqual(app.db["customers"][0]["name"], "Иван Петров")

    def test_ids_continue_after_restart(self):
        self.customer("A")
        self.customer("B")
        app.db["customers"] = []
        app.load()
        self.assertEqual(self.customer("C"), 3)


class IdsAndLookup(AppTestCase):
    def test_next_id_on_empty_list(self):
        self.assertEqual(app.next_id("customers"), 1)

    def test_next_id_uses_highest_existing_id(self):
        app.db["customers"] = [{"id": 2}, {"id": 7}, {"id": 4}]
        self.assertEqual(app.next_id("customers"), 8)

    def test_find_existing(self):
        app.db["customers"] = [{"id": 1, "name": "A", "age": 1}, {"id": 2, "name": "B", "age": 2}]
        self.assertEqual(app.find("customers", 2)["name"], "B")

    def test_find_missing(self):
        with self.assertRaisesRegex(ApiError, "Customer 1 not found"):
            app.find("customers", 1)
        with self.assertRaisesRegex(ApiError, "Booking 1 not found"):
            app.find("bookings", 1)


if __name__ == "__main__":
    unittest.main()
