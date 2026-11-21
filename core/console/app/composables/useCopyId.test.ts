import { test } from "node:test";
import assert from "node:assert/strict";
import { copyText } from "./useCopyId.ts";

test("what reaches the clipboard is the id, exactly", async () => {
  const written: string[] = [];
  assert.equal(await copyText("k7m2qx", async (t) => { written.push(t); }), true);
  assert.deepEqual(written, ["k7m2qx"]);
});

test("a clipboard that refuses is reported, not thrown", async () => {
  assert.equal(await copyText("k7m2qx", async () => { throw new Error("denied"); }), false);
});
