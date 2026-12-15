"""TC-08 Web API: every route, error handling, and server start-up (runs a real HTTP server)."""
import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from unittest import mock

import app
from tests.helpers import AppTestCase


class ApiTestCase(AppTestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def call(self, method, path, body=None, raw=None):
        """Send a request; returns (status, parsed JSON or text)."""
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        req = urllib.request.Request(self.base + path, method=method, data=data,
                                     headers={"Content-Type": "application/json"})
        try:
            resp = urllib.request.urlopen(req)
        except urllib.error.HTTPError as e:
            resp = e
        text = resp.read().decode()
        try:
            return resp.status if hasattr(resp, "status") else resp.code, json.loads(text)
        except ValueError:
            return resp.status if hasattr(resp, "status") else resp.code, text


class Pages(ApiTestCase):
    def test_home_page_is_served(self):
        status, html = self.call("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("Railway Ticketing System", html)

    def test_state(self):
        status, state = self.call("GET", "/api/state")
        self.assertEqual(status, 200)
        self.assertEqual(set(state), {"customers", "bookings", "trains", "cities"})


class Search(ApiTestCase):
    def test_search_trains(self):
        status, found = self.call("GET", "/api/trains?origin=Sofia&destination=Plovdiv&time=08:00")
        self.assertEqual((status, [t["id"] for t in found]), (200, [2, 3]))

    def test_search_without_results(self):
        self.assertEqual(self.call("GET", "/api/trains?origin=Varna&destination=Plovdiv&time=08:00"), (200, []))

    def test_bad_search_parameters(self):
        for path in ("/api/trains?origin=Sofia&destination=Plovdiv",            # time missing
                     "/api/trains?origin=Sofia&destination=Plovdiv&time=abc",   # time not HH:MM
                     "/api/trains?origin=Sofia&destination=Plovdiv&time=8"):    # no minutes
            with self.subTest(path=path):
                self.assertEqual(self.call("GET", path)[0], 400)


class FullJourney(ApiTestCase):
    """Customer -> quote -> booking -> modify -> cancel, only through HTTP."""

    def test_complete_flow(self):
        self.assertEqual(self.call("POST", "/api/customers", {"name": "Ana", "age": 22})[0], 200)
        status, q = self.call("GET", "/api/quote?customer_id=1&train_id=2&ticket=one-way&coupon=COLLEGE")
        self.assertEqual((status, q), (200, {"price": 7.12}))
        status, b = self.call("POST", "/api/bookings", {"customer_id": 1, "train_id": 2, "ticket": "one-way", "coupon": "COLLEGE"})
        self.assertEqual((status, b["id"], b["price"]), (200, 1, 7.12))
        status, b = self.call("PUT", "/api/bookings/1", {"ticket": "round-trip"})
        self.assertEqual((status, b["price"]), (200, 14.25))
        self.assertEqual(self.call("PUT", "/api/customers/1", {"name": "Ana K.", "age": 23})[0], 200)
        self.assertEqual(self.call("GET", "/api/state")[1]["bookings"][0]["customer"], "Ana K.")
        self.assertEqual(self.call("DELETE", "/api/bookings/1"), (200, {"ok": True}))
        self.assertEqual(self.call("GET", "/api/state")[1]["bookings"], [])


class ErrorHandling(ApiTestCase):
    def assertError(self, result, status, text):
        self.assertEqual(result[0], status)
        self.assertIn(text, json.dumps(result[1]))

    def test_validation_errors_return_400_with_message(self):
        self.assertError(self.call("POST", "/api/customers", {"name": "", "age": 5}), 400, "Name is required")
        self.assertError(self.call("POST", "/api/customers", {"name": "A", "age": 999}), 400, "Invalid age")
        self.assertError(self.call("POST", "/api/bookings", {"customer_id": 1, "train_id": 1}), 400, "not found")

    def test_post_without_body(self):
        self.assertError(self.call("POST", "/api/customers"), 400, "Age must be a number")

    def test_unknown_ids(self):
        self.assertError(self.call("PUT", "/api/customers/9", {"name": "A", "age": 5}), 400, "not found")
        self.assertError(self.call("PUT", "/api/bookings/9", {}), 400, "not found")
        self.assertError(self.call("DELETE", "/api/bookings/9"), 400, "not found")

    def test_ineligible_deal(self):
        self.call("POST", "/api/customers", {"name": "Ana", "age": 22})
        self.assertError(self.call("POST", "/api/bookings", {"customer_id": 1, "train_id": 1, "coupon": "VETERAN"}), 400, "not eligible")

    def test_quote_with_missing_parameters(self):
        self.assertEqual(self.call("GET", "/api/quote")[0], 400)

    def test_malformed_json_is_rejected_not_crashed(self):
        """Regression DEF-01: invalid JSON used to drop the connection without an answer."""
        self.assertError(self.call("POST", "/api/customers", raw=b"{not json"), 400, "error")

    def test_json_body_must_be_an_object(self):
        self.assertError(self.call("POST", "/api/customers", [1, 2]), 400, "JSON object")

    def test_null_and_text_ids_are_rejected(self):
        self.assertEqual(self.call("POST", "/api/bookings", {"customer_id": None, "train_id": 1})[0], 400)
        self.assertEqual(self.call("POST", "/api/bookings", {"customer_id": "x", "train_id": 1})[0], 400)

    def test_unknown_routes_return_404(self):
        self.assertEqual(self.call("GET", "/nothing")[0], 404)
        self.assertEqual(self.call("POST", "/api/nothing", {})[0], 404)
        self.assertEqual(self.call("DELETE", "/api/customers/1")[0], 404)    # customers cannot be deleted
        self.assertEqual(self.call("PUT", "/api/customers/abc", {})[0], 404)

    def test_server_keeps_working_after_errors(self):
        self.call("POST", "/api/customers", raw=b"garbage")
        self.assertEqual(self.call("GET", "/api/state")[0], 200)


class StartUp(unittest.TestCase):
    def run_main(self, serve_forever):
        server = mock.Mock()
        server.serve_forever.side_effect = serve_forever
        with mock.patch.object(app, "load") as load, \
                mock.patch.object(app, "ThreadingHTTPServer", return_value=server) as cls, \
                mock.patch.object(app.threading, "Timer") as timer, \
                mock.patch("builtins.print") as out:
            try:
                app.main()
            finally:
                load.assert_called_once()
                cls.assert_called_once_with(("127.0.0.1", app.PORT), app.Handler)
                timer.return_value.start.assert_called_once()    # the browser is opened
                self.assertIn(str(app.PORT), out.call_args[0][0])

    def test_main_starts_server(self):
        self.run_main(serve_forever=None)

    def test_ctrl_c_exits_cleanly(self):
        with self.assertRaises(SystemExit) as ctx:
            self.run_main(serve_forever=KeyboardInterrupt)
        self.assertEqual(ctx.exception.code, 0)


if __name__ == "__main__":
    unittest.main()
