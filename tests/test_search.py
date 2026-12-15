"""TC-01 Train search (route + 15-minute booking buffer) and train lookup."""
import unittest

import app
from app import search_trains, train, ApiError


def ids(origin, destination, hour, minute):
    return [t["id"] for t in search_trains(origin, destination, hour, minute)]


class TrainSearch(unittest.TestCase):
    def test_all_trains_of_a_route_early_in_the_day(self):
        self.assertEqual(ids("Sofia", "Plovdiv", 0, 0), [1, 2, 3])

    def test_train_leaving_exactly_15_minutes_later_is_included(self):
        self.assertEqual(ids("Sofia", "Plovdiv", 7, 15), [1, 2, 3])   # 07:30 = 07:15 + 15

    def test_train_leaving_14_minutes_later_is_excluded(self):
        self.assertEqual(ids("Sofia", "Plovdiv", 7, 16), [2, 3])

    def test_last_train_of_the_day(self):
        self.assertEqual(ids("Sofia", "Plovdiv", 16, 45), [3])
        self.assertEqual(ids("Sofia", "Plovdiv", 16, 46), [])

    def test_late_night_has_no_trains(self):
        self.assertEqual(ids("Sofia", "Plovdiv", 23, 59), [])

    def test_direction_matters(self):
        self.assertEqual(ids("Sofia", "Varna", 0, 0), [4, 8])
        self.assertEqual(ids("Varna", "Sofia", 0, 0), [7])

    def test_route_without_trains(self):
        self.assertEqual(ids("Varna", "Plovdiv", 0, 0), [])

    def test_same_origin_and_destination(self):
        self.assertEqual(ids("Sofia", "Sofia", 0, 0), [])

    def test_unknown_city(self):
        self.assertEqual(ids("Burgas", "Sofia", 0, 0), [])

    def test_result_contains_full_train_record(self):
        self.assertEqual(search_trains("Varna", "Sofia", 0, 0),
                         [{"id": 7, "origin": "Varna", "destination": "Sofia", "hour": 14, "minute": 15}])


class TrainData(unittest.TestCase):
    def test_train_ids_are_unique(self):
        all_ids = [t["id"] for t in app.TRAINS]
        self.assertEqual(len(all_ids), len(set(all_ids)))

    def test_every_train_uses_a_known_city_and_valid_time(self):
        for t in app.TRAINS:
            self.assertIn(t["origin"], app.CITIES)
            self.assertIn(t["destination"], app.CITIES)
            self.assertNotEqual(t["origin"], t["destination"])
            self.assertTrue(0 <= t["hour"] <= 23 and 0 <= t["minute"] <= 59)

    def test_train_lookup(self):
        self.assertEqual(train(1)["destination"], "Plovdiv")

    def test_unknown_train_is_rejected(self):
        with self.assertRaisesRegex(ApiError, "Invalid train ID"):
            train(99)


if __name__ == "__main__":
    unittest.main()
