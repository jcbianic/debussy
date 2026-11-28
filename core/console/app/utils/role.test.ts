import { test } from "node:test";
import assert from "node:assert/strict";
import { ROLE_HUES, isDirectorKey, roleHue, roleHues } from "./role.ts";

/** Two roles that the hash drops in one slot, and a third in another: found, not written down, so the test follows the hash. */
const words = ["architect", "ux-designer", "product-owner", "developer", "card-handler", "reviewer", "tester", "writer", "planner", "analyst"];
const clash = (() => {
  for (const a of words) for (const b of words) if (a < b && roleHue(a) === roleHue(b)) return [a, b] as const;
  throw new Error("no two of the words share a slot");
})();

test("a role alone keeps its hashed slot; no role stays neutral and takes none", () => {
  assert.equal(roleHues(["tester"]).get("tester"), roleHue("tester"));
  assert.equal(roleHues(["", clash[0]]).get(""), "none");
  assert.equal(roleHues(["", clash[0], clash[1]]).get(clash[1]), String((Number(roleHue(clash[1])) % ROLE_HUES) + 1), "the neutral one took no slot");
});

test("two roles on the same slot: the first keeps it, the second takes the next free one, and both stay distinct", () => {
  const hues = roleHues([clash[0], clash[1]]);
  assert.equal(hues.get(clash[0]), roleHue(clash[0]));
  assert.notEqual(hues.get(clash[1]), hues.get(clash[0]));
  assert.equal(hues.get(clash[1]), String((Number(roleHue(clash[1])) % ROLE_HUES) + 1), "the slot after the one it hashed to");
});

test("the order of arrival decides: the same roles in the other order swap who keeps the slot", () => {
  const [a, b] = clash;
  assert.equal(roleHues([a, b]).get(a), roleHue(a));
  assert.equal(roleHues([b, a]).get(b), roleHue(b));
  assert.notEqual(roleHues([b, a]).get(a), roleHue(a));
});

test("a newcomer repaints nobody: the roles already there keep their colour when one more arrives", () => {
  const before = roleHues(words.slice(0, 5));
  for (let n = 6; n <= words.length; n++) {
    const after = roleHues(words.slice(0, n));
    for (const w of words.slice(0, 5)) assert.equal(after.get(w), before.get(w), `${w} with ${n} roles`);
  }
});

test("each of 7 roles has a colour of its own, and past 7 slots are shared", () => {
  const seven = roleHues(words.slice(0, 7));
  assert.equal(new Set(seven.values()).size, 7);
  const all = roleHues(words);
  assert.equal(all.size, words.length);
  for (const hue of all.values()) assert.ok(Number(hue) >= 1 && Number(hue) <= ROLE_HUES);
});

test("a role told twice is one role", () => {
  assert.equal(roleHues(["architect", "architect", "developer"]).size, 2);
});

test("a Director is anonymous or named, whatever it is signed with; nothing else is one", () => {
  for (const key of ["director", "director:alice"]) assert.ok(isDirectorKey(key), key);
  for (const key of ["", "directors", "engine:sweep", "external", "a1b2c3"]) assert.ok(!isDirectorKey(key), key);
});
