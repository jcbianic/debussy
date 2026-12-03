import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { CHANGES } from "../../test/fixtures.ts";
import { cardDiffIsSeen, cardDiffSeenStore, cardDiffSeenWith } from "../utils/cardDiffSeen.ts";
import { useCardDiffSeen } from "./useCardDiffSeen.ts";

startEach(import.meta.url);

const store = () => globalThis.localStorage;
const clear = () => { store().removeItem(cardDiffSeenStore("42")); store().removeItem(cardDiffSeenStore("43")); };
const FILE = CHANGES[0]!;

test("two instances of one card share what is seen, without a remount", async () => {
  clear();
  const a = await mountComposable(() => useCardDiffSeen(() => "42"));
  const b = await mountComposable(() => useCardDiffSeen(() => "42"));
  a.result.mark(FILE, true);
  assert.equal(cardDiffIsSeen(b.result.seen.value, FILE), true);
  b.result.mark(FILE, false);
  assert.equal(cardDiffIsSeen(a.result.seen.value, FILE), false);
  await a.unmount();
  await b.unmount();
  clear();
});

test("another card is independent", async () => {
  clear();
  const a = await mountComposable(() => useCardDiffSeen(() => "42"));
  const b = await mountComposable(() => useCardDiffSeen(() => "43"));
  a.result.mark(FILE, true);
  assert.equal(cardDiffIsSeen(b.result.seen.value, FILE), false);
  await a.unmount();
  await b.unmount();
  clear();
});

test("nothing is read from the browser's storage while setting up: it is read at mounting, and written at each change", async () => {
  clear();
  store().setItem(cardDiffSeenStore("42"), JSON.stringify(cardDiffSeenWith({}, FILE, true)));
  const reads: string[] = [];
  const real = store().getItem.bind(store());
  store().getItem = (k: string) => { reads.push(k); return real(k); };
  let during: string[] = [];
  const m = await mountComposable(() => { const r = useCardDiffSeen(() => "42"); during = [...reads]; return r; });
  assert.deepEqual(during, [], "the initialiser reads nothing");
  assert.equal(cardDiffIsSeen(m.result.seen.value, FILE), true, "read once mounted");
  m.result.mark(FILE, false);
  await settle();
  assert.equal(store().getItem(cardDiffSeenStore("42")), null);
  m.result.mark(FILE, true);
  await settle();
  assert.deepEqual(JSON.parse(store().getItem(cardDiffSeenStore("42"))!), cardDiffSeenWith({}, FILE, true));
  await m.unmount();
  clear();
});

test("another card read when the card changes", async () => {
  clear();
  store().setItem(cardDiffSeenStore("43"), JSON.stringify(cardDiffSeenWith({}, FILE, true)));
  const id = ref("42");
  const m = await mountComposable(() => useCardDiffSeen(() => id.value));
  assert.equal(cardDiffIsSeen(m.result.seen.value, FILE), false);
  id.value = "43";
  await settle();
  assert.equal(cardDiffIsSeen(m.result.seen.value, FILE), true);
  await m.unmount();
  clear();
});
