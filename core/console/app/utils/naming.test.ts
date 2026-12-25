import { test } from "node:test";
import assert from "node:assert/strict";
import { pageNaming } from "./naming.ts";

test("the header is drawn on what the page says, once the page is there, even said before its reads had come", async () => {
  const page = pageNaming(), told: string[] = [];
  let name = "";
  page.say(() => { told.push(name); });
  const drawn = page.drawn();
  await Promise.resolve();
  assert.deepEqual(told, [], "the page is not there yet");
  name = "Flux";
  page.there();
  await drawn;
  assert.deepEqual(told, ["Flux"]);
});

test("a page that draws itself in no frame is not waited for for ever: what it says then is told to no one, for the header is drawn", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const page = pageNaming(), told: string[] = [];
  let there = false;
  const drawn = page.drawn().then(() => { there = true; });
  t.mock.timers.tick(999);
  await new Promise<void>((r) => { process.nextTick(r); });
  assert.equal(there, false, "a page whose reads are long is waited for: it holds its answer anyway");
  t.mock.timers.tick(1);
  await drawn;
  page.say(() => { told.push("Flux"); });
  page.there();
  await Promise.resolve();
  assert.deepEqual(told, []);
});
