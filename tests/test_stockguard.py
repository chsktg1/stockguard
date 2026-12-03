import os, sys, threading, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from stockguard import StockGuard, OutOfStock, NotFound

class T(unittest.TestCase):
    def setUp(self):
        self.g = StockGuard(); self.g.add_stock("SKU1", 10)
    def test_available_initial(self): self.assertEqual(self.g.available("SKU1"), 10)
    def test_reserve_reduces_available(self):
        self.g.reserve("r1", "SKU1", 4, now=1000)
        self.assertEqual(self.g.available("SKU1", now=1001), 6)
    def test_oversell_rejected(self):
        self.g.reserve("r1", "SKU1", 8, now=1000)
        with self.assertRaises(OutOfStock): self.g.reserve("r2", "SKU1", 3, now=1001)
    def test_idempotent_reserve(self):
        self.g.reserve("r1", "SKU1", 4, now=1000)
        self.assertEqual(self.g.reserve("r1", "SKU1", 4, now=1002), "active")
        self.assertEqual(self.g.available("SKU1", now=1003), 6)
    def test_expiry_frees_stock(self):
        self.g.reserve("r1", "SKU1", 10, ttl_seconds=60, now=1000)
        self.assertEqual(self.g.available("SKU1", now=1061), 10)
    def test_commit_keeps_stock_consumed_after_expiry(self):
        self.g.reserve("r1", "SKU1", 4, ttl_seconds=60, now=1000)
        self.g.commit("r1")
        self.assertEqual(self.g.available("SKU1", now=5000), 6)
    def test_release_frees_stock(self):
        self.g.reserve("r1", "SKU1", 4, now=1000); self.g.release("r1")
        self.assertEqual(self.g.available("SKU1", now=1001), 10)
    def test_commit_expired_rejected(self):
        self.g.reserve("r1", "SKU1", 4, ttl_seconds=10, now=1000)
        self.g.available("SKU1", now=2000)  # triggers expiry
        with self.assertRaises(ValueError): self.g.commit("r1")
    def test_unknown_sku(self):
        with self.assertRaises(NotFound): self.g.reserve("r9", "NOPE", 1, now=1000)
    def test_concurrent_reservations_never_oversell(self):
        g = StockGuard(); g.add_stock("SKU2", 5)
        results = []
        def try_reserve(i):
            try: g.reserve(f"c{i}", "SKU2", 1, now=1000); results.append("ok")
            except OutOfStock: results.append("oos")
        threads = [threading.Thread(target=try_reserve, args=(i,)) for i in range(16)]
        for t in threads: t.start()
        for t in threads: t.join()
        self.assertEqual(results.count("ok"), 5)
        self.assertEqual(g.available("SKU2", now=1001), 0)
if __name__ == "__main__": unittest.main()
