"""TC-03 Booking, TC-05 view / modify / cancel reservations, TC-06 deal eligibility at booking time."""
import unittest

import app
from app import ApiError
from tests.helpers import AppTestCase


class CreateBooking(AppTestCase):
    def test_one_way_booking_default_values(self):
        b = self.booking(train_id=1)                      # 07:30, adult, no deal
        self.assertEqual((b["id"], b["ticket"], b["passenger"], b["coupon"], b["price"]),
                         (1, "one-way", "adult", "", 10.0))

    def test_round_trip_in_saver_time(self):
        self.assertEqual(self.booking(train_id=2, ticket="round-trip")["price"], 19.0)   # 10:15

    def test_booking_is_saved_to_disk(self):
        self.booking()
        self.assertIn('"price"', app.DATA_FILE.read_text(encoding="utf-8"))

    def test_ids_increase(self):
        cid = self.customer()
        self.assertEqual([self.booking(cid)["id"], self.booking(cid)["id"]], [1, 2])

    def test_passenger_type_is_chosen_from_age(self):
        self.assertEqual(self.booking(self.customer("Kid", 10), train_id=1)["passenger"], "child")
        self.assertEqual(self.booking(self.customer("Old", 70), train_id=1)["passenger"], "senior")

    def test_family_option_for_adults(self):
        b = self.booking(self.customer("Mum", 35), train_id=1, passenger="family")
        self.assertEqual((b["passenger"], b["price"]), ("family", 5.0))

    def test_eligible_deal_changes_price(self):
        b = self.booking(self.customer("Student", 22), train_id=1, coupon="COLLEGE")
        self.assertEqual((b["coupon"], b["price"]), ("COLLEGE", 7.5))

    def test_ineligible_or_unknown_deal_rejected(self):
        cid = self.customer("Student", 22)
        for coupon in ("VETERAN", "SCHOOL", "SAVE10"):
            with self.subTest(coupon=coupon):
                with self.assertRaisesRegex(ApiError, "not eligible"):
                    self.booking(cid, coupon=coupon)
        self.assertEqual(app.db["bookings"], [])

    def test_invalid_ticket_type_rejected(self):
        with self.assertRaisesRegex(ApiError, "Invalid ticket type"):
            self.booking(ticket="weekly")

    def test_unknown_customer_rejected(self):
        with self.assertRaisesRegex(ApiError, "Customer 9 not found"):
            app.create_booking({"customer_id": 9, "train_id": 1})

    def test_unknown_train_rejected(self):
        cid = self.customer()
        with self.assertRaisesRegex(ApiError, "Invalid train ID"):
            app.create_booking({"customer_id": cid, "train_id": 99})


class ViewBookings(AppTestCase):
    def test_state_contains_readable_booking_details(self):
        self.booking(self.customer("Ana"), train_id=4)
        (b,) = app.get_state()["bookings"]
        self.assertEqual(b["customer"], "Ana")
        self.assertEqual((b["train"]["origin"], b["train"]["destination"]), ("Sofia", "Varna"))

    def test_booking_of_missing_customer_shows_unknown(self):
        self.booking()
        app.db["customers"].clear()
        self.assertEqual(app.get_state()["bookings"][0]["customer"], "Unknown")

    def test_no_bookings(self):
        self.assertEqual(app.get_state()["bookings"], [])


class ModifyBooking(AppTestCase):
    def setUp(self):
        super().setUp()
        self.cid = self.customer("Student", 22)
        self.b = self.booking(self.cid, train_id=1)       # 07:30 one-way, 10.00

    def test_change_train_recalculates_price(self):
        app.modify_booking(1, {"train_id": 2})            # 10:15 -> saver
        self.assertEqual((self.b["train_id"], self.b["price"]), (2, 9.5))

    def test_change_ticket_type(self):
        app.modify_booking(1, {"ticket": "round-trip"})
        self.assertEqual((self.b["ticket"], self.b["price"]), ("round-trip", 20.0))

    def test_add_and_remove_deal(self):
        app.modify_booking(1, {"coupon": "COLLEGE"})
        self.assertEqual((self.b["coupon"], self.b["price"]), ("COLLEGE", 7.5))
        app.modify_booking(1, {"coupon": ""})
        self.assertEqual((self.b["coupon"], self.b["price"]), ("", 10.0))

    def test_empty_change_keeps_everything(self):
        before = dict(self.b)
        app.modify_booking(1, {})
        self.assertEqual(self.b, before)

    def test_unknown_ticket_value_is_ignored(self):
        app.modify_booking(1, {"ticket": "weekly"})
        self.assertEqual(self.b["ticket"], "one-way")

    def test_unknown_booking(self):
        with self.assertRaisesRegex(ApiError, "Booking 9 not found"):
            app.modify_booking(9, {})

    def test_unknown_train(self):
        with self.assertRaisesRegex(ApiError, "Invalid train ID"):
            app.modify_booking(1, {"train_id": 99})

    def test_modification_is_saved(self):
        app.modify_booking(1, {"ticket": "round-trip"})
        self.assertIn("round-trip", app.DATA_FILE.read_text(encoding="utf-8"))

    def test_rejected_change_does_not_half_apply(self):
        """Regression DEF-02: a valid train change plus an invalid deal must change nothing."""
        before = dict(self.b)
        with self.assertRaisesRegex(ApiError, "not eligible"):
            app.modify_booking(1, {"train_id": 2, "ticket": "round-trip", "coupon": "VETERAN"})
        self.assertEqual(self.b, before)


class CancelBooking(AppTestCase):
    def test_cancel_removes_only_that_booking(self):
        cid = self.customer()
        self.booking(cid)
        self.booking(cid)
        self.assertEqual(app.cancel_booking(1), {"ok": True})
        self.assertEqual([b["id"] for b in app.db["bookings"]], [2])

    def test_cancel_is_saved(self):
        self.booking()
        app.cancel_booking(1)
        self.assertNotIn('"price"', app.DATA_FILE.read_text(encoding="utf-8"))

    def test_cancel_unknown_booking(self):
        with self.assertRaisesRegex(ApiError, "Booking 3 not found"):
            app.cancel_booking(3)


class Quote(AppTestCase):
    def test_quote_matches_booking_price(self):
        cid = self.customer("Student", 22)
        q = {"customer_id": [str(cid)], "train_id": ["2"], "ticket": ["round-trip"], "coupon": ["COLLEGE"]}
        self.assertEqual(app.quote(q), {"price": 14.25})
        self.assertEqual(self.booking(cid, ticket="round-trip", coupon="COLLEGE")["price"], 14.25)

    def test_quote_with_passenger_choice(self):
        cid = self.customer("Mum", 35)
        q = {"customer_id": [str(cid)], "train_id": ["1"], "ticket": ["one-way"], "passenger": ["family"]}
        self.assertEqual(app.quote(q), {"price": 5.0})

    def test_quote_rejects_ineligible_deal(self):
        cid = self.customer("Student", 22)
        q = {"customer_id": [str(cid)], "train_id": ["1"], "ticket": ["one-way"], "coupon": ["VETERAN"]}
        with self.assertRaises(ApiError):
            app.quote(q)


if __name__ == "__main__":
    unittest.main()
