import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { usePlanTeam } from "./usePlanTeam.ts";

startEach(import.meta.url);

const recruit = (agent: string) => ({ agent, agent_name: agent, has_face: false, title: "", description: "", working: false, awaits: false });

test("346:C1 the section of the plan's team says how many they are and is open when it has someone, closed with nobody until it is asked for, and stays as the Director left it", async () => {
  for (const team of [[], [recruit("satie")]]) {
    gateway.on("GET /api/plan/recruits", team);
    const { result, unmount } = await mountComposable(usePlanTeam);
    await settle();
    assert.deepEqual([result.count.value, result.open.value], [team.length, team.length > 0]);
    result.open.value = !result.open.value;
    assert.equal(result.open.value, team.length === 0);
    gateway.on("GET /api/plan/recruits", team.length ? [] : [recruit("satie")]);
    await result.refresh();
    assert.equal(result.open.value, team.length === 0, "whoever comes or goes since");
    await unmount();
  }
});

test("a team the gateway refuses to say is not nobody: it is not counted, and its section opens on why", async () => {
  gateway.on("GET /api/plan/recruits", () => { throw gateway.failure(422, "plans/plan.toml ne se lit pas"); });
  const { result, unmount } = await mountComposable(usePlanTeam);
  await settle();
  assert.deepEqual([result.count.value, result.open.value, result.recruits.value], [undefined, true, []]);
  assert.match(result.failure.value, /plan\.toml ne se lit pas/);
  await unmount();
});
