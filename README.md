# StockGuard

An inventory reservation service backed by SQLite. Reservations hold stock for a limited time, expire if they are not committed, and convert to sales on commit. The availability math runs inside immediate transactions, so concurrent reservations can never oversell.

## What it does

- **Reservations with a TTL** — `reserve` holds a quantity of a SKU until an expiry time. Holds reduce availability immediately; expired holds are released lazily on the next read or write.
- **Oversell protection** — availability is computed as on-hand minus active holds minus committed sales, checked and written inside a `BEGIN IMMEDIATE` transaction. A reservation that exceeds availability raises `OutOfStock`.
- **Idempotent reservation ids** — reserving again with an existing reservation id returns its current state instead of creating a second hold, which makes client retries safe.
- **Commit and release** — committing an active reservation converts it to a sale (stock stays consumed after the TTL passes); releasing frees the hold. Committing an expired or released reservation is rejected.
- **Concurrency proof** — the test suite races 16 threads reserving against 5 units of stock and asserts exactly 5 winners and 0 oversell.

## Tech stack

- Python 3, standard library only (`sqlite3`, `threading`, `time`). No dependencies.

## How to run it

The service is a class with an in-memory database by default, or a file path for persistence:

```python
from stockguard import StockGuard

sg = StockGuard()              # or StockGuard("inventory.db")
sg.add_stock("SKU-1", 5)
sg.reserve("r-1", "SKU-1", 2, ttl_seconds=900)
sg.available("SKU-1")          # 3
sg.commit("r-1")               # converts the hold to a sale
```

## Tests

```bash
python3 -m unittest discover -s tests
```

10 tests, all passing. They cover initial availability, holds reducing availability, oversell rejection, idempotent reserve, expiry freeing stock, commit semantics, release, unknown SKUs, and the 16-thread concurrency race.

## Limitations

- Single-node SQLite; there is no distributed locking or multi-process coordination.
- No HTTP layer. The transactional reservation core is the subject of the project; an API would wrap it.
