import { test } from "node:test";
import assert from "node:assert/strict";
import { directorKeyOf, directorReturn, doorCurtain, foundingFault, type FoundingForm } from "./director.ts";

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

const GOOD: FoundingForm = { key: null, login: "jc", name: "", password: "x".repeat(12), again: "x".repeat(12) };
const fault = (over: Partial<FoundingForm>) => foundingFault({ ...GOOD, ...over });

test("a first login's form with nothing wrong has no fault", () => {
  assert.equal(foundingFault(GOOD), null);
  assert.equal(fault({ key: "k", login: "a".repeat(32), name: "é".repeat(60) }), null);
});

test("the faults come in the order of the fields, the key first when it is asked", () => {
  const all = { key: " ", login: "1", name: "a\nb", password: "x", again: "y" };
  assert.deepEqual(fault(all), { field: "key", problem: "empty" });
  assert.deepEqual(fault({ ...all, key: "k" }), { field: "login", problem: "login" });
  assert.deepEqual(fault({ ...all, key: "k", login: "jc" }), { field: "name", problem: "name" });
  assert.deepEqual(fault({ ...all, key: "k", login: "jc", name: "" }), { field: "password", problem: "short" });
  assert.deepEqual(fault({ password: "x".repeat(12), again: "y" }), { field: "again", problem: "mismatch" });
});

test("a blank required field is `empty`, a login and a name at their limits are judged", () => {
  assert.deepEqual(fault({ login: "  " }), { field: "login", problem: "empty" });
  assert.deepEqual(fault({ password: "", again: "" }), { field: "password", problem: "empty" });
  assert.equal(fault({ login: "a".repeat(33) })?.problem, "login");
  assert.equal(fault({ login: "9a" })?.problem, "login");
  assert.equal(fault({ name: "a".repeat(61) })?.problem, "name");
  assert.equal(fault({ name: " " + "a".repeat(60) + " " }), null);   // trimmed, as it is sent
  assert.equal(fault({ password: "x".repeat(11), again: "x".repeat(11) })?.problem, "short");
});
