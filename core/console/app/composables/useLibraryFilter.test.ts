import { test } from "node:test";
import assert from "node:assert/strict";
import { mountComposable, nuxt, settle, shallowRef, startEach, tick } from "../../test/composable.ts";
import { useLibraryFilter } from "./useLibraryFilter.ts";

startEach(import.meta.url);

test("the source is the address's; choosing one writes it there and keeps the rest of the query, and none removes it", async () => {
  nuxt.route.query = { x: "1" };
  const { result, unmount } = await mountComposable(() => useLibraryFilter(() => ["acme/s"]));
  assert.deepEqual(result.filter.value, { source: "", q: "" });
  await result.setSource("acme/s");
  assert.deepEqual(nuxt.route.query, { x: "1", source: "acme/s" });
  assert.deepEqual(result.filter.value, { source: "acme/s", q: "" });
  await result.setSource("");
  assert.deepEqual(nuxt.route.query, { x: "1" });
  await unmount();
});

test("a source no longer plugged is taken out of the address once the sources are read", async () => {
  nuxt.route.query = { source: "gone/s", x: "1" };
  const known = shallowRef<string[] | null>(null);
  const { unmount } = await mountComposable(() => useLibraryFilter(() => known.value));
  assert.deepEqual(nuxt.route.query, { source: "gone/s", x: "1" }, "nothing is known yet: nothing is taken out");
  known.value = ["acme/s"];
  await settle();
  assert.deepEqual(nuxt.route.query, { x: "1" });
  await unmount();
});

test("a source still plugged stays in the address, and so does one while the sources could not be read", async () => {
  nuxt.route.query = { source: "acme/s" };
  const known = shallowRef<string[] | null | undefined>(undefined);
  const { unmount } = await mountComposable(() => useLibraryFilter(() => known.value));
  known.value = null;
  await settle();
  assert.deepEqual(nuxt.route.query, { source: "acme/s" });
  known.value = ["acme/s", "b/t"];
  await settle();
  assert.deepEqual(nuxt.route.query, { source: "acme/s" });
  await unmount();
});

test("the term filters as it is typed, and the address follows 150 ms after the last key, the rest of the query kept", async () => {
  nuxt.route.query = { source: "acme/s", x: "1" };
  const { result, unmount } = await mountComposable(() => useLibraryFilter(() => ["acme/s"]));
  result.setTerm("jus");
  assert.deepEqual([result.term.value, result.filter.value], ["jus", { source: "acme/s", q: "jus" }]);
  await tick(100);
  assert.deepEqual(nuxt.route.query, { source: "acme/s", x: "1" }, "the address waits");
  await tick(50);
  assert.deepEqual(nuxt.route.query, { source: "acme/s", x: "1", q: "jus" });
  await unmount();
});

test("a quick typing is written once, with its last word, and the term is never overwritten by an address that lags", async () => {
  const { result, unmount } = await mountComposable(() => useLibraryFilter(() => []));
  result.setTerm("j");
  await tick(100);
  result.setTerm("ju");
  await tick(100);
  assert.deepEqual(nuxt.route.query, {}, "the timer started again");
  nuxt.route.query = { q: "j" };
  await settle();
  assert.equal(result.term.value, "ju");
  await tick(50);
  assert.deepEqual(nuxt.route.query, { q: "ju" });
  await unmount();
});

test("a term emptied leaves the address, and the source chosen keeps the term", async () => {
  nuxt.route.query = { q: "tdd" };
  const { result, unmount } = await mountComposable(() => useLibraryFilter(() => ["acme/s"]));
  assert.equal(result.term.value, "tdd", "a link gives the field its term");
  result.setTerm("tdd!");
  await result.setSource("acme/s");
  assert.deepEqual(nuxt.route.query, { q: "tdd!", source: "acme/s" }, "even one the address does not say yet");
  result.setTerm("");
  await tick(150);
  assert.deepEqual(nuxt.route.query, { source: "acme/s" });
  await unmount();
});

test("an address that changes while nothing is typed (the back button, a link) gives the field its term", async () => {
  const { result, unmount } = await mountComposable(() => useLibraryFilter(() => []));
  nuxt.route.query = { q: "justesse" };
  await settle();
  assert.equal(result.term.value, "justesse");
  nuxt.route.query = {};
  await settle();
  assert.equal(result.term.value, "");
  await unmount();
});

test("the address of what was typed does not trim the field: a space after a word stays for the next one", async () => {
  const { result, unmount } = await mountComposable(() => useLibraryFilter(() => []));
  result.setTerm("deux ");
  await tick(150);
  assert.deepEqual(nuxt.route.query, { q: "deux" });
  assert.deepEqual([result.term.value, result.filter.value.q], ["deux ", "deux"]);
  await unmount();
});
