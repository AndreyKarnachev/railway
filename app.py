"""Railway Ticketing System - web UI. Run with:  python app.py"""
import json, re, sys, threading, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

HERE = Path(__file__).parent
DATA_FILE = HERE / "data.json"
PORT = 8000

TRAINS = [
    {"id": 1, "origin": "Sofia", "destination": "Plovdiv", "hour": 7, "minute": 30},
    {"id": 2, "origin": "Sofia", "destination": "Plovdiv", "hour": 10, "minute": 15},
    {"id": 3, "origin": "Sofia", "destination": "Plovdiv", "hour": 17, "minute": 0},
    {"id": 4, "origin": "Sofia", "destination": "Varna", "hour": 8, "minute": 0},
    {"id": 5, "origin": "Plovdiv", "destination": "Sofia", "hour": 9, "minute": 0},
    {"id": 6, "origin": "Plovdiv", "destination": "Varna", "hour": 11, "minute": 30},
    {"id": 7, "origin": "Varna", "destination": "Sofia", "hour": 14, "minute": 15},
    {"id": 8, "origin": "Sofia", "destination": "Varna", "hour": 18, "minute": 30},
    {"id": 9, "origin": "Plovdiv", "destination": "Sofia", "hour": 20, "minute": 0},
]
CITIES = ["Sofia", "Plovdiv", "Varna"]
BASE_PRICE = {"one-way": 10.0, "round-trip": 20.0}
PASSENGER_FACTOR = {"adult": 1.0, "child": 0.90, "senior": 0.66, "family": 0.50}
SAVER = 0.95
# coupon -> (factor, label, eligibility test on age)
COUPONS = {
    "SCHOOL": (0.80, "School Student - 20% off", lambda a: 6 <= a <= 20),
    "COLLEGE": (0.75, "College Student - 25% off", lambda a: a >= 19),
    "VETERAN": (0.70, "Veteran - 30% off", lambda a: a > 25),
}


class ApiError(Exception):
    pass


# ---------- business logic (this is what the tests check) ----------
def is_saver_time(hour, minute):
    return (hour == 9 and minute >= 30) or 9 < hour < 16 or hour > 19 or (hour == 19 and minute >= 30)


def calculate_price(ticket, hour, minute, passenger="adult", coupon=""):
    price = BASE_PRICE[ticket]
    if is_saver_time(hour, minute):
        price *= SAVER
    price *= PASSENGER_FACTOR[passenger]
    if coupon in COUPONS:
        price *= COUPONS[coupon][0]
    return round(price, 2)


def passenger_for_age(age, choice="adult"):
    if age <= 16:
        return "child"
    if age >= 60:
        return "senior"
    return "family" if choice == "family" else "adult"


def eligible_deals(age):
    return [{"code": c, "label": v[1]} for c, v in COUPONS.items() if v[2](age)]


def search_trains(origin, destination, hour, minute):
    earliest = hour * 60 + minute + 15  # 15-minute booking buffer
    return [t for t in TRAINS if t["origin"] == origin and t["destination"] == destination
            and t["hour"] * 60 + t["minute"] >= earliest]


# ---------- storage ----------
db = {"customers": [], "bookings": []}


def load():
    if DATA_FILE.exists():
        db.update(json.loads(DATA_FILE.read_text(encoding="utf-8")))


def save():
    DATA_FILE.write_text(json.dumps(db, indent=2), encoding="utf-8")


def next_id(key):
    return max([x["id"] for x in db[key]], default=0) + 1


def find(key, id_):
    for x in db[key]:
        if x["id"] == id_:
            return x
    raise ApiError(f"{key[:-1].capitalize()} {id_} not found")


def train(id_):
    for t in TRAINS:
        if t["id"] == id_:
            return t
    raise ApiError("Invalid train ID")


def check_deal(coupon, age):
    if coupon and (coupon not in COUPONS or not COUPONS[coupon][2](age)):
        raise ApiError("This customer is not eligible for that deal")


def clean_customer(body):
    name = str(body.get("name", "")).strip()
    try:
        age = int(body.get("age"))
    except (TypeError, ValueError):
        raise ApiError("Age must be a number")
    if not name:
        raise ApiError("Name is required")
    if not 0 <= age <= 120:
        raise ApiError("Invalid age (0-120)")
    return name, age


# ---------- API actions ----------
def get_state():
    customers = [dict(c, deals=eligible_deals(c["age"]), type=passenger_for_age(c["age"]))
                 for c in db["customers"]]
    bookings = []
    for b in db["bookings"]:
        t = train(b["train_id"])
        c = next((c for c in db["customers"] if c["id"] == b["customer_id"]), None)
        bookings.append(dict(b, customer=c["name"] if c else "Unknown", train=t))
    return {"customers": customers, "bookings": bookings, "trains": TRAINS, "cities": CITIES}


def add_customer(body):
    name, age = clean_customer(body)
    db["customers"].append({"id": next_id("customers"), "name": name, "age": age})
    save()
    return {"ok": True}


def edit_customer(id_, body):
    c = find("customers", id_)
    c["name"], c["age"] = clean_customer(body)
    save()
    return {"ok": True}


def create_booking(body):
    c = find("customers", int(body.get("customer_id", 0)))
    t = train(int(body.get("train_id", 0)))
    ticket = body.get("ticket", "one-way")
    if ticket not in BASE_PRICE:
        raise ApiError("Invalid ticket type")
    coupon = body.get("coupon", "")
    check_deal(coupon, c["age"])
    passenger = passenger_for_age(c["age"], body.get("passenger", "adult"))
    b = {"id": next_id("bookings"), "train_id": t["id"], "customer_id": c["id"], "ticket": ticket,
         "passenger": passenger, "coupon": coupon,
         "price": calculate_price(ticket, t["hour"], t["minute"], passenger, coupon)}
    db["bookings"].append(b)
    save()
    return b


def modify_booking(id_, body):
    b = find("bookings", id_)
    c = find("customers", b["customer_id"])
    # validate everything first so a rejected change leaves the booking untouched
    train_id = train(int(body["train_id"]))["id"] if "train_id" in body else b["train_id"]
    ticket = body["ticket"] if body.get("ticket") in BASE_PRICE else b["ticket"]
    coupon = b["coupon"]
    if "coupon" in body:
        check_deal(body["coupon"], c["age"])
        coupon = body["coupon"]
    t = train(train_id)
    b.update(train_id=train_id, ticket=ticket, coupon=coupon,
             price=calculate_price(ticket, t["hour"], t["minute"], b["passenger"], coupon))
    save()
    return b


def cancel_booking(id_):
    db["bookings"].remove(find("bookings", id_))
    save()
    return {"ok": True}


def quote(q):
    c = find("customers", int(q["customer_id"][0]))
    t = train(int(q["train_id"][0]))
    p = passenger_for_age(c["age"], q.get("passenger", ["adult"])[0])
    coupon = q.get("coupon", [""])[0]
    check_deal(coupon, c["age"])
    return {"price": calculate_price(q["ticket"][0], t["hour"], t["minute"], p, coupon)}


# ---------- HTTP ----------
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, obj, code=200, ctype="application/json"):
        data = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def route(self, method):
        try:
            u = urlparse(self.path)
            q = parse_qs(u.query)
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n)) if n else {}
            if not isinstance(body, dict):
                raise ApiError("Request body must be a JSON object")
            if method == "GET" and u.path == "/":
                return self.reply((HERE / "index.html").read_bytes(), ctype="text/html; charset=utf-8")
            if method == "GET" and u.path == "/api/state":
                return self.reply(get_state())
            if method == "GET" and u.path == "/api/trains":
                h, m = map(int, q["time"][0].split(":"))
                return self.reply(search_trains(q["origin"][0], q["destination"][0], h, m))
            if method == "GET" and u.path == "/api/quote":
                return self.reply(quote(q))
            if method == "POST" and u.path == "/api/customers":
                return self.reply(add_customer(body))
            if method == "POST" and u.path == "/api/bookings":
                return self.reply(create_booking(body))
            m = re.fullmatch(r"/api/(customers|bookings)/(\d+)", u.path)
            if m:
                kind, id_ = m.group(1), int(m.group(2))
                if method == "PUT" and kind == "customers":
                    return self.reply(edit_customer(id_, body))
                if method == "PUT":
                    return self.reply(modify_booking(id_, body))
                if method == "DELETE" and kind == "bookings":
                    return self.reply(cancel_booking(id_))
            self.reply({"error": "Not found"}, 404)
        except ApiError as e:
            self.reply({"error": str(e)}, 400)
        except (KeyError, ValueError, IndexError, TypeError):
            self.reply({"error": "Please fill in all fields correctly"}, 400)

    do_GET = lambda self: self.route("GET")
    do_POST = lambda self: self.route("POST")
    do_PUT = lambda self: self.route("PUT")
    do_DELETE = lambda self: self.route("DELETE")


def main():
    load()
    url = f"http://localhost:{PORT}"
    print(f"Railway system running at {url}  (press Ctrl+C to stop)")
    threading.Timer(1, webbrowser.open, args=[url]).start()
    try:
        ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        sys.exit(0)


if __name__ == "__main__":  # pragma: no cover
    main()
