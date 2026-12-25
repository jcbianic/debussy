import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, nuxt, settle, startEach } from "../../../../test/composable.ts";
import type { SkillDetail } from "../utils/agentSkills.ts";
import { useAgentLibrary } from "./useAgentLibrary.ts";
import { useSkill } from "./useSkill.ts";

startEach(import.meta.url);

const detail = {
  skill: { name: "tdd", description: "", source: "acme/s", path: "tdd", state: "pulled", version: "abc1234", update: "", origin: "", agents: [], folder: "", installed: false, form: "skill", brings: {} },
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

test("it offers the agents of now, whenever the Library's lists were read, which the layout holds", async () => {
  plays();
  const layout = await mountComposable(() => useAgentLibrary(() => true));
  gateway.on("GET /api/agents", () => ({ agents: [{ id: "satie", name: "Satie", shown: "Satie", declared_by: ["instance"] }] }));   // recruited since
  const { result, unmount } = await mountComposable(() => useSkill(ref("tdd")));
  await settle();
  assert.deepEqual(result.agents.value, [{ id: "satie", name: "Satie" }]);
  await unmount();
  await layout.unmount();
});

test("its acts go to their routes and read it again; dropping it reads nothing again", async () => {
  plays();
  gateway.on("POST /api/skills/pull", () => ["tdd"]);
  gateway.on("POST /api/skills/upgrade", () => ["tdd"]);
  gateway.on("POST /api/skills/tdd/own", () => detail);
  gateway.on("PUT /api/skills/tdd", () => detail);
  gateway.on("PATCH /api/agents/lead", () => ({ agent: { id: "lead" }, skills: [] }));
  gateway.on("POST /api/skills/drop", () => ["tdd"]);
  const { result, unmount } = await mountComposable(() => useSkill(ref("tdd")));
  await settle();
  for (const act of [result.pull, result.upgrade, result.own, () => result.edit("# ours"), () => result.install("lead"), () => result.uninstall("lead")]) {
    assert.equal(await act(), true);
  }
  assert.deepEqual(gateway.to("PUT /api/skills/tdd")[0]?.body, { text: "# ours" });
  assert.deepEqual(gateway.to("PATCH /api/agents/lead").map((c) => c.body), [{ install: ["tdd"] }, { uninstall: ["tdd"] }]);
  assert.equal(gateway.to("GET /api/skills/tdd").length, 7);
  assert.equal(await result.drop(), true);
  assert.deepEqual(gateway.to("POST /api/skills/drop")[0]?.body, { skills: ["tdd"] });
  assert.equal(gateway.to("GET /api/skills/tdd").length, 7);
  await unmount();
});

test("an act is under way until the skill is read again: no drop takes away what is being read", async () => {
  plays();
  gateway.on("PATCH /api/agents/lead", () => ({ agent: { id: "lead" }, skills: [] }));
  const { result, unmount } = await mountComposable(() => useSkill(ref("tdd")));
  await settle();
  let answer = () => {};
  gateway.on("GET /api/skills/tdd", () => new Promise((ok) => { answer = () => ok(detail); }));
  const done = result.uninstall("lead");
  await settle();
  assert.equal(result.busy.value, true);
  answer();
  assert.deepEqual([await done, result.busy.value], [true, false]);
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

test("a box ticked says it is written, with the act that undoes it", async () => {
  plays();
  gateway.on("PATCH /api/agents/lead", () => ({ agent: { id: "lead" }, skills: [] }));
  const { result, unmount } = await mountComposable(() => useSkill(ref("tdd")));
  await settle();
  await result.install("lead");
  const toast = nuxt.toasts.at(-1) as { title: string; actions?: { label: string; onClick: () => void }[] };
  assert.equal(toast.title, "Écrit dans le brouillon");
  assert.equal(toast.actions![0]!.label, "Annuler");
  toast.actions![0]!.onClick();
  await settle();
  assert.deepEqual(gateway.to("PATCH /api/agents/lead").map((c) => c.body), [{ install: ["tdd"] }, { uninstall: ["tdd"] }]);
  await unmount();
});

test("a name the library does not hold is missing, once the answer came; another failure says why", async () => {
  plays();
  gateway.on("GET /api/skills/nope", () => { throw gateway.failure(404, "pas de skill 'nope'"); });
  const gone = await mountComposable(() => useSkill(ref("nope")));
  await settle();
  assert.deepEqual([gone.result.missing.value, gone.result.unread.value], [true, ""]);
  await gone.unmount();
  gateway.on("GET /api/skills/tdd", () => { throw gateway.failure(409, "la source est illisible"); });
  const bad = await mountComposable(() => useSkill(ref("tdd")));
  await settle();
  assert.equal(bad.result.missing.value, false);
  assert.match(bad.result.unread.value, /illisible/);
  await bad.unmount();
});

test("agents that do not read are not none: they stay unsaid, and the skill's page says why", async () => {
  plays();
  gateway.on("GET /api/agents", () => { throw gateway.failure(422, "mcp.toml ne se lit pas"); });
  const { result, unmount } = await mountComposable(() => useSkill(ref("tdd")));
  await settle();
  assert.deepEqual([result.agents.value, result.missing.value, result.unread.value], [undefined, false, ""]);
  assert.match(result.agentsUnread.value, /mcp\.toml ne se lit pas/);
  await unmount();
});
