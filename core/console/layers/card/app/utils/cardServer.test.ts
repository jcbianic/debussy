import { test } from "node:test";
import assert from "node:assert/strict";
import { cardServerBadge, cardServerPeriod, cardServerUrl } from "./cardServer.ts";

test("the server opens on the other host than the console's: a cookie knows no port (ADR 0097)", () => {
  assert.equal(cardServerUrl("127.0.0.1", 51734, "/panier"), "http://localhost:51734/panier");
  assert.equal(cardServerUrl("localhost", 51734, ""), "http://127.0.0.1:51734");
  assert.equal(cardServerUrl("debussy.local", 8080, "/"), "http://127.0.0.1:8080/");
  assert.equal(cardServerUrl("", 5173, ""), "http://127.0.0.1:5173");   // no host known (the server's render): never the console's
});

test("the read repeats every 2 s while it starts, every 15 s while it runs, and not at all otherwise", () => {
  assert.equal(cardServerPeriod("starting"), 2000);
  assert.equal(cardServerPeriod("up"), 15000);
  for (const state of ["off", "failed", undefined, ""]) assert.equal(cardServerPeriod(state), 0, String(state));
});

test("the badge says the gap in a key, a tone and a number; none without a drift", () => {
  const d = (gap: string, ahead: number | null, modified: number) => ({ gap, ahead, modified, deposited: "a1b2c3d", head: "f4e5d6c" });
  assert.deepEqual(cardServerBadge(d("at", 0, 0)), { key: "at", tone: "ok", n: 0 });
  assert.deepEqual(cardServerBadge(d("ahead", 3, 0)), { key: "ahead", tone: "warn", n: 3 });
  assert.deepEqual(cardServerBadge(d("modified", 3, 4)), { key: "modified", tone: "warn", n: 4 });
  assert.deepEqual(cardServerBadge(d("elsewhere", null, 0)), { key: "elsewhere", tone: "warn", n: 0 });
  assert.equal(cardServerBadge(null), null);
  assert.equal(cardServerBadge(undefined), null);
});
