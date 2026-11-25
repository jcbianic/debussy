import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { useBoardAgentWork } from "./useBoardAgentWork.ts";

startEach(import.meta.url);

const work = { board: "flux", agent: "ravel", cards: [{ id: 1, title: "Un", state: "todo", state_label: "À faire", working: true }], sessions: [], elsewhere: 0 };
const ROUTE = "GET /api/boards/flux/recruits/ravel/work";

test("nothing is read while no agent is peeked at, one read when it opens, a read again on refresh, none after it closes", async () => {
  gateway.on(ROUTE, work);
  const agent = ref("");
  const { result, unmount } = await mountComposable(() => useBoardAgentWork("flux", () => agent.value));
  await tick(0);
  assert.equal(gateway.to(ROUTE).length, 0);
  const read = () => result.work.value;   // read again: the assertion would narrow it
  assert.equal(read(), null);
  agent.value = "ravel";
  await tick(0);
  assert.equal(gateway.to(ROUTE).length, 1);
  assert.deepEqual(read()?.cards.map((c) => c.id), [1]);
  await result.refresh();
  assert.equal(gateway.to(ROUTE).length, 2);
  agent.value = "";
  await tick(0);
  assert.equal(read(), null);
  await tick(40000);
  assert.equal(gateway.to(ROUTE).length, 2);
  await unmount();
});
