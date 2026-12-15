"""TC-04 Customer profile creation and editing."""
import unittest

import app
from app import ApiError
from tests.helpers import AppTestCase


class AddCustomer(AppTestCase):
    def test_valid_customer_is_stored(self):
        self.assertEqual(app.add_customer({"name": "Ana", "age": 30}), {"ok": True})
        self.assertEqual(app.db["customers"], [{"id": 1, "name": "Ana", "age": 30}])

    def test_ids_increase(self):
        self.assertEqual([self.customer("A"), self.customer("B"), self.customer("C")], [1, 2, 3])

    def test_name_is_trimmed(self):
        self.customer("  Ana  ")
        self.assertEqual(app.db["customers"][0]["name"], "Ana")

    def test_age_given_as_text_is_accepted(self):
        self.customer("Ana", "25")
        self.assertEqual(app.db["customers"][0]["age"], 25)

    def test_age_boundaries_accepted(self):
        for age in (0, 120):
            with self.subTest(age=age):
                self.customer("X", age)

    def test_invalid_input_rejected(self):
        bad = [({"name": "", "age": 20}, "Name is required"),
               ({"name": "   ", "age": 20}, "Name is required"),
               ({"age": 20}, "Name is required"),
               ({"name": "Ana", "age": "abc"}, "Age must be a number"),
               ({"name": "Ana", "age": None}, "Age must be a number"),
               ({"name": "Ana"}, "Age must be a number"),
               ({"name": "Ana", "age": -1}, "Invalid age"),
               ({"name": "Ana", "age": 121}, "Invalid age")]
        for body, message in bad:
            with self.subTest(body=body):
                with self.assertRaisesRegex(ApiError, message):
                    app.add_customer(body)
        self.assertEqual(app.db["customers"], [])       # nothing was stored


class EditCustomer(AppTestCase):
    def test_edit_changes_name_and_age_and_saves(self):
        cid = self.customer("Ana", 30)
        app.edit_customer(cid, {"name": "Ana K.", "age": 61})
        self.assertEqual(app.db["customers"][0], {"id": 1, "name": "Ana K.", "age": 61})
        self.assertTrue(app.DATA_FILE.exists())

    def test_edit_unknown_customer(self):
        with self.assertRaisesRegex(ApiError, "Customer 5 not found"):
            app.edit_customer(5, {"name": "X", "age": 20})

    def test_invalid_edit_leaves_profile_unchanged(self):
        cid = self.customer("Ana", 30)
        with self.assertRaises(ApiError):
            app.edit_customer(cid, {"name": "New", "age": 500})
        self.assertEqual(app.db["customers"][0], {"id": 1, "name": "Ana", "age": 30})


class CustomerOverview(AppTestCase):
    def test_state_shows_passenger_type_and_deals_per_customer(self):
        self.customer("Kid", 5)
        self.customer("Adult", 30)
        self.customer("Grandpa", 65)
        kid, adult, grandpa = app.get_state()["customers"]
        self.assertEqual((kid["type"], kid["deals"]), ("child", []))
        self.assertEqual(adult["type"], "adult")
        self.assertEqual([d["code"] for d in adult["deals"]], ["COLLEGE", "VETERAN"])
        self.assertEqual(grandpa["type"], "senior")

    def test_state_lists_trains_and_cities(self):
        state = app.get_state()
        self.assertEqual(state["trains"], app.TRAINS)
        self.assertEqual(state["cities"], app.CITIES)


if __name__ == "__main__":
    unittest.main()
