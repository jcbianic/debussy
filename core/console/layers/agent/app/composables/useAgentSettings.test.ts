import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { useAgentSettings } from "./useAgentSettings.ts";

startEach(import.meta.url);

test("a click is sent as a PATCH of the field alone, the page is read again and the save is counted", async () => {
  gateway.on("PATCH /api/agents/lead", () => ({ id: "lead" }));
  let read = 0;
  const { result, unmount } = await mountComposable(() => useAgentSettings(ref("lead"), async () => { read++; }));
  assert.equal(result.saved.value, 0);
  assert.equal(await result.save({ model: "opus" }), true);
  assert.deepEqual(gateway.to("PATCH /api/agents/lead")[0]!.body, { model: "opus" });
  assert.equal(read, 1);
  assert.equal(result.saved.value, 1);
  await unmount();
});

test("the default is sent as an empty value, which removes the key", async () => {
  gateway.on("PATCH /api/agents/lead", () => ({ id: "lead" }));
  const { result, unmount } = await mountComposable(() => useAgentSettings(ref("lead"), async () => {}));
  await result.save({ effort: "" });
  assert.deepEqual(gateway.to("PATCH /api/agents/lead")[0]!.body, { effort: "" });
  await unmount();
});

test("a refusal of the brick is kept in failure as it said it; nothing is read again nor counted saved", async () => {
  gateway.on("PATCH /api/agents/lead", () => { throw gateway.failure(422, "éditez-le à la main"); });
  let read = 0;
  const { result, unmount } = await mountComposable(() => useAgentSettings(ref("lead"), async () => { read++; }));
  assert.equal(await result.save({ model: "opus" }), false);
  assert.match(result.failure.value, /éditez-le à la main/);
  assert.equal(read, 0);
  assert.equal(result.saved.value, 0);
  await unmount();
});

test("a switch of harness says what it dropped, and the next save forgets it", async () => {
  gateway.on("PATCH /api/agents/lead", (req: { body?: unknown }) => ({ agent: { id: "lead" }, dropped: (req.body as { harness?: string }).harness ? [{ key: "model", value: "opus" }, { key: "effort", value: "xhigh" }] : [] }));
  const { result, unmount } = await mountComposable(() => useAgentSettings(ref("lead"), async () => {}));
  assert.equal(await result.save({ harness: "vibe" }), true);
  assert.deepEqual(gateway.to("PATCH /api/agents/lead")[0]!.body, { harness: "vibe" });
  assert.deepEqual(result.dropped.value, [{ key: "model", value: "opus" }, { key: "effort", value: "xhigh" }]);
  await result.save({ effort: "" });
  assert.deepEqual(result.dropped.value, []);
  await unmount();
});

test("a refused switch is kept apart as refused, not as the failure of a segment", async () => {
  gateway.on("PATCH /api/agents/lead", () => { throw gateway.failure(409, "Mistral Vibe n'est pas connecté."); });
  const { result, unmount } = await mountComposable(() => useAgentSettings(ref("lead"), async () => {}));
  assert.equal(await result.save({ harness: "vibe" }), false);
  assert.match(result.refused.value, /Mistral Vibe n'est pas connecté/);
  assert.equal(result.failure.value, "");
  await unmount();
});

test("a field is saving from the click until the page is read again, then taken", async () => {
  gateway.on("PATCH /api/agents/lead", () => ({ id: "lead" }));
  let release!: () => void;
  const reading = new Promise<void>((r) => { release = r; });
  const { result, unmount } = await mountComposable(() => useAgentSettings(ref("lead"), () => reading));
  assert.deepEqual(result.fields.value, {});
  const saving = result.save({ model: "opus" });
  await settle();
  assert.deepEqual(result.fields.value.model, { state: "saving", value: "opus", why: "" });
  assert.equal(result.fields.value.effort, undefined);
  release();
  await saving;
  assert.deepEqual(result.fields.value.model, { state: "taken", value: "opus", why: "" });
  await unmount();
});

test("a taken field stays taken while another is saved; its own next click starts it again", async () => {
  gateway.on("PATCH /api/agents/lead", () => ({ id: "lead" }));
  const { result, unmount } = await mountComposable(() => useAgentSettings(ref("lead"), async () => {}));
  await result.save({ model: "opus" });
  await result.save({ effort: "high" });
  assert.equal(result.fields.value.model?.state, "taken");
  assert.equal(result.fields.value.effort?.state, "taken");
  await unmount();
});

test("a refused field says why, and nothing is read again", async () => {
  gateway.on("PATCH /api/agents/lead", () => { throw gateway.failure(422, "éditez-le à la main"); });
  const { result, unmount } = await mountComposable(() => useAgentSettings(ref("lead"), async () => {}));
  await result.save({ effort: "high" });
  assert.equal(result.fields.value.effort?.state, "refused");
  assert.match(result.fields.value.effort!.why, /éditez-le à la main/);
  await unmount();
});

test("a switch of harness is the field harness", async () => {
  gateway.on("PATCH /api/agents/lead", () => ({ agent: { id: "lead" }, dropped: [] }));
  const { result, unmount } = await mountComposable(() => useAgentSettings(ref("lead"), async () => {}));
  await result.save({ harness: "vibe" });
  assert.equal(result.fields.value.harness?.state, "taken");
  await unmount();
});
