import { test } from "node:test";
import assert from "node:assert/strict";
import { backToList, openAlone, openInPlace, readingEscapes, stepInView, type AloneEnv, type ReframeEnv } from "./threadsReframe.ts";

const setup = (tops: Record<string, number>, after: Record<string, number> = tops, room = Infinity) => {
  const did: unknown[] = [];
  let now = tops;
  let scrolled = 0;
  const env: ReframeEnv = { top: (k) => (now[k] === undefined ? undefined : now[k]! - scrolled), scrollBy: (dy) => { const by = Math.max(-room, dy); scrolled += by; did.push(["scroll", dy]); }, lower: (px) => did.push(["lower", px]), reveal: (k) => did.push(["reveal", k]), settle: async () => {} };
  return { env, did, change: () => { now = after; } };
};

test("631:C4 the row clicked keeps its height on the screen", async () => {
  const s = setup({ a: 300 }, { a: 420 });
  await openInPlace("a", s.change, s.env);
  assert.deepEqual(s.did, [["scroll", 120]]);
});

test("a row that did not move scrolls nothing", async () => {
  const s = setup({ a: 300 });
  await openInPlace("a", s.change, s.env);
  assert.deepEqual(s.did, []);
});

test("631:C5 after a step the row read is brought into view", async () => {
  const s = setup({ a: 300 });
  await stepInView(() => "b", s.change, s.env);
  assert.deepEqual(s.did, [["reveal", "b"]]);
});

test("631:C4 at the head of the page, where it cannot scroll back, the list is lowered by what the row went up, unless the reading closes", async () => {
  const s = setup({ a: 300 }, { a: 235 }, 0);
  await openInPlace("a", s.change, s.env);
  assert.deepEqual(s.did, [["scroll", -65], ["lower", 65]]);
  const closing = setup({ a: 300 }, { a: 235 }, 0);
  await openInPlace("a", closing.change, closing.env, false);
  assert.deepEqual(closing.did, [["scroll", -65]]);
});

const alone = (at: number) => {
  const did: unknown[] = [];
  let y = at;
  const env: AloneEnv = { height: () => y, goTo: (to) => { y = to; did.push(["go", to]); }, focusTitle: () => did.push("title"), focusRow: (k) => did.push(["row", k]), settle: async () => {} };
  return { env, did };
};

test("631:C15 alone, the reading starts at its head; « ← » gives the list back at the height it was left, the focus on its row", async () => {
  const s = alone(640);
  const was = await openAlone(() => s.did.push("open"), s.env);
  assert.deepEqual(s.did, ["open", ["go", 0], "title"]);
  s.did.length = 0;
  await backToList("a", was, () => s.did.push("hide"), s.env);
  assert.deepEqual(s.did, ["hide", ["go", 640], ["row", "a"]]);
});

test("631:C16 Échap closes the reading, but not from a field or a dialog, nor once taken", () => {
  const from = (inside: string, o: Partial<KeyboardEvent> = {}) => readingEscapes({ key: "Escape", defaultPrevented: false, target: { closest: (s: string) => (inside && s.includes(inside) ? {} : null) } as unknown as EventTarget, ...o });
  assert.equal(from(""), true);
  assert.equal(from("textarea"), false);
  assert.equal(from("input"), false);
  assert.equal(from("[role=dialog]"), false);
  assert.equal(from("", { defaultPrevented: true }), false);
  assert.equal(from("", { key: "j" }), false);
});
