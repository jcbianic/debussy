import { mock, test } from "node:test";
import assert from "node:assert/strict";
import { soon } from "./soon.ts";

const settle = () => new Promise<void>((r) => { process.nextTick(r); });
const late = <T>(answer: T, ms: number) => new Promise<T>((r) => { setTimeout(() => r(answer), ms); });

test("an answer is waited for a moment, then the page goes on without it", async () => {
  mock.timers.enable({ apis: ["setTimeout"] });
  try {
    const said: unknown[] = [];
    void soon(late("quick", 40), true).then((v) => said.push(v));
    void soon(late("slow", 5_000), true).then((v) => said.push(v));
    mock.timers.tick(40); await settle();
    assert.deepEqual(said, ["quick"]);
    mock.timers.tick(39); await settle();
    assert.deepEqual(said, ["quick"], "80 ms, not less");
    mock.timers.tick(1); await settle();
    assert.deepEqual(said, ["quick", undefined]);
  } finally { mock.timers.reset(); }
});

test("a failure is said as it is; and in the browser, which holds back no page, the answer is waited for as long as it takes", async () => {
  await assert.rejects(soon(Promise.reject(new Error("502")), true), /502/);
  const answer = Promise.resolve("slow");
  assert.equal(soon(answer), answer);
});
