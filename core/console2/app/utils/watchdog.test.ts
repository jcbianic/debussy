import { test } from "node:test";
import assert from "node:assert/strict";
import { createWatchdog } from "./watchdog.ts";

const wait = (ms: number) => new Promise((ok) => setTimeout(ok, ms));

test("un flux muet fait expirer le chien de garde", async () => {
  let expired = 0;
  createWatchdog(() => expired++, 30).arm();
  await wait(80);
  assert.equal(expired, 1);
});
test("chaque signe de vie réarme le délai", async () => {
  let expired = 0;
  const dog = createWatchdog(() => expired++, 60);
  dog.arm();
  for (let i = 0; i < 4; i++) { await wait(30); dog.arm(); }
  assert.equal(expired, 0);
  await wait(110);
  assert.equal(expired, 1);
});
test("stop désarme sans expirer", async () => {
  let expired = 0;
  const dog = createWatchdog(() => expired++, 30);
  dog.arm();
  dog.stop();
  await wait(80);
  assert.equal(expired, 0);
});
