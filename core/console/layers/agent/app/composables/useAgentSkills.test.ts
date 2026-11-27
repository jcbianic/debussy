import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import type { LibrarySkill, SkillUsage } from "../utils/agentSkills.ts";
import { useAgentSkills } from "./useAgentSkills.ts";

startEach(import.meta.url);

const usage = [{ name: "tdd", installed: true, in_catalogue: true, calls: 2, last_used: "2026-11-16T10:00:00Z", never_used: false }] as SkillUsage[];
const catalogue = [{ name: "tdd", description: "Test first", source: "acme/s", installed: true }, { name: "pr", description: "", source: "acme/s", installed: false }] as LibrarySkill[];

function plays() {
  gateway.on("GET /api/agents/lead/skills/usage", () => usage);
  gateway.on("GET /api/skills", () => catalogue);
}

test("nothing is read while the tab is hidden; shown, the use and the catalogue of the agent are", async () => {
  plays();
  const shown = ref(false);
  const { result, unmount } = await mountComposable(() => useAgentSkills(ref("lead"), shown));
  assert.equal(gateway.to("GET /api/agents/lead/skills/usage").length, 0);
  shown.value = true;
  await settle();
  assert.equal(gateway.to("GET /api/agents/lead/skills/usage").length, 1);
  assert.deepEqual(gateway.to("GET /api/skills")[0]?.query, { agent: "lead" });
  assert.equal(result.catalogue.value?.length, 2);
  assert.equal(result.usage.value?.[0]?.calls, 2);
  await unmount();
});

test("installing a skill sends its name, then reads everything again and the page's agent", async () => {
  plays();
  gateway.on("POST /api/agents/lead/skills", () => ({ agent: "lead", skills: ["tdd", "pr"] }));
  let agent = 0;
  const { result, unmount } = await mountComposable(() => useAgentSkills(ref("lead"), ref(true), async () => { agent++; }));
  await settle();
  assert.equal(await result.install(["pr"]), true);
  assert.deepEqual(gateway.to("POST /api/agents/lead/skills")[0]?.body, { skills: ["pr"] });
  assert.equal(gateway.to("GET /api/agents/lead/skills/usage").length, 2);
  assert.equal(agent, 1);
  await unmount();
});

test("a name no library holds is refused with its why, and nothing is read again", async () => {
  plays();
  gateway.on("POST /api/agents/lead/skills", () => { throw gateway.failure(404, "ghost : aucun skill de ce nom"); });
  const { result, unmount } = await mountComposable(() => useAgentSkills(ref("lead"), ref(true)));
  await settle();
  assert.equal(await result.install(["ghost"]), false);
  assert.match(result.failure.value, /aucun skill de ce nom/);
  assert.equal(gateway.to("GET /api/agents/lead/skills/usage").length, 1);
  await unmount();
});

test("making a skill callable goes to its route and reads the usage again", async () => {
  plays();
  gateway.on("POST /api/skills/tdd/unlock", () => ({ skill: catalogue[0], text: "# tdd", files: [], diff: [] }));
  const { result, unmount } = await mountComposable(() => useAgentSkills(ref("lead"), ref(true)));
  await settle();
  assert.equal(await result.unlock("tdd"), true);
  assert.equal(gateway.to("POST /api/skills/tdd/unlock").length, 1);
  assert.equal(gateway.to("GET /api/agents/lead/skills/usage").length, 2);
  await unmount();
});

test("uninstalling goes to its route; a skill is explored and its reading closed", async () => {
  plays();
  gateway.on("POST /api/agents/lead/skills/remove", () => ({ agent: "lead", skills: [] }));
  gateway.on("GET /api/skills/tdd", () => ({ skill: catalogue[0], text: "# tdd", files: ["notes.md"], diff: [] }));
  const { result, unmount } = await mountComposable(() => useAgentSkills(ref("lead"), ref(true)));
  await settle();
  assert.equal(await result.uninstall(["tdd"]), true);
  assert.deepEqual(gateway.to("POST /api/agents/lead/skills/remove")[0]?.body, { skills: ["tdd"] });
  assert.equal(await result.explore("tdd"), true);
  assert.equal(result.detail.value?.text, "# tdd");
  assert.equal(await result.explore(""), true);
  assert.equal(result.detail.value, null);
  await unmount();
});

test("a refused reading goes to readFailure: failure stays empty and the acts are not busy", async () => {
  plays();
  gateway.on("GET /api/skills/ghost", () => { throw gateway.failure(404, "ghost : aucun skill de ce nom"); });
  const { result, unmount } = await mountComposable(() => useAgentSkills(ref("lead"), ref(true)));
  await settle();
  assert.equal(await result.explore("ghost"), false);
  assert.match(result.readFailure.value, /aucun skill de ce nom/);
  assert.equal(result.failure.value, "");
  assert.equal(result.busy.value, false);
  assert.equal(result.open.value, "ghost");
  await unmount();
});

test("a late answer for a does not overwrite the reading of b", async () => {
  plays();
  let release = () => {};
  const held = new Promise<void>((r) => { release = r; });
  gateway.on("GET /api/skills/a", async () => { await held; return { skill: catalogue[0], text: "# a", files: [], diff: [] }; });
  gateway.on("GET /api/skills/b", () => ({ skill: catalogue[1], text: "# b", files: [], diff: [] }));
  const { result, unmount } = await mountComposable(() => useAgentSkills(ref("lead"), ref(true)));
  await settle();
  const first = result.explore("a");
  await settle();
  await result.explore("b");
  release();
  await first;
  await settle();
  assert.equal(result.open.value, "b");
  assert.equal(result.detail.value?.text, "# b");
  await unmount();
});

test("retrying is exploring the open skill again; a new reading clears the old errors; an empty name clears everything", async () => {
  plays();
  let calls = 0;
  gateway.on("GET /api/skills/tdd", () => { if (++calls === 1) throw gateway.failure(500, "panne"); return { skill: catalogue[0], text: "# tdd", files: [], diff: [] }; });
  const { result, unmount } = await mountComposable(() => useAgentSkills(ref("lead"), ref(true)));
  await settle();
  await result.explore("tdd");
  assert.match(result.readFailure.value, /panne/);
  assert.equal(await result.explore(result.open.value), true);
  assert.equal(result.readFailure.value, "");
  assert.equal(result.detail.value?.text, "# tdd");
  await result.explore("");
  assert.equal(result.open.value, "");
  assert.equal(result.detail.value, null);
  assert.equal(result.readFailure.value, "");
  await unmount();
});
