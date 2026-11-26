# Performance: measure, locate, read the three parts

The instance records the time it spends, always, with nothing to switch on (card 162, ADR 0100). You never read its files: they are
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

## 5. Compare

After a change is delivered and its version runs on the instance, set the window before it against the window after:

```bash
debussy timing compare --json --before 2026-11-24T08:00:00Z..2026-11-24T12:00:00Z --after 2026-11-25T08:00:00Z..2026-11-25T12:00:00Z
```

The "after" exists only once the version carrying the change runs on the instance and has served requests: there is nothing to compare
before that, and a window that spans the update has `mixed_versions` true (read `versions` of each side, section 4). Pick two windows of
the same kind (same hours, same load): a night against a working day compares the load, not the change.

Each row has `n_before` and `n_after`, `mean_ratio` (after over before), both p95, and a `verdict` by a fixed rule, printed in the
document's `rule`: `better` at a ratio of 0.8 or less, `worse` at 1.25 or more, `same` between; `thin` when either side has fewer than
30 calls, or the name is on one side only. `thin` is not a result: widen the windows. A `same` is a result: the change did not move that
name.

Days older than yesterday are kept by the hour: a window that touches one is rounded out to whole hours, and `resolution` says `hour`
with the bounds actually read. A day that reached its cap (10 MB) says `truncated` in `top` and is incomplete after that hour.

## 6. Write the query test

Before the version runs on the instance there is no "after" to compare, so prove the gain in CI: count the SQL statements of the verb
you changed. The ledger counts them in any `metered()` scope (`execute` and `executemany`, readers' included; `executescript`, the
migrations, is not counted), and the count says nothing of the text or the values.

```python
with ledger.metered() as took:
    sessions.names(ids)              # the verb of the brick, as the route calls it
assert took.statements <= 3          # constant: the same for 1 id as for 10
```

Run the verb for N = 1 and for N = 10 and assert the same bound: an N+1 grows with N, a fix does not. Write the test in the worktree
of the card, in the brick's own tests, through its interface (`world.ledger.metered()` in the suite); no `timing` is involved.
`statements_per_call` of `top` and `compare` is the same count, averaged per call on the instance. A test holds this example against a
real verb (`test_the_query_test_of_the_method_holds`).
