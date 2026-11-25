import { test } from "node:test";
import assert from "node:assert/strict";
import { directorKeyOf, directorReturn, doorCurtain } from "./director.ts";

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

test("the door's curtain: a read that failed is `failed` at once, a retry waits, else the reach is followed", () => {
  assert.equal(doorCurtain("up", false, false), "up");
  assert.equal(doorCurtain("down", false, false), "down");
  assert.equal(doorCurtain("failed", false, false), "failed");
  assert.equal(doorCurtain("up", true, false), "failed");   // nothing answered the reading of /api/director: no form that cannot succeed
  assert.equal(doorCurtain("down", true, false), "failed");
  assert.equal(doorCurtain("up", true, true), "down");   // « Réessayer » is under way
  assert.equal(doorCurtain("failed", true, true), "down");
  assert.equal(doorCurtain("up", false, true), "down");
});
