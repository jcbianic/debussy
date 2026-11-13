import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { useCardArtifactTalk } from "./useCardArtifactTalk.ts";

startEach(import.meta.url);

const session = (archived: boolean) => ({ session: { id: "s9", name: "cadrage", status: "done", archived }, runs: [], messages: [], steps: [] });

test("the message begins with the artifact once the panel opens, and nothing is told before the Director sends it", async () => {
  gateway.on("GET /api/sessions/s9", session(true));
  const open = ref(false);
  const { result, unmount } = await mountComposable(() => useCardArtifactTalk(() => "s9", () => open.value, () => "À propos de : "));
  await tick(0);
  assert.equal(result.message.value, "");
  open.value = true;
  await tick(0);
  assert.equal(result.message.value, "À propos de : ");
  assert.equal(result.session.value?.archived, true);
  assert.equal(gateway.to("POST /api/sessions/s9/messages").length, 0);
  await unmount();
});

test("a send tells the author's session by its id, empties the message and reads the conversation again", async () => {
  gateway.on("GET /api/sessions/s9", session(false));
  gateway.on("POST /api/sessions/s9/messages", { outcome: "delivered" });
  const { result, unmount } = await mountComposable(() => useCardArtifactTalk(() => "s9", () => true, () => "À propos : "));
  await tick(0);
  result.message.value = "À propos : pourquoi ce choix ?";
  assert.equal(await result.tell(), true);
  assert.deepEqual(gateway.to("POST /api/sessions/s9/messages")[0]!.body, { text: "À propos : pourquoi ce choix ?", files: [] });
  assert.equal(result.message.value, "");
  assert.equal(gateway.to("GET /api/sessions/s9").length, 2);
  await unmount();
});

test("a refused send keeps what the Director wrote and says why", async () => {
  gateway.on("GET /api/sessions/s9", session(false));
  gateway.on("POST /api/sessions/s9/messages", () => { throw gateway.failure(409, "en pause"); });
  const { result, unmount } = await mountComposable(() => useCardArtifactTalk(() => "s9", () => true, () => "x"));
  await tick(0);
  assert.equal(await result.tell(), false);
  assert.equal(result.message.value, "x");
  assert.ok(result.telling.failure.value.length > 0);
  await unmount();
});
