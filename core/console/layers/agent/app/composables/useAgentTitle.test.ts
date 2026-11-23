import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, startEach } from "../../../../test/composable.ts";
import { useAgentTitle } from "./useAgentTitle.ts";

startEach(import.meta.url);

test("a role and a description are sent trimmed, and the agent is read again", async () => {
  gateway.on("PUT /api/agents/lead/title", () => ({ id: "lead" }));
  let read = 0;
  const { result, unmount } = await mountComposable(() => useAgentTitle(ref("lead"), async () => { read++; }));
  assert.equal(await result.save(" Product Owner ", " Tient le backlog. "), true);
  assert.deepEqual(gateway.to("PUT /api/agents/lead/title")[0]!.body, { title: "Product Owner", description: "Tient le backlog." });
  assert.equal(read, 1);
  await unmount();
});

test("a refusal of the brick says why, as it said it, and reads nothing again", async () => {
  gateway.on("PUT /api/agents/lead/title", () => { throw gateway.failure(422, "le titre dépasse 60 caractères"); });
  let read = 0;
  const { result, unmount } = await mountComposable(() => useAgentTitle(ref("lead"), async () => { read++; }));
  assert.equal(await result.save("x", ""), false);
  assert.match(result.failure.value, /le titre dépasse 60 caractères/);
  assert.equal(read, 0);
  await unmount();
});
