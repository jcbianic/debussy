import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import type { LibrarySkill, SkillSource, SkillUsage } from "../utils/agentSkills.ts";
import { useAgentSkills } from "./useAgentSkills.ts";

startEach(import.meta.url);

const usage = [{ name: "tdd", installed: true, in_catalogue: true, calls: 2, last_used: "2026-11-16T10:00:00Z", never_used: false }] as SkillUsage[];
const catalogue = [{ name: "tdd", description: "Test first", source: "acme/s", installed: true }, { name: "pr", description: "", source: "acme/s", installed: false }] as LibrarySkill[];
const sources = [{ source: "acme/s", kind: "remote", skills: 2, path: "/rt" }] as SkillSource[];

function plays() {
  gateway.on("GET /api/agents/lead/skills/usage", () => usage);
  gateway.on("GET /api/skills", () => catalogue);
  gateway.on("GET /api/skills/sources", () => sources);
}

test("nothing is read while the tab is hidden; shown, the use, the catalogue of the agent and the libraries are", async () => {
  plays();
  const shown = ref(false);
  const { result, unmount } = await mountComposable(() => useAgentSkills(ref("lead"), shown));
  assert.equal(gateway.to("GET /api/agents/lead/skills/usage").length, 0);
  shown.value = true;
  await settle();
  assert.equal(gateway.to("GET /api/agents/lead/skills/usage").length, 1);
  assert.deepEqual(gateway.to("GET /api/skills")[0]?.query, { agent: "lead" });
  assert.equal(result.sources.value?.[0]?.skills, 2);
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

test("a name no library holds, or a source with no skill, is refused with its why, and nothing is read again", async () => {
  plays();
  gateway.on("POST /api/agents/lead/skills", () => { throw gateway.failure(404, "ghost : aucun skill de ce nom"); });
  gateway.on("POST /api/skills/sources", () => { throw gateway.failure(422, "une source vide est refusée"); });
  const { result, unmount } = await mountComposable(() => useAgentSkills(ref("lead"), ref(true)));
  await settle();
  assert.equal(await result.install(["ghost"]), false);
  assert.match(result.failure.value, /aucun skill de ce nom/);
  assert.equal(await result.plug("acme/vide"), false);
  assert.match(result.failure.value, /source vide/);
  assert.equal(gateway.to("GET /api/agents/lead/skills/usage").length, 1);
  await unmount();
});

test("uninstalling, unplugging and updating go to their routes; a skill is explored and its reading closed", async () => {
  plays();
  gateway.on("POST /api/agents/lead/skills/remove", () => ({ agent: "lead", skills: [] }));
  gateway.on("POST /api/skills/sources/remove", () => undefined);
  gateway.on("POST /api/skills/sources/update", () => sources);
  gateway.on("GET /api/skills/tdd", () => ({ name: "tdd", description: "Test first", source: "acme/s", text: "# tdd", files: ["notes.md"] }));
  const { result, unmount } = await mountComposable(() => useAgentSkills(ref("lead"), ref(true)));
  await settle();
  assert.equal(await result.uninstall(["tdd"]), true);
  assert.equal(await result.unplug("acme/s"), true);
  assert.equal(await result.update(), true);
  assert.deepEqual(gateway.to("POST /api/skills/sources/remove")[0]?.body, { source: "acme/s" });
  assert.equal(await result.explore("tdd"), true);
  assert.equal(result.detail.value?.text, "# tdd");
  assert.equal(await result.explore(""), true);
  assert.equal(result.detail.value, null);
  await unmount();
});
