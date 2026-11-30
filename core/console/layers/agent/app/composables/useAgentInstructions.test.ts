import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, startEach, tick } from "../../../../test/composable.ts";
import { useAgentInstructions } from "./useAgentInstructions.ts";

startEach(import.meta.url);

const state = (s: string, hash = "", why = "") => ({ state: s, hash, why });
const at = (text: string, fingerprint: string, commit = state("committed", "abc1234")) => ({ text, fingerprint, commit });
const GET = "GET /api/agents/lead/instructions";
const PUT = "PATCH /api/agents/lead";   // the edit of the agent, its instructions alone
const mount = (refresh = async () => {}) => mountComposable(() => useAgentInstructions(ref("lead"), refresh));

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

test("a save sends the draft with the fingerprint it began from and the message, closes the editor and says where the commit stands", async () => {
  gateway.on(GET, () => at("Tu mènes.", "f1"));
  gateway.on(PUT, () => ({ agent: { id: "lead" }, instructions: at("Tu tranches.", "f2", state("committing")) }));
  let refreshed = 0;
  const { result, unmount } = await mount(async () => { refreshed++; });
  await result.edit();
  result.draft.value = "Tu tranches.";
  assert.equal(await result.save(), true);
  assert.deepEqual(gateway.to(PUT)[0]?.body, { instructions: "Tu tranches.", fingerprint: "f1", message: "agent(lead) : instructions" });
  assert.deepEqual([result.editing.value, result.commit.value?.state, refreshed], [false, "committing", 1]);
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
  gateway.on(PUT, () => ({ agent: { id: "lead" }, instructions: at("Tu tranches.", "f3") }));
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

test("the message of the commit is offered filled in, and what the Director writes there is what is sent", async () => {
  gateway.on(GET, () => at("a", "f1"));
  gateway.on(PUT, () => ({ agent: { id: "lead" }, instructions: at("b", "f2", state("committing")) }));
  const { result, unmount } = await mount();
  await result.edit();
  assert.equal(result.message.value, "agent(lead) : instructions");
  result.draft.value = "b"; result.message.value = "lead : plus de rigueur";
  await result.save();
  assert.equal((gateway.to(PUT)[0]?.body as { message: string }).message, "lead : plus de rigueur");
  await unmount();
});

test("the commit is read when the tab is shown, again every 2 s while it is going, and no more once it is committed", async () => {
  let now = state("committing");
  gateway.on(GET, () => at("a", "f1", now));
  const { result, unmount } = await mount();
  await settle();
  assert.equal(result.commit.value?.state, "committing");
  const first = gateway.to(GET).length;
  await tick(2000);
  assert.equal(gateway.to(GET).length, first + 1);
  now = state("committed", "abc1234");
  await tick(2000);
  assert.equal(result.commit.value?.hash, "abc1234");
  const atRest = gateway.to(GET).length;
  await tick(60_000);
  assert.equal(gateway.to(GET).length, atRest, "committed: the console rests");
  await unmount();
});

test("a tab that is not shown reads nothing", async () => {
  gateway.on(GET, () => at("a", "f1"));
  const { result, unmount } = await mountComposable(() => useAgentInstructions(ref("lead"), async () => {}, () => false));
  await settle();
  assert.equal(gateway.to(GET).length, 0);
  assert.equal(result.commit.value, null);
  await unmount();
});

test("retrying sends the same text under the file's present fingerprint, with the message, and shows the answer", async () => {
  gateway.on(GET, () => at("Tu tranches.", "f2", state("failed", "", "en pause")));
  gateway.on(PUT, () => ({ agent: { id: "lead" }, instructions: at("Tu tranches.", "f2", state("committing")) }));
  const { result, unmount } = await mount();
  await settle();
  assert.equal(result.commit.value?.why, "en pause");
  assert.equal(await result.retry(), true);
  assert.deepEqual(gateway.to(PUT)[0]?.body, { instructions: "Tu tranches.", fingerprint: "f2", message: "agent(lead) : instructions" });
  assert.equal(result.commit.value?.state, "committing");
  await unmount();
});
