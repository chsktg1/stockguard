"""StockGuard: inventory reservation service. SQLite-backed with immediate
transactions so concurrent reservations can never oversell. Reservations
expire lazily on read; commit converts a reservation to a sale.
Python 3 standard library only."""
import sqlite3, threading, time

class OutOfStock(Exception): pass
class NotFound(Exception): pass

class StockGuard:
    def __init__(self, db_path=":memory:"):
        self.db = sqlite3.connect(db_path, check_same_thread=False, isolation_level=None)
        self.lock = threading.Lock()
        self.db.execute("""CREATE TABLE IF NOT EXISTS stock(
            sku TEXT PRIMARY KEY, on_hand INTEGER NOT NULL)""")
        self.db.execute("""CREATE TABLE IF NOT EXISTS reservations(
            id TEXT PRIMARY KEY, sku TEXT, qty INTEGER, expires_at REAL, state TEXT)""")

    def add_stock(self, sku, qty):
        with self.lock:
            self.db.execute("INSERT INTO stock VALUES (?,?) ON CONFLICT(sku) DO UPDATE SET on_hand=on_hand+excluded.on_hand", (sku, qty))

    def _expire(self, now):
        self.db.execute("UPDATE reservations SET state='expired' WHERE state='active' AND expires_at<=?", (now,))

    def available(self, sku, now=None):
        now = now if now is not None else time.time()
        with self.lock:
            self._expire(now)
            row = self.db.execute("SELECT on_hand FROM stock WHERE sku=?", (sku,)).fetchone()
            if row is None: raise NotFound(sku)
            held = self.db.execute("SELECT COALESCE(SUM(qty),0) FROM reservations WHERE sku=? AND state='active'", (sku,)).fetchone()[0]
            sold = self.db.execute("SELECT COALESCE(SUM(qty),0) FROM reservations WHERE sku=? AND state='committed'", (sku,)).fetchone()[0]
            return row[0] - held - sold

    def reserve(self, rid, sku, qty, ttl_seconds=900, now=None):
        now = now if now is not None else time.time()
        if qty <= 0: raise ValueError("qty must be positive")
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                existing = self.db.execute("SELECT state FROM reservations WHERE id=?", (rid,)).fetchone()
                if existing:
                    self.db.execute("COMMIT")
                    return existing[0]  # idempotent replay
                if self.available.__wrapped__ if False else True:
                    pass
                self._expire(now)
                row = self.db.execute("SELECT on_hand FROM stock WHERE sku=?", (sku,)).fetchone()
                if row is None: raise NotFound(sku)
                held = self.db.execute("SELECT COALESCE(SUM(qty),0) FROM reservations WHERE sku=? AND state='active'", (sku,)).fetchone()[0]
                sold = self.db.execute("SELECT COALESCE(SUM(qty),0) FROM reservations WHERE sku=? AND state='committed'", (sku,)).fetchone()[0]
                if row[0] - held - sold < qty: raise OutOfStock(sku)
                self.db.execute("INSERT INTO reservations VALUES (?,?,?,?, 'active')", (rid, sku, qty, now + ttl_seconds))
                self.db.execute("COMMIT")
                return "active"
            except Exception:
                self.db.execute("ROLLBACK")
                raise

    def commit(self, rid):
        with self.lock:
            row = self.db.execute("SELECT state FROM reservations WHERE id=?", (rid,)).fetchone()
            if row is None: raise NotFound(rid)
            if row[0] == "committed": return "committed"
            if row[0] != "active": raise ValueError(f"cannot commit {row[0]} reservation")
            self.db.execute("UPDATE reservations SET state='committed' WHERE id=?", (rid,))
            return "committed"

    def release(self, rid):
        with self.lock:
            self.db.execute("UPDATE reservations SET state='released' WHERE id=? AND state='active'", (rid,))
            return "released"
