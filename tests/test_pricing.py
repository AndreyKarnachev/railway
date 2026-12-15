"""TC-02 Ticket price calculation and TC-06 passenger type / deal eligibility."""
import unittest

from app import calculate_price as price, is_saver_time, passenger_for_age, eligible_deals


class SaverTimes(unittest.TestCase):
    """TC-02a: boundary value analysis around the saver periods (09:30-15:59 and 19:30-23:59)."""

    def test_boundaries(self):
        cases = [((0, 0), False), ((6, 0), False), ((9, 29), False), ((9, 30), True), ((12, 0), True),
                 ((15, 59), True), ((16, 0), False), ((19, 29), False), ((19, 30), True), ((23, 59), True)]
        for (h, m), expected in cases:
            with self.subTest(time=f"{h:02d}:{m:02d}"):
                self.assertEqual(is_saver_time(h, m), expected)

    def test_price_with_and_without_saver(self):
        self.assertEqual(price("one-way", 9, 29), 10.0)
        self.assertEqual(price("one-way", 9, 30), 9.5)
        self.assertEqual(price("round-trip", 12, 0), 19.0)


class PassengerAndDealPrices(unittest.TestCase):
    """TC-02b: base prices, passenger factors, deal factors and stacking."""

    def test_base_prices(self):
        self.assertEqual(price("one-way", 6, 0), 10.0)
        self.assertEqual(price("round-trip", 6, 0), 20.0)

    def test_passenger_discounts(self):
        self.assertEqual(price("one-way", 6, 0, "adult"), 10.0)
        self.assertEqual(price("one-way", 6, 0, "child"), 9.0)
        self.assertEqual(price("one-way", 6, 0, "senior"), 6.6)
        self.assertEqual(price("one-way", 6, 0, "family"), 5.0)

    def test_deals(self):
        self.assertEqual(price("one-way", 6, 0, "adult", "SCHOOL"), 8.0)
        self.assertEqual(price("one-way", 6, 0, "adult", "COLLEGE"), 7.5)
        self.assertEqual(price("one-way", 6, 0, "adult", "VETERAN"), 7.0)

    def test_unknown_or_empty_deal_gives_no_discount(self):
        self.assertEqual(price("one-way", 6, 0, "adult", ""), 10.0)
        self.assertEqual(price("one-way", 6, 0, "adult", "SAVE10"), 10.0)

    def test_discounts_stack_and_round_to_two_decimals(self):
        self.assertEqual(price("one-way", 10, 0, "child", "SCHOOL"), 6.84)    # 10 * .95 * .9 * .8
        self.assertEqual(price("round-trip", 20, 0, "senior", "VETERAN"), 8.78)  # 20 * .95 * .66 * .7 = 8.778

    def test_unknown_ticket_type_is_an_error(self):
        with self.assertRaises(KeyError):
            price("weekly", 6, 0)


class Eligibility(unittest.TestCase):
    """TC-06: which deals and passenger types apply to which ages (boundaries 5/6, 16/17, 18/19, 20/21, 25/26, 59/60)."""

    @staticmethod
    def codes(age):
        return [d["code"] for d in eligible_deals(age)]

    def test_deals_by_age(self):
        expected = {5: [], 6: ["SCHOOL"], 18: ["SCHOOL"], 19: ["SCHOOL", "COLLEGE"], 20: ["SCHOOL", "COLLEGE"],
                    21: ["COLLEGE"], 25: ["COLLEGE"], 26: ["COLLEGE", "VETERAN"], 70: ["COLLEGE", "VETERAN"]}
        for age, codes in expected.items():
            with self.subTest(age=age):
                self.assertEqual(self.codes(age), codes)

    def test_deal_labels_are_readable(self):
        self.assertEqual(eligible_deals(6)[0]["label"], "School Student - 20% off")

    def test_passenger_type_by_age(self):
        self.assertEqual(passenger_for_age(0), "child")
        self.assertEqual(passenger_for_age(16), "child")
        self.assertEqual(passenger_for_age(17), "adult")
        self.assertEqual(passenger_for_age(59), "adult")
        self.assertEqual(passenger_for_age(60), "senior")

    def test_family_choice_only_for_adults(self):
        self.assertEqual(passenger_for_age(40, "family"), "family")
        self.assertEqual(passenger_for_age(40, "anything else"), "adult")
        self.assertEqual(passenger_for_age(10, "family"), "child")
        self.assertEqual(passenger_for_age(70, "family"), "senior")


if __name__ == "__main__":
    unittest.main()
