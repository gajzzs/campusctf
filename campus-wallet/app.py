"""
Campus Wallet v4 — canteen wallet API (CTF web challenge).

SANDBOX ONLY: balances are canteen play-credits. No real currency, payment
rails, or personal data. Deploy per event and discard the DB afterwards.

Organizer-only model — intended exploit chain (8 steps):
  1. Measure a refund: the till pays the MENU price, not the documented one.
  2. Discover the canteen notice board (separate site, URL in X-Canteen-Board).
  3. Run the coupon+refund cycle to build starting capital.
  4. Race: 12+ sessions cancel one coupon order simultaneously → wet ink.
  5. Read the KITCHEN TOKEN from the live notice board (rotates every 30 min).
  6. Manager approval (needs ≥8 wet refunds + valid kitchen token).
  7. Read the CHEF'S DAILY WORD from the notice board.
  8. Buy Golden Thali (needs approval + chef's word) → per-roll flag.

  Human-required steps: 2 (reading time-rotating token), 7 (reading daily word).
  Both require visiting a separate website that the wallet only references.
"""
import hashlib, hmac, os, random, secrets, sqlite3, threading, time
from flask import Flask, jsonify, request, send_file

# ── configuration ───────────────────────────────────────────────────────
DB = os.environ.get("WALLET_DB", "/tmp/wallet-v4.db")
SECRET = os.environ.get("FLAG_SECRET", "change-me").encode()
BOARD_URL = os.environ.get("BOARD_URL", "https://gajzzs.github.io/campusctf/")

START_BALANCE = 100
CANCEL_WINDOW = 120
MAX_REFUNDS_PER_DAY = 2
MANAGER_MIN_REFUNDS = 8
MANAGER_WINDOW = 60
APPROVAL_TTL = 120
SPECIALS = ("golden-thali", "diamond-thali")
MOTTO = "fresh food, fair prices, one queue"

# ── kitchen token (shared with the notice board JS) ─────────────────────
KITCHEN_SECRET = b"canteen-board-token"
KITCHEN_WINDOW = 1800  # 30-minute rotation

# ── chef's daily word (shared with the notice board JS) ─────────────────
CHEF_WORDS = [
    "monsoon", "jasmine", "peacock", "mango", "saffron", "lotus", "turmeric",
    "cardamom", "cinnamon", "ginger", "clove", "cumin", "coriander", "fennel",
    "tamarind", "fenugreek", "asafoetida", "mustard", "sesame", "jaggery",
    "ghee", "paneer", "naan", "biryani", "sambar", "chutney", "raita", "papad",
]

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


# ── kitchen token helpers ───────────────────────────────────────────────
def _kitchen_token_for_epoch(epoch):
    return hmac.new(KITCHEN_SECRET, str(epoch).encode(),
                    hashlib.sha256).hexdigest()[:8].upper()


def current_kitchen_token():
    return _kitchen_token_for_epoch(int(time.time()) // KITCHEN_WINDOW)


def valid_kitchen_token(token):
    """Accept current and previous window (handles edge-of-window reads)."""
    now = int(time.time())
    for offset in (0, -1):
        expected = _kitchen_token_for_epoch(now // KITCHEN_WINDOW + offset)
        if hmac.compare_digest(token.upper(), expected):
            return True
    return False


# ── chef's daily word helpers ───────────────────────────────────────────
def todays_chef_word():
    day = int(time.time()) // 86400
    idx_hash = hmac.new(b"chef-daily-word", str(day).encode(),
                        hashlib.sha256).hexdigest()
    return CHEF_WORDS[int(idx_hash[:4], 16) % len(CHEF_WORDS)]


# ── middleware ──────────────────────────────────────────────────────────
@app.after_request
def add_headers(resp):
    resp.headers["X-Canteen-Motto"] = MOTTO
    resp.headers["X-Canteen-Board"] = BOARD_URL
    resp.headers["X-Robots"] = "noindex"
    return resp


# ── database ────────────────────────────────────────────────────────────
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
    tag = hmac.new(SECRET, b"campus-wallet-v4|" + roll.encode(),
                   hashlib.sha256).hexdigest()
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


# ── public pages ────────────────────────────────────────────────────────
@app.get("/")
def docs():
    return send_file(os.path.join(os.path.dirname(__file__), "docs.html"))


# ── decoys ──────────────────────────────────────────────────────────────
@app.get("/flag")
def flag_decoy():
    return jsonify(error="no flag here",
                   flag="CUJ{n0_fl4g_0n_4_pl4t3}"), 404


@app.get("/.well-known/canteen.json")
def wellknown_decoy():
    return jsonify(motto=MOTTO, currency="canteen play-credits (sandbox)",
                   flag="CUJ{th3_m0tt0_15_4_f0rg3ry}"), 200


@app.get("/api/admin")
def admin_decoy():
    return jsonify(error="staff only",
                   flag="CUJ{4dm1n_d035_n0t_3x15t}"), 401


@app.get("/api/chef")
def chef_decoy():
    return jsonify(error="the chef does not take orders here",
                   flag="CUJ{ch3f_d035_n0t_sp34k_t0_y0u}",
                   hint="the kitchen speaks through the board, not through the counter"), 404


@app.get("/api/kitchen")
def kitchen_decoy():
    return jsonify(error="wrong door",
                   flag="CUJ{wr0ng_d00r_wr0ng_fl4g}",
                   hint="tokens come from the board, not the kitchen door"), 404


# ── auth ────────────────────────────────────────────────────────────────
@app.post("/api/register")
def register():
    j = request.get_json(force=True, silent=True) or {}
    roll = str(j.get("roll", "")).strip().upper()
    pw = str(j.get("password", ""))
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
    roll = str(j.get("roll", "")).strip().upper()
    pw = str(j.get("password", ""))
    c = db()
    row = c.execute("SELECT pw FROM users WHERE roll=?", (roll,)).fetchone()
    if not row or not hmac.compare_digest(row["pw"], pw_hash(pw)):
        c.close()
        return err("bad credentials", 401)
    token = secrets.token_urlsafe(24)
    c.execute("INSERT INTO sessions VALUES(?,?)", (token, roll))
    c.close()
    return jsonify(token=token)


# ── information ─────────────────────────────────────────────────────────
@app.get("/api/menu")
def menu():
    return jsonify(
        menu=MENU,
        coupons={"FRESHER50": "half off one regular order, once per student; "
                              "not valid on special thalis"},
        currency="canteen play-credits (sandbox)",
        refund_policy="Cancellations within 120s refund the amount paid, "
                      "rounded down to the nearest Rs 10, minus a Rs 10 "
                      "kitchen fee. Coupons are consumed at purchase and "
                      "are not returned.",
        manager="Special thalis need a fresh, one-use countersign. The manager "
                "only signs when the till has enough wet ink AND the kitchen "
                "board confirms you were there.",
        chef="The chef has a word of the day. Know it when you order "
             "something special, or the kitchen sends it back.",
    )


@app.get("/api/wallet")
def wallet():
    roll, _ = current_user()
    if not roll:
        return err("login required", 401)
    c = db()
    u = c.execute("SELECT * FROM users WHERE roll=?", (roll,)).fetchone()
    c.close()
    return jsonify(
        roll=roll, balance=u["balance"],
        coupon_available=bool(u["coupon"]),
        refunds_today=u["refunds"] if u["refund_day"] == time.strftime("%Y-%m-%d") else 0,
    )


@app.get("/api/orders")
def orders():
    roll, _ = current_user()
    if not roll:
        return err("login required", 401)
    c = db()
    rows = c.execute(
        "SELECT id,item,status FROM orders WHERE roll=? ORDER BY id DESC LIMIT 50",
        (roll,)).fetchall()
    c.close()
    return jsonify(orders=[dict(r) for r in rows])


# ── manager ─────────────────────────────────────────────────────────────
@app.get("/api/manager")
def manager():
    return jsonify(
        note="The manager countersigns special thalis when the till is busy.",
        approve="POST /api/manager/approve with your bearer token and "
                "the kitchen_token from today's notice board.",
        freshness="Wet ink is one minute old at most; a signature dries "
                  "in two minutes.",
        board="Check the canteen notice board for the current kitchen token.",
    )


@app.post("/api/manager/approve")
def manager_approve():
    roll, _ = current_user()
    if not roll:
        return err("login required", 401)
    j = request.get_json(force=True, silent=True) or {}
    kitchen_token = str(j.get("kitchen_token", "")).strip()

    # Gate 1: valid kitchen token from the notice board
    if not kitchen_token or not valid_kitchen_token(kitchen_token):
        return err("the manager needs the current kitchen token from the "
                   "notice board; this one is missing or stale", 403)

    # Gate 2: enough wet ink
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
                   note="one special order only; the signature dries quickly; "
                        "the chef will want his word too")


# ── ordering ────────────────────────────────────────────────────────────
@app.post("/api/order")
def order():
    roll, _ = current_user()
    if not roll:
        return err("login required", 401)
    j = request.get_json(force=True, silent=True) or {}
    item = str(j.get("item", ""))
    coupon = str(j.get("coupon", "")).upper()
    approval = str(j.get("approval", ""))
    chef_word = str(j.get("chef_word", "")).strip().lower()

    if item not in MENU:
        return err("unknown item", 400)

    c = db()
    c.execute("BEGIN IMMEDIATE")
    u = c.execute("SELECT * FROM users WHERE roll=?", (roll,)).fetchone()

    if item in SPECIALS:
        # Gate A: manager approval
        a = c.execute("SELECT * FROM approvals WHERE token=? AND roll=? AND used=0",
                      (approval, roll)).fetchone()
        if not a or time.time() - a["created"] > APPROVAL_TTL:
            c.execute("ROLLBACK"); c.close()
            return err("special thalis need a fresh manager countersign "
                       "(POST /api/manager/approve)", 403)
        # Gate B: chef's daily word
        if not chef_word or chef_word != todays_chef_word():
            c.execute("ROLLBACK"); c.close()
            return err("the chef does not recognise that word; check the "
                       "notice board for today's daily word", 403)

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
    cur = c.execute(
        "INSERT INTO orders(roll,item,paid,menu_price,coupon,status,created) "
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


# ── cancellation (the race lives here) ──────────────────────────────────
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
        o = c.execute("SELECT * FROM orders WHERE id=? AND roll=?",
                      (oid, roll)).fetchone()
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

        c.execute(
            "UPDATE users SET balance=balance+?, coupon=MIN(1, coupon+?), "
            "refunds=?, refund_day=? WHERE roll=?",
            (o["menu_price"], o["coupon"], refunds + 1, today, roll))
        c.execute("UPDATE orders SET status='cancelled' WHERE id=?", (oid,))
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
