# Performance: measure, locate, read the three parts

The instance records the time it spends, always, with nothing to switch on (card 162, ADR 0096). You never read its files: they are
internal. You read `debussy timing top --json`, whose help describes every field.

## 1. Measure

```bash
debussy timing top --json --since 1h          # the last hour; or --from T --to T (ISO 8601, UTC)
debussy timing top                            # the same as a table
```

The document has `"schema": 1` and a row per name, the longest total time first. A name is a route of the gateway
(`GET /cards/{card_id}`: the template, never the ids), `(none)` for a request that matched no route, or `timing`, the relevé's own cost.
`calls` and `total_s` say where the time goes as a whole; `mean_ms`, `p95_ms` and `max_ms` say how a call feels. A route at 50 ms called
10,000 times costs more than a route at 2 s called twice: rank by `total_s`, not by `max_ms`.

## 2. Locate

`where` is the file and the function of the code that serves the name (`debussy_gateway/card.py::show`), the same installed or in a
checkout. Start there. `slowest` gives the path and the duration of the slowest call, without its query string.

## 3. Read the three parts

`wait_share`, `held_share` and `outside_share` split `total_s` and add up to 1. They are shares, not remedies: conclude from them.

- `wait` is time spent waiting to take the ledger's lock: others hold it. The cure is rarely in this route.
- `held` is the time the lock was held, **SQL and Python run under it, together**. A high `held` says the work under the lock is
  long; reading the code says whether it is a query or the Python around it.
- `outside` is everything else: serialization, git, the network, a file, and, for a GET, its SQL.

**A GET reads apart (ADR 0095).** It runs on a connection of its own and takes no lock: its `held` is near zero by construction, and its
SQL time falls in `outside`. Do not read a GET's low `held` as "the database is fast".

## 4. Read `versions`

Each row, and the document, lists the Debussy versions (`version@commit`) that wrote the window. When `mixed_versions` is true, the
window spans an update: narrow it to one version before comparing anything.
