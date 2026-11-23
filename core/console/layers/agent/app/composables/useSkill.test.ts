import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import type { SkillDetail } from "../utils/agentSkills.ts";
import { useSkill } from "./useSkill.ts";

startEach(import.meta.url);

const detail = {
  skill: { name: "tdd", description: "", source: "acme/s", path: "tdd", state: "pulled", version: "abc1234", update: "", origin: "", agents: [], folder: "", installed: false },
  text: "# tdd", files: [], diff: [],
} as SkillDetail;

function plays() {
  gateway.on("GET /api/skills/tdd", () => detail);
  gateway.on("GET /api/agents", () => ({ agents: [{ id: "lead", name: "Ravel", shown: "Ravel", declared_by: ["instance"] }, { id: "played", name: "", shown: "played", declared_by: [] }] }));
}

test("a skill's page reads the skill and the agents it may be installed on", async () => {
  plays();
  const { result, unmount } = await mountComposable(() => useSkill(ref("tdd")));
  await settle();
  assert.equal(result.detail.value?.skill.version, "abc1234");
  assert.deepEqual(result.agents.value, [{ id: "lead", name: "Ravel" }]);
  await unmount();
});

test("its acts go to their routes and read it again; dropping it reads nothing again", async () => {
  plays();
  gateway.on("POST /api/skills/pull", () => ["tdd"]);
  gateway.on("POST /api/skills/upgrade", () => ["tdd"]);
  gateway.on("POST /api/skills/tdd/own", () => detail);
  gateway.on("PUT /api/skills/tdd", () => detail);
  gateway.on("POST /api/agents/lead/skills", () => ({ agent: "lead", skills: ["tdd"] }));
  gateway.on("POST /api/agents/lead/skills/remove", () => ({ agent: "lead", skills: [] }));
  gateway.on("POST /api/skills/drop", () => ["tdd"]);
  const { result, unmount } = await mountComposable(() => useSkill(ref("tdd")));
  await settle();
  for (const act of [result.pull, result.upgrade, result.own, () => result.edit("# ours"), () => result.install("lead"), () => result.uninstall("lead")]) {
    assert.equal(await act(), true);
  }
  assert.deepEqual(gateway.to("PUT /api/skills/tdd")[0]?.body, { text: "# ours" });
  assert.deepEqual(gateway.to("POST /api/agents/lead/skills")[0]?.body, { skills: ["tdd"] });
  assert.equal(gateway.to("GET /api/skills/tdd").length, 7);
  assert.equal(await result.drop(), true);
  assert.deepEqual(gateway.to("POST /api/skills/drop")[0]?.body, { skills: ["tdd"] });
  assert.equal(gateway.to("GET /api/skills/tdd").length, 7);
  await unmount();
});

test("a refusal is kept with its why", async () => {
  plays();
  gateway.on("POST /api/skills/drop", () => { throw gateway.failure(409, "tdd est installé sur lead"); });
  const { result, unmount } = await mountComposable(() => useSkill(ref("tdd")));
  await settle();
  assert.equal(await result.drop(), false);
  assert.match(result.failure.value, /installé sur lead/);
  await unmount();
});
