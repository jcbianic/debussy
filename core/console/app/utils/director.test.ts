import { test } from "node:test";
import assert from "node:assert/strict";
import { directorKeyOf, directorReturn } from "./director.ts";

test("the key comes in the link's fragment", () => {
  assert.equal(directorKeyOf("#Ab-9_x"), "Ab-9_x");
  assert.equal(directorKeyOf(""), "");
  assert.equal(directorKeyOf("#ma%20cl%C3%A9"), "ma clé");   // one the Director wrote, as a browser encodes it
  assert.equal(directorKeyOf("#100%"), "100%");
});

test("once the key is given, the console goes to the page asked for, never elsewhere", () => {
  assert.equal(directorReturn("/boards/self?view=x"), "/boards/self?view=x");
  for (const then of [undefined, ["/a"], "", "boards", "//evil.example", "/\\evil.example", "https://evil.example", "/login?then=/a"])
    assert.equal(directorReturn(then), "/", String(then));
});
