import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, startEach } from "../../../../test/composable.ts";
import { useAgentInstructions } from "./useAgentInstructions.ts";

startEach(import.meta.url);

const at = (text: string, fingerprint: string) => ({ text, fingerprint });
const GET = "GET /api/agents/lead/instructions";
const PUT = "PUT /api/agents/lead/instructions";
const mount = (refresh = async () => {}) => mountComposable(() => useAgentInstructions({ value: "lead" } as never, refresh));

test("an edit reads the file's text and fingerprint when it begins; save is not possible until the text changed", async () => {
  gateway.on(GET, () => at("Tu mènes.", "f1"));
  const { result, unmount } = await mount();
  assert.equal(await result.save(), false);   // nothing being edited
  assert.equal(await result.edit(), true);
  assert.deepEqual([result.editing.value, result.draft.value, result.dirty.value], [true, "Tu mènes.", false]);
  assert.equal(await result.save(), false);   // unchanged: nothing sent
  assert.equal(gateway.to(PUT).length, 0);
  await unmount();
});

test("a save sends the draft with the fingerprint it began from, closes the editor and says it is written, not committed", async () => {
  gateway.on(GET, () => at("Tu mènes.", "f1"));
  gateway.on(PUT, () => at("Tu tranches.", "f2"));
  let refreshed = 0;
  const { result, unmount } = await mount(async () => { refreshed++; });
  await result.edit();
  result.draft.value = "Tu tranches.";
  assert.equal(await result.save(), true);
  assert.deepEqual(gateway.to(PUT)[0]?.body, { text: "Tu tranches.", fingerprint: "f1" });
  assert.deepEqual([result.editing.value, result.written.value, refreshed], [false, true, 1]);
  await result.edit();
  assert.equal(result.written.value, false);   // a new edit forgets the last one's mention
  await unmount();
});

test("a file that moved is a conflict: the current text is read, the draft kept, and the diff says what the file now holds", async () => {
  let current = at("Tu mènes.", "f1");
  gateway.on(GET, () => current);
  gateway.on(PUT, () => { throw gateway.failure(409, "CHANGED"); });
  const { result, unmount } = await mount();
  await result.edit();
  result.draft.value = "Tu tranches.";
  current = at("Tu mènes bien.", "f2");
  assert.equal(await result.save(), false);
  assert.deepEqual([result.conflict.value?.fingerprint, result.draft.value, result.editing.value, result.failure.value], ["f2", "Tu tranches.", true, ""]);
  assert.deepEqual(result.gap.value, ["-Tu mènes.", "+Tu mènes bien."]);
  // restarting takes the new fingerprint and keeps the draft: the next save goes through with it, nothing is overwritten blind
  result.restart();
  assert.deepEqual([result.conflict.value, result.draft.value], [null, "Tu tranches."]);
  gateway.on(PUT, () => at("Tu tranches.", "f3"));
  assert.equal(await result.save(), true);
  assert.equal((gateway.to(PUT)[1]?.body as { fingerprint: string }).fingerprint, "f2");
  await unmount();
});

test("another refusal says nothing was written, keeps the editor open with its draft", async () => {
  gateway.on(GET, () => at("a", "f1"));
  gateway.on(PUT, () => { throw gateway.failure(422, "éditez-le à la main"); });
  const { result, unmount } = await mount();
  await result.edit();
  result.draft.value = "b";
  assert.equal(await result.save(), false);
  assert.deepEqual([result.editing.value, result.draft.value, result.failure.value, result.conflict.value], [true, "b", "éditez-le à la main", null]);
  await unmount();
});

test("leaving: an editor that changed nothing closes at once; a changed one asks first, and goes only once the Director agrees", async () => {
  gateway.on(GET, () => at("a", "f1"));
  const { result, unmount } = await mount();
  await result.edit();
  result.cancel();
  assert.deepEqual([result.editing.value, result.asking.value], [false, false]);
  await result.edit();
  result.draft.value = "b";
  result.cancel();
  assert.deepEqual([result.editing.value, result.asking.value], [true, true]);
  result.keep();
  assert.deepEqual([result.editing.value, result.asking.value, result.draft.value], [true, false, "b"]);
  result.cancel();
  result.abandon();
  assert.deepEqual([result.editing.value, result.asking.value, result.draft.value], [false, false, ""]);
  await unmount();
});

test("an unreadable file says why and opens nothing", async () => {
  gateway.on(GET, () => { throw gateway.failure(404, "pas de fichier"); });
  const { result, unmount } = await mount();
  assert.equal(await result.edit(), false);
  assert.deepEqual([result.editing.value, result.failure.value], [false, "pas de fichier"]);
  await unmount();
});
