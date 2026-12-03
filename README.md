# StockGuard
Inventory reservation service (Python 3, stdlib only, SQLite). Reservations hold stock with a TTL, expire lazily, and commit to sales; idempotent reservation ids make retries safe. Concurrency proof: 16 threads racing for 5 units produce exactly 5 winners and 0 oversell, inside SQLite immediate transactions.
Run: `python3 -m unittest discover -s tests` — 10 tests.
Honest limits: single-node SQLite, no HTTP layer; the transactional core is the subject.
