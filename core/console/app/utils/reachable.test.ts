import { test } from "node:test";
import assert from "node:assert/strict";
import { CURTAIN_DELAY_MS, DOWN_AFTER, FAILED_AFTER_MS, MIN_SHOWN_MS, REACHABLE, reachAfterRead, reachCanLeave, isUnreachable, reachRetry, reachReturn, reachWait } from "./reachable.ts";

const down = () => reachAfterRead(reachAfterRead(REACHABLE, true, 1000), true, 1000);

test("a read that fails leaves the page up, two in a row make it down", () => {
  const one = reachAfterRead(REACHABLE, true, 1000);
  assert.equal(one.state, "up");
  const two = reachAfterRead(one, true, 2000);
  assert.deepEqual([two.state, two.since], ["down", 2000]);
  assert.equal(DOWN_AFTER, 2);
});

test("a read that answers resets the count, a refusal or a server error included: the server is there", () => {
  const miss = reachAfterRead(REACHABLE, true, 1000);
  assert.equal(reachAfterRead(reachAfterRead(miss, false, 1500), true, 2000).state, "up");
});

test("only a network error and a 502, 503 or 504 are a failed read: never 401, another 4xx or a 500", () => {
  for (const status of [502, 503, 504]) assert.equal(isUnreachable({ status }), true, String(status));
  for (const status of [200, 304, 401, 403, 404, 422, 500]) assert.equal(isUnreachable({ status }), false, String(status));
  assert.equal(isUnreachable(undefined), true);   // no answer at all: the network
  assert.equal(isUnreachable(new TypeError("Failed to fetch")), true);
});

test("once down, reads say nothing more: the probe alone decides", () => {
  const d = down();
  assert.equal(reachAfterRead(d, false, 5000), d);
  assert.equal(reachAfterRead(d, true, 5000), d);
});

test("after 3 minutes down, failed; before, still down", () => {
  const d = down();
  assert.equal(reachWait(d, 1000 + FAILED_AFTER_MS - 1).state, "down");
  assert.equal(reachWait(d, 1000 + FAILED_AFTER_MS).state, "failed");
  assert.equal(FAILED_AFTER_MS, 180_000);
  assert.equal(reachWait(REACHABLE, 10 ** 9).state, "up");
});

test("reachRetry starts the delay again", () => {
  const failed = reachWait(down(), 1000 + FAILED_AFTER_MS);
  const again = reachRetry(failed, 500_000);
  assert.deepEqual([again.state, again.since], ["down", 500_000]);
  assert.equal(reachWait(again, 500_000 + FAILED_AFTER_MS - 1).state, "down");
  assert.equal(reachRetry(REACHABLE, 5), REACHABLE);   // nothing to reachRetry while up
});

test("a curtain that was shown stays at least 600 ms; one never shown leaves at once", () => {
  const d = down();
  assert.equal(MIN_SHOWN_MS, 600);
  assert.equal(reachCanLeave(d, 1000 + CURTAIN_DELAY_MS + MIN_SHOWN_MS - 1), false);
  assert.equal(reachCanLeave(d, 1000 + CURTAIN_DELAY_MS + MIN_SHOWN_MS), true);
  assert.equal(reachCanLeave(REACHABLE, 0), true);
});

test("back: the same build refreshes the data, another reloads the page", () => {
  assert.equal(reachReturn("abc", "abc"), "refresh");
  assert.equal(reachReturn("def", "abc"), "reload");
  assert.equal(reachReturn(undefined, "abc"), "refresh");   // the manifest could not be read: keep the drafts
});
