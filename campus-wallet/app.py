"""
Campus Wallet v3 - canteen wallet API (CTF web challenge).

SANDBOX ONLY: balances are canteen play-credits. No real currency, payment
rails, or personal data. Deploy per event and discard the DB afterwards.

Organizer-only model:
  v2's three flaws remain, but reaching the flag now needs a fourth step:
    1. Cancellation credits the MENU price and returns FRESHER50.
    2. The daily cap and order status are checked before the kitchen delay.
    3. The in-flight rail is per login session, so many sessions can race.
    4. Every approved cancellation writes a separate "wet ink" ledger row,
       even when many cancellations target the same order. Special thalis
       require a fresh, one-use manager countersign; the manager requires
       at least 8 wet rows in the last 60 seconds. Approval expires in 120s.
  Intended chain: coupon order -> >=8 concurrent cancellations -> manager
  approval -> Golden Thali order with that approval -> per-roll flag.

  Diamond Thali is an expensive decoy with a forged receipt flag. Receipts
  hide amounts, the docs' refund policy is wrong, and several endpoints
  serve deliberate flag forgeries.
"""
import hashlib, hmac, os, random, secrets, sqlite3, threading, time
from flask import Flask, jsonify, request, send_file

DB = os.environ.get("WALLET_DB", "/tmp/wallet-v3.db")
SECRET = os.environ.get("FLAG_SECRET", "change-me").encode()
START_BALANCE = 100
CANCEL_WINDOW = 120
MAX_REFUNDS_PER_DAY = 2
MANAGER_MIN_REFUNDS = 8
MANAGER_WINDOW = 60
APPROVAL_TTL = 120
SPECIALS = ("golden-thali", "diamond-thali")
MOTTO = "fresh food, fair prices, one queue"

MENU = {
    "chai": 10,
    "samosa": 15,
    "rajma-chawal": 100,
    "golden-thali": 1000,
    "diamond-thali": 10000,
}

app = Flask(__name__)
_inflight = set()
_inflight_lock = threading.Lock()


@app.after_request
def motto(resp):
    resp.headers["X-Canteen-Motto"] = MOTTO
    resp.headers["X-Robots"] = "noindex"
    return resp


def db():
    c = sqlite3.connect(DB, timeout=15, isolation_level=None)
    c.row_factory = sqlite3.Row
    return c


def init_db():
    c = db()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users(roll TEXT PRIMARY KEY, pw TEXT, balance INTEGER,
        coupon INTEGER, refunds INTEGER, refund_day TEXT);
    CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, roll TEXT);
    CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY AUTOINCREMENT, roll TEXT,
        item TEXT, paid INTEGER, menu_price INTEGER, coupon INTEGER, status TEXT,
        created REAL);
    CREATE TABLE IF NOT EXISTS refunds_log(id INTEGER PRIMARY KEY AUTOINCREMENT,
        roll TEXT, oid INTEGER, ts REAL);
    CREATE TABLE IF NOT EXISTS approvals(token TEXT PRIMARY KEY, roll TEXT,
        created REAL, used INTEGER);
    """)
    c.close()


def flag_for(roll):
    tag = hmac.new(SECRET, b"campus-wallet-v3|" + roll.encode(), hashlib.sha256).hexdigest()
    return "CUJ{canteen_receipt_" + tag[:16] + "}"


def pw_hash(pw):
    return hashlib.sha256(b"cw-salt|" + pw.encode()).hexdigest()


def current_user():
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return None, None
    token = auth[7:]
    c = db()
    row = c.execute("SELECT roll FROM sessions WHERE token=?", (token,)).fetchone()
    c.close()
    return (row["roll"], token) if row else (None, None)


def err(msg, code):
    return jsonify(error=msg), code


@app.get("/")
def docs():
    return send_file(os.path.join(os.path.dirname(__file__), "docs.html"))


@app.get("/flag")
def flag_decoy():
    return jsonify(error="no flag here", flag="CUJ{n0_fl4g_0n_4_pl4t3}"), 404


@app.get("/.well-known/canteen.json")
def wellknown_decoy():
    return jsonify(motto=MOTTO, currency="canteen play-credits (sandbox)",
                   flag="CUJ{th3_m0tt0_15_4_f0rg3ry}"), 200


@app.get("/api/admin")
def admin_decoy():
    return jsonify(error="staff only", flag="CUJ{4dm1n_d035_n0t_3x15t}"), 401


@app.post("/api/register")
def register():
    j = request.get_json(force=True, silent=True) or {}
    roll, pw = str(j.get("roll", "")).strip().upper(), str(j.get("password", ""))
    if not (4 <= len(roll) <= 20 and roll.isalnum()) or len(pw) < 6:
        return err("roll must be 4-20 letters/digits; password at least 6 chars", 400)
    c = db()
    try:
        c.execute("INSERT INTO users VALUES(?,?,?,?,?,?)",
                  (roll, pw_hash(pw), START_BALANCE, 1, 0, time.strftime("%Y-%m-%d")))
    except sqlite3.IntegrityError:
        return err("roll already registered", 409)
    finally:
        c.close()
    return jsonify(ok=True, balance=START_BALANCE)


@app.post("/api/login")
def login():
    j = request.get_json(force=True, silent=True) or {}
    roll, pw = str(j.get("roll", "")).strip().upper(), str(j.get("password", ""))
    c = db()
    row = c.execute("SELECT pw FROM users WHERE roll=?", (roll,)).fetchone()
    if not row or not hmac.compare_digest(row["pw"], pw_hash(pw)):
        c.close()
        return err("bad credentials", 401)
    token = secrets.token_urlsafe(24)
    c.execute("INSERT INTO sessions VALUES(?,?)", (token, roll))
    c.close()
    return jsonify(token=token)


@app.get("/api/menu")
def menu():
    return jsonify(
        menu=MENU,
        coupons={"FRESHER50": "half off one regular order, once per student; not valid on special thalis"},
        currency="canteen play-credits (sandbox)",
        refund_policy="Cancellations within 120s refund the amount paid, "
                      "rounded down to the nearest Rs 10, minus a Rs 10 "
                      "kitchen fee. Coupons are consumed at purchase and "
                      "are not returned.",
        manager="Special thalis need a fresh, one-use countersign. The manager "
                "only signs when the till has enough wet ink.",
    )


@app.get("/api/wallet")
def wallet():
    roll, _ = current_user()
    if not roll:
        return err("login required", 401)
    c = db()
    u = c.execute("SELECT * FROM users WHERE roll=?", (roll,)).fetchone()
    c.close()
    return jsonify(roll=roll, balance=u["balance"], coupon_available=bool(u["coupon"]),
                   refunds_today=u["refunds"] if u["refund_day"] == time.strftime("%Y-%m-%d") else 0)


@app.get("/api/orders")
def orders():
    roll, _ = current_user()
    if not roll:
        return err("login required", 401)
    c = db()
    rows = c.execute("SELECT id,item,status FROM orders WHERE roll=? ORDER BY id DESC LIMIT 50",
                     (roll,)).fetchall()
    c.close()
    return jsonify(orders=[dict(r) for r in rows])


@app.get("/api/manager")
def manager():
    return jsonify(
        note="The manager countersigns special thalis when the till is busy.",
        approve="POST /api/manager/approve with your bearer token",
        freshness="Wet ink is one minute old at most; a signature dries in two minutes.",
    )


@app.post("/api/manager/approve")
def manager_approve():
    roll, _ = current_user()
    if not roll:
        return err("login required", 401)
    now = time.time()
    c = db()
    wet = c.execute("SELECT COUNT(*) AS n FROM refunds_log WHERE roll=? AND ts>=?",
                    (roll, now - MANAGER_WINDOW)).fetchone()["n"]
    if wet < MANAGER_MIN_REFUNDS:
        c.close()
        return err(f"the manager wants {MANAGER_MIN_REFUNDS} wet refunds in the last "
                   f"{MANAGER_WINDOW} seconds; you have {wet}", 403)
    token = secrets.token_urlsafe(18)
    c.execute("INSERT INTO approvals VALUES(?,?,?,0)", (token, roll, now))
    c.close()
    return jsonify(approval=token, expires_in=APPROVAL_TTL,
                   note="one special order only; the signature dries quickly")


@app.post("/api/order")
def order():
    roll, _ = current_user()
    if not roll:
        return err("login required", 401)
    j = request.get_json(force=True, silent=True) or {}
    item, coupon = str(j.get("item", "")), str(j.get("coupon", "")).upper()
    approval = str(j.get("approval", ""))
    if item not in MENU:
        return err("unknown item", 400)

    c = db()
    c.execute("BEGIN IMMEDIATE")
    u = c.execute("SELECT * FROM users WHERE roll=?", (roll,)).fetchone()

    if item in SPECIALS:
        a = c.execute("SELECT * FROM approvals WHERE token=? AND roll=? AND used=0",
                      (approval, roll)).fetchone()
        if not a or time.time() - a["created"] > APPROVAL_TTL:
            c.execute("ROLLBACK"); c.close()
            return err("special thalis need a fresh manager countersign "
                       "(POST /api/manager/approve)", 403)

    price, used_coupon = MENU[item], 0
    if coupon:
        if item in SPECIALS:
            c.execute("ROLLBACK"); c.close()
            return err("coupon is not valid on special thalis", 400)
        if coupon != "FRESHER50" or not u["coupon"]:
            c.execute("ROLLBACK"); c.close()
            return err("coupon not valid for this account", 400)
        price, used_coupon = price // 2, 1
    if u["balance"] < price:
        c.execute("ROLLBACK"); c.close()
        return err("insufficient balance", 402)

    c.execute("UPDATE users SET balance=balance-?, coupon=coupon-? WHERE roll=?",
              (price, used_coupon, roll))
    cur = c.execute("INSERT INTO orders(roll,item,paid,menu_price,coupon,status,created) "
                    "VALUES(?,?,?,?,?,'placed',?)",
                    (roll, item, price, MENU[item], used_coupon, time.time()))
    if item in SPECIALS:
        c.execute("UPDATE approvals SET used=1 WHERE token=?", (approval,))
    c.execute("COMMIT")
    oid = cur.lastrowid
    c.close()

    resp = {"order_id": oid, "item": item}
    if item == "golden-thali":
        resp["receipt_note"] = flag_for(roll)
    elif item == "diamond-thali":
        resp["receipt_note"] = "CUJ{d14m0nd_r3c31pt_15_4_f0rg3ry}"
    return jsonify(resp)


@app.post("/api/order/<int:oid>/cancel")
def cancel(oid):
    roll, token = current_user()
    if not roll:
        return err("login required", 401)
    with _inflight_lock:
        if token in _inflight:
            return err("a cancellation is already in progress", 429)
        _inflight.add(token)
    try:
        c = db()
        o = c.execute("SELECT * FROM orders WHERE id=? AND roll=?", (oid, roll)).fetchone()
        u = c.execute("SELECT * FROM users WHERE roll=?", (roll,)).fetchone()
        today = time.strftime("%Y-%m-%d")
        refunds = u["refunds"] if u["refund_day"] == today else 0
        if not o or o["status"] != "placed":
            c.close(); return err("order cannot be cancelled", 400)
        if time.time() - o["created"] > CANCEL_WINDOW:
            c.close(); return err("cancellation window has closed", 400)
        if o["item"] in SPECIALS:
            c.close(); return err("special thalis are non-refundable", 400)
        if refunds >= MAX_REFUNDS_PER_DAY:
            c.close(); return err("daily refund limit reached", 429)

        time.sleep(random.uniform(0.35, 0.70))

        c.execute("UPDATE users SET balance=balance+?, coupon=MIN(1, coupon+?), refunds=?, "
                  "refund_day=? WHERE roll=?",
                  (o["menu_price"], o["coupon"], refunds + 1, today, roll))
        c.execute("UPDATE orders SET status='cancelled' WHERE id=?", (oid,))
        # One ledger row per approved request, not per order row. This is
        # what lets the manager observe a deliberately concurrent till.
        c.execute("INSERT INTO refunds_log(roll,oid,ts) VALUES(?,?,?)",
                  (roll, oid, time.time()))
        c.close()
        return jsonify(ok=True, ink="wet")
    finally:
        with _inflight_lock:
            _inflight.discard(token)


init_db()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, threaded=True)