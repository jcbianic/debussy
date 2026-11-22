import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import type { LibrarySkill, SkillSource } from "../utils/agentSkills.ts";
import { useSkills } from "./useSkills.ts";

startEach(import.meta.url);

const catalogue = [{ name: "tdd", description: "", source: "acme/s", path: "tdd", state: "library", version: "", update: "", origin: "", agents: [], installed: false }] as LibrarySkill[];
const sources = [{ source: "acme/s", commit: "abc1234", available: 1, pulled: 0, adopted: 0, path: "/rt", problem: "" }] as SkillSource[];

function plays() {
  gateway.on("GET /api/skills", () => catalogue);
  gateway.on("GET /api/skills/sources", () => sources);
}

test("the page reads the whole catalogue and the libraries once", async () => {
  plays();
  const { result, unmount } = await mountComposable(() => useSkills());
  await settle();
  assert.deepEqual(gateway.to("GET /api/skills")[0]?.query, { agent: "" });
  assert.equal(result.catalogue.value?.[0]?.name, "tdd");
  assert.equal(result.sources.value?.[0]?.commit, "abc1234");
  await unmount();
});

test("plugging, checking, pulling, upgrading and unplugging go to their routes, then everything is read again", async () => {
  plays();
  gateway.on("POST /api/skills/sources", () => sources[0]);
  gateway.on("POST /api/skills/sources/update", () => sources);
  gateway.on("POST /api/skills/pull", () => ["tdd"]);
  gateway.on("POST /api/skills/upgrade", () => []);
  gateway.on("POST /api/skills/sources/remove", () => undefined);
  const { result, unmount } = await mountComposable(() => useSkills());
  await settle();
  assert.equal(await result.plug("acme/s"), true);
  assert.equal(await result.check(), true);
  assert.equal(await result.pull(["tdd"]), true);
  assert.equal(await result.upgrade([]), true);
  assert.equal(await result.unplug("acme/s"), true);
  assert.deepEqual(gateway.to("POST /api/skills/sources")[0]?.body, { source: "acme/s" });
  assert.deepEqual(gateway.to("POST /api/skills/pull")[0]?.body, { skills: ["tdd"] });
  assert.deepEqual(gateway.to("POST /api/skills/upgrade")[0]?.body, { skills: [] });
  assert.deepEqual(gateway.to("POST /api/skills/sources/remove")[0]?.body, { source: "acme/s" });
  assert.equal(gateway.to("GET /api/skills").length, 6);
  await unmount();
});

test("a skill written is returned; a refusal is kept with its why, nothing returned and nothing read again", async () => {
  plays();
  let refuse = false;
  gateway.on("POST /api/skills/write", () => {
    if (refuse) throw gateway.failure(409, "review existe déjà");
    return { skill: { ...catalogue[0], name: "review", state: "own" }, text: "", files: [], diff: [] };
  });
  const { result, unmount } = await mountComposable(() => useSkills());
  await settle();
  assert.equal((await result.write("review", "Check"))?.skill.name, "review");
  assert.deepEqual(gateway.to("POST /api/skills/write")[0]?.body, { name: "review", description: "Check" });
  refuse = true;
  assert.equal(await result.write("review", ""), null);
  assert.match(result.failure.value, /existe déjà/);
  assert.equal(gateway.to("GET /api/skills").length, 2);
  await unmount();
});

test("the usage is read only on demand, then again after an act", async () => {
  plays();
  gateway.on("GET /api/skills/sources/usage", () => [{ ...sources[0], used: 1 }]);
  gateway.on("POST /api/skills/pull", () => ["tdd"]);
  const { result, unmount } = await mountComposable(() => useSkills());
  await settle();
  assert.equal(gateway.to("GET /api/skills/sources/usage").length, 0);
  assert.equal(result.usage.value?.length, undefined);
  await result.pull(["tdd"]); // an act before the usage was asked: it stays unasked
  assert.equal(gateway.to("GET /api/skills/sources/usage").length, 0);
  await result.readUsage();
  assert.equal(result.usage.value?.[0]?.used, 1);
  assert.equal(gateway.to("GET /api/skills/sources/usage").length, 1);
  await result.pull(["tdd"]);
  assert.equal(gateway.to("GET /api/skills/sources/usage").length, 2);
  await unmount();
});
