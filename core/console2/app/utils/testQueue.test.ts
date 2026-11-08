import { test } from "node:test";
import assert from "node:assert/strict";
import { testQueueLine } from "./testQueue.ts";

const T0 = Date.parse("2026-10-28T09:00:00.000Z");
const at = (min: number) => new Date(T0 + min * 60_000).toISOString();

test("une suite en file dit son rang et depuis quand elle attend", () => {
  assert.equal(testQueueLine({ state: "queued", since: at(0), position: 2, requeues: 0 }, T0 + 4 * 60_000), "Tests en file, 2e, depuis 4 min");
  assert.equal(testQueueLine({ state: "queued", since: at(0), position: 1, requeues: 0 }, T0 + 10_000), "Tests en file, 1er, depuis moins d'1 min");
});

test("une suite en cours dit depuis quand elle tourne et le délai qu'il lui reste", () => {
  assert.equal(testQueueLine({ state: "running", since: at(0), deadline: at(10), requeues: 0 }, T0 + 6 * 60_000), "Tests en cours depuis 6 min, délai dans 4 min");
  assert.equal(testQueueLine({ state: "running", since: at(0), deadline: at(10), requeues: 0 }, T0 + 11 * 60_000), "Tests en cours depuis 11 min, délai dépassé");
});

test("une remise en file après dépassement de délai se lit sur la ligne", () => {
  assert.equal(testQueueLine({ state: "queued", since: at(0), position: 1, requeues: 1, retryable: true }, T0 + 2 * 60_000), "Tests en file, 1er, depuis 2 min (remise en file ×1)");
});
