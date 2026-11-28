import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, nuxt, settle, shallowRef, startEach } from "../../../../test/composable.ts";
import type { LibrarySkill, SkillSource } from "../utils/agentSkills.ts";
import type { PersonaView } from "../utils/assignments.ts";
import { LIBRARY_KEYS, type AvatarView, type TemplateView } from "../utils/library.ts";
import { useLibrary } from "./useLibrary.ts";

startEach(import.meta.url);

const catalogue = [{ name: "tdd", description: "", source: "acme/s", path: "tdd", state: "library", version: "", update: "", origin: "", agents: [], folder: "", installed: false }] as LibrarySkill[];
const sources = [{ source: "acme/s", commit: "abc1234", available: 1, pulled: 0, adopted: 0, path: "/rt", problem: "" }] as SkillSource[];
const avatars = [{ name: "bach.png", source: "acme/s", state: "offered", version: "", update: "" }] as AvatarView[];
const personas = [{ word: "farrenc", name: "Farrenc", face: "avatars/farrenc.png", personality: "", agent: "", agent_name: "", state: "offered", source: "acme/s", version: "", update: "" }] as PersonaView[];
const templates = [{ id: "hr", state: "to_pull", agent: "", source: "", update: "" }, { id: "ravel", state: "to_pull", agent: "", source: "acme/s", update: "" }] as TemplateView[];

/** The page's composable, with a `changed` that counts, and the lists the layout would have read under their keys. */
async function page() {
  nuxt.data.set(LIBRARY_KEYS.catalogue, { data: shallowRef(catalogue), error: shallowRef(undefined) });
  nuxt.data.set(LIBRARY_KEYS.sources, { data: shallowRef(sources), error: shallowRef(undefined) });
  nuxt.data.set(LIBRARY_KEYS.avatars, { data: shallowRef(avatars), error: shallowRef(undefined) });
  nuxt.data.set(LIBRARY_KEYS.personas, { data: shallowRef(personas), error: shallowRef(undefined) });
  nuxt.data.set(LIBRARY_KEYS.templates, { data: shallowRef(templates), error: shallowRef(undefined) });
  const changes = { n: 0 };
  const mounted = await mountComposable(() => useLibrary(async () => { changes.n += 1; }));
  await settle();
  return { ...mounted, changes };
}

test("the page reads nothing: the lists are the layout's, taken by their keys", async () => {
  const { result, unmount } = await page();
  assert.equal(gateway.calls.length, 0);
  assert.equal(result.catalogue.value?.[0]?.name, "tdd");
  assert.equal(result.sources.value?.[0]?.commit, "abc1234");
  assert.equal(result.avatars.value?.[0]?.name, "bach.png");
  assert.equal(result.personas.value?.[0]?.word, "farrenc");
  assert.deepEqual(result.templates.value?.map((t) => t.id), ["hr", "ravel"]);
  await unmount();
});

test("plugging, checking, pulling, upgrading and unplugging go to their routes, and each tells the layout once that it changed", async () => {
  gateway.on("POST /api/skills/sources", () => sources[0]);
  gateway.on("POST /api/skills/sources/update", () => sources);
  gateway.on("POST /api/skills/pull", () => ["tdd"]);
  gateway.on("POST /api/skills/upgrade", () => []);
  gateway.on("POST /api/skills/sources/remove", () => undefined);
  const { result, changes, unmount } = await page();
  assert.equal(await result.plug("acme/s"), true);
  assert.equal(changes.n, 1);
  assert.equal(await result.check(), true);
  assert.equal(await result.pull(["tdd"]), true);
  assert.equal(await result.upgrade([]), true);
  assert.equal(await result.unplug("acme/s"), true);
  assert.equal(changes.n, 5);
  assert.deepEqual(gateway.to("POST /api/skills/sources")[0]?.body, { source: "acme/s" });
  assert.deepEqual(gateway.to("POST /api/skills/pull")[0]?.body, { skills: ["tdd"] });
  assert.deepEqual(gateway.to("POST /api/skills/upgrade")[0]?.body, { skills: [] });
  assert.deepEqual(gateway.to("POST /api/skills/sources/remove")[0]?.body, { source: "acme/s" });
  assert.equal(gateway.to("GET /api/skills").length, 0, "the page never reads a list itself");
  await unmount();
});

test("a skill written is returned; a refusal is kept with its why, nothing returned and nothing changed", async () => {
  let refuse = false;
  gateway.on("POST /api/skills/write", () => {
    if (refuse) throw gateway.failure(409, "review existe déjà");
    return { skill: { ...catalogue[0], name: "review", state: "own" }, text: "", files: [], diff: [] };
  });
  const { result, changes, unmount } = await page();
  assert.equal((await result.write("review", "Check"))?.skill.name, "review");
  assert.deepEqual(gateway.to("POST /api/skills/write")[0]?.body, { name: "review", description: "Check" });
  assert.equal(changes.n, 1);
  refuse = true;
  assert.equal(await result.write("review", ""), null);
  assert.match(result.failure.value, /existe déjà/);
  assert.equal(changes.n, 1);
  await unmount();
});

test("avatars are pulled by their route, then the layout is told; a refusal of the brick is kept with its why", async () => {
  let refuse = false;
  gateway.on("POST /api/avatars/pull", () => {
    if (refuse) throw gateway.failure(409, "avatars/bach.png existe déjà");
    return ["bach.png"];
  });
  const { result, changes, unmount } = await page();
  assert.equal(await result.pullAvatars(["bach.png"]), true);
  assert.deepEqual(gateway.to("POST /api/avatars/pull")[0]?.body, { avatars: ["bach.png"] });
  assert.equal(changes.n, 1);
  refuse = true;
  assert.equal(await result.pullAvatars(["bach.png"]), false);
  assert.match(result.failure.value, /existe déjà/);
  assert.equal(changes.n, 1);
  await unmount();
});

test("an avatar is replaced or kept by its route, then the layout is told; a refusal is kept with its why", async () => {
  let refuse = false;
  gateway.on("POST /api/avatars/bach.png/replace", () => undefined);
  gateway.on("POST /api/avatars/bach.png/keep", () => {
    if (refuse) throw gateway.failure(409, "rien n'a changé");
    return undefined;
  });
  const { result, changes, unmount } = await page();
  assert.equal(await result.replace("bach.png"), true);
  assert.equal(gateway.to("POST /api/avatars/bach.png/replace").length, 1);
  assert.equal(await result.keep("bach.png"), true);
  assert.equal(changes.n, 2);
  refuse = true;
  assert.equal(await result.keep("bach.png"), false);
  assert.match(result.failure.value, /rien n'a changé/);
  assert.equal(changes.n, 2);
  await unmount();
});

test("an agent is previewed by its route, which writes nothing and changes nothing; a refusal is kept with its why", async () => {
  let refuse = false;
  gateway.on("GET /api/templates/ravel/preview", () => {
    if (refuse) throw gateway.failure(404, "acme/s n'offre pas de template");
    return { word: "ravel", source: "acme/s", version: "abc1234", text: "x" };
  });
  const { result, changes, unmount } = await page();
  assert.equal((await result.preview("ravel", "acme/s"))?.version, "abc1234");
  assert.deepEqual(gateway.to("GET /api/templates/ravel/preview")[0]?.query, { source: "acme/s" });
  assert.equal(changes.n, 0);
  refuse = true;
  assert.equal(await result.preview("ravel", "acme/s"), null);
  assert.match(result.failure.value, /n'offre pas/);
  await unmount();
});

test("an agent is pulled at the version shown, then the layout is told; MOVED is kept with its why", async () => {
  let refuse = false;
  gateway.on("POST /api/templates/ravel/pull", () => {
    if (refuse) throw gateway.failure(409, "acme/s est passée de abc1234 à def5678 depuis l'écran");
    return { id: "ravel", state: "pulled", agent: "a1", source: "acme/s", update: "" };
  });
  const { result, changes, unmount } = await page();
  assert.equal(await result.pullAgent("ravel", "acme/s", "abc1234", { tdd: "abc1234" }), true);
  assert.deepEqual(gateway.to("POST /api/templates/ravel/pull")[0]?.body, { source: "acme/s", version: "abc1234", pins: { tdd: "abc1234" } });
  assert.equal(changes.n, 1);
  assert.equal(result.pulledAgent.value, "a1");   // the id the screen links to; no persona is cast
  refuse = true;
  assert.equal(await result.pullAgent("ravel", "acme/s", "abc1234"), false);
  assert.match(result.failure.value, /est passée/);
  assert.equal(changes.n, 1);
  await unmount();
});

test("the usage is read only on demand, then again after an act", async () => {
  gateway.on("GET /api/skills/sources/usage", () => [{ ...sources[0], used: 1 }]);
  gateway.on("POST /api/skills/pull", () => ["tdd"]);
  const { result, unmount } = await page();
  assert.equal(gateway.to("GET /api/skills/sources/usage").length, 0);
  await result.pull(["tdd"]); // an act before the usage was asked: it stays unasked
  assert.equal(gateway.to("GET /api/skills/sources/usage").length, 0);
  await result.readUsage();
  assert.equal(result.usage.value?.[0]?.used, 1);
  assert.equal(gateway.to("GET /api/skills/sources/usage").length, 1);
  await result.pull(["tdd"]);
  assert.equal(gateway.to("GET /api/skills/sources/usage").length, 2);
  await unmount();
});

test("installing a skill on an agent, or uninstalling it, goes to the agent's route, then the layout is told", async () => {
  gateway.on("POST /api/agents/lead/skills", () => ({ agent: "lead", skills: ["tdd"] }));
  gateway.on("POST /api/agents/lead/skills/remove", () => ({ agent: "lead", skills: [] }));
  const { result, changes, unmount } = await page();
  assert.equal(await result.install("lead", "tdd"), true);
  assert.deepEqual(gateway.to("POST /api/agents/lead/skills")[0]?.body, { skills: ["tdd"] });
  assert.equal(await result.uninstall("lead", "tdd"), true);
  assert.deepEqual(gateway.to("POST /api/agents/lead/skills/remove")[0]?.body, { skills: ["tdd"] });
  assert.equal(changes.n, 2);
  await unmount();
});

test("a persona is pulled, replaced and kept through their routes, and each tells the layout once", async () => {
  gateway.on("POST /api/personas/pull", () => ["farrenc"]);
  gateway.on("POST /api/personas/farrenc/replace", () => null);
  gateway.on("POST /api/personas/farrenc/keep", () => null);
  const { result, changes, unmount } = await page();
  assert.equal(await result.pullPersonas(["farrenc"]), true);
  assert.deepEqual(gateway.to("POST /api/personas/pull")[0]?.body, { words: ["farrenc"], version: "" });
  assert.equal(await result.replacePersona("farrenc"), true);
  assert.equal(await result.keepPersona("farrenc"), true);
  assert.equal(changes.n, 3);
  await unmount();
});

test("a collection is pulled by its name alone, the brick adding what the instance lacks", async () => {
  gateway.on("POST /api/avatars/pull", () => ["liszt.png"]);
  const { result, changes, unmount } = await page();
  assert.equal(await result.pullCollection("musiciens"), true);
  assert.deepEqual(gateway.to("POST /api/avatars/pull").at(-1)?.body, { avatars: [], collection: "musiciens" });
  assert.equal(changes.n, 1);
  await unmount();
});
