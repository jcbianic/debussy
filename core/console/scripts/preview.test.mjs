// What `preview.mjs` decides before it starts anything: its arguments.
import { test } from "node:test";
import assert from "node:assert/strict";
import { previewPort } from "./preview.mjs";

test("the console port is read from --console-port", () => {
  assert.equal(previewPort(["--console-port", "53117"]), 53117);
});

test("a missing or malformed console port is refused, with the usage", () => {
  for (const argv of [[], ["--console-port", "x"], ["--console-port", "0"], ["--console-port", "70000"]]) {
    assert.throws(() => previewPort(argv), /usage: node scripts\/preview\.mjs --console-port <port>/);
  }
});
