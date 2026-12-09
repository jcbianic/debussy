import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, nuxt, settle, shallowRef, startEach, tick } from "../../../../test/composable.ts";
import type { LibrarySkill, SkillSource } from "../utils/agentSkills.ts";
import type { PersonaView } from "../utils/assignments.ts";
import { LIBRARY_KEYS, type AvatarView, type TemplateView } from "../utils/library.ts";
import { useLibrary } from "./useLibrary.ts";

startEach(import.meta.url);

const catalogue = [{ name: "tdd", description: "", source: "acme/s", path: "tdd", state: "library", version: "", update: "", origin: "", agents: [], folder: "", installed: false, form: "skill", brings: {} }] as LibrarySkill[];
const sources = [{ source: "acme/s", commit: "abc1234", available: 1, pulled: 0, adopted: 0, path: "/rt", problem: "" }] as SkillSource[];
const avatars = [{ name: "bach.png", source: "acme/s", state: "offered", version: "", update: "" }] as AvatarView[];
const personas = [{ word: "farrenc", name: "Farrenc", face: "avatars/farrenc.png", personality: "", agent: "", agent_name: "", state: "offered", source: "acme/s", version: "", update: "" }] as PersonaView[];
const templates = [{ id: "hr", state: "to_pull", agent: "", source: "", update: "" }, { id: "ravel", state: "to_pull", agent: "", source: "acme/s", update: "" }] as TemplateView[];

/** The page's composable, with a `changed` that counts, and the lists the layout would have read under their keys. */
async function page(onChange: () => void = () => {}) {
  nuxt.data.set(LIBRARY_KEYS.catalogue, { data: shallowRef(catalogue), error: shallowRef(undefined) });
  nuxt.data.set(LIBRARY_KEYS.sources, { data: shallowRef(sources), error: shallowRef(undefined) });
  nuxt.data.set(LIBRARY_KEYS.avatars, { data: shallowRef(avatars), error: shallowRef(undefined) });
  nuxt.data.set(LIBRARY_KEYS.personas, { data: shallowRef(personas), error: shallowRef(undefined) });
  nuxt.data.set(LIBRARY_KEYS.templates, { data: shallowRef(templates), error: shallowRef(undefined) });
  const changes = { n: 0 };
  const mounted = await mountComposable(() => useLibrary(async () => { changes.n += 1; onChange(); }));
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

test("installing a skill on an agent, or uninstalling it, goes to the agent's edit, then the layout is told", async () => {
  gateway.on("PATCH /api/agents/lead", () => ({ agent: { id: "lead" }, skills: [] }));
  const { result, changes, unmount } = await page();
  assert.equal(await result.install("lead", "tdd"), true);
  assert.deepEqual(gateway.to("PATCH /api/agents/lead")[0]?.body, { install: ["tdd"] });
  assert.equal(await result.uninstall("lead", "tdd"), true);
  assert.deepEqual(gateway.to("PATCH /api/agents/lead")[1]?.body, { uninstall: ["tdd"] });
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

// Reading one source again (the row's ↻): the page's own state, kept off `busy` and `failure` which belong to the whole page.
const setSources = (list: SkillSource[]) => { (nuxt.data.get(LIBRARY_KEYS.sources) as { data: { value: SkillSource[] } }).data.value = list; };
const setSkills = (list: LibrarySkill[]) => { (nuxt.data.get(LIBRARY_KEYS.catalogue) as { data: { value: LibrarySkill[] } }).data.value = list; };
const two = [...sources, { ...sources[0]!, source: "acme/t", commit: "aaa0001" }] as SkillSource[];

test("reading one source again sends that source alone, and neither the page's busy nor its failure moves; the layout is told once", async () => {
  gateway.on("POST /api/skills/sources/update", () => sources);
  const { result, changes, unmount } = await page();
  const during: boolean[] = [];
  const p = result.refreshSources("acme/s");
  during.push(result.busy.value, result.rereads.value["acme/s"]?.phase === "reading");
  await p;
  assert.deepEqual(during, [false, true]);
  assert.deepEqual(gateway.to("POST /api/skills/sources/update").map((c) => c.body), [{ source: "acme/s" }]);
  assert.equal(result.busy.value, false);
  assert.equal(result.failure.value, "");
  assert.equal(changes.n, 1);
  await unmount();
});

test("a source read again and unchanged is current for three seconds, then no phase", async () => {
  gateway.on("POST /api/skills/sources/update", () => sources);
  const { result, unmount } = await page();
  await result.refreshSources("acme/s");
  assert.equal(result.rereads.value["acme/s"]?.phase, "current");
  assert.deepEqual(result.said.value, [{ source: "acme/s", outcome: "current" }]);
  await tick(3000);
  assert.equal(result.rereads.value["acme/s"]?.phase, undefined);
  await unmount();
});

test("a source that moved remembers the version it was first seen at, through a second move", async () => {
  gateway.on("POST /api/skills/sources/update", () => sources);
  let next = "def5678";
  const { result, unmount } = await page(() => setSources([{ ...sources[0]!, commit: next }]));
  await result.refreshSources("acme/s");
  assert.equal(result.rereads.value["acme/s"]?.from, "abc1234");
  assert.equal(result.rereads.value["acme/s"]?.phase, undefined);
  assert.equal(result.said.value[0]?.outcome, "moved");
  next = "0000fff";
  await result.refreshSources("acme/s");
  assert.equal(result.rereads.value["acme/s"]?.from, "abc1234");
  await unmount();
  setSources(sources);
});

test("a refusal of the brick is the row's, with its why; the page's failure stays empty and a new try clears it", async () => {
  let refuse = true;
  gateway.on("POST /api/skills/sources/update", () => { if (refuse) throw gateway.failure(404, "acme/s: git fetch a échoué"); return sources; });
  const { result, changes, unmount } = await page();
  await result.refreshSources("acme/s");
  assert.equal(result.rereads.value["acme/s"]?.phase, "failed");
  assert.match(result.rereads.value["acme/s"]?.why ?? "", /git fetch a échoué/);
  assert.equal(result.failure.value, "");
  assert.equal(result.said.value[0]?.outcome, "failed");
  assert.equal(changes.n, 0);
  refuse = false;
  const p = result.refreshSources("acme/s");
  assert.equal(result.rereads.value["acme/s"]?.why, undefined);
  await p;
  assert.equal(result.rereads.value["acme/s"]?.phase, "current");
  await unmount();
});

test("a source already being read, or a page that is busy, is not asked again", async () => {
  gateway.on("POST /api/skills/sources/update", () => sources);
  const { result, unmount } = await page();
  const a = result.refreshSources("acme/s");
  await result.refreshSources("acme/s");
  await a;
  assert.equal(gateway.to("POST /api/skills/sources/update").length, 1);
  await unmount();
});

test("the updates of each source count its skills, avatars and personas that moved", async () => {
  const { result, unmount } = await page();
  assert.deepEqual(result.updates.value, {});
  setSkills([{ ...catalogue[0]!, state: "pulled", update: "v2" }, { ...catalogue[0]!, name: "b", state: "pulled", update: "v2" }] as LibrarySkill[]);
  assert.deepEqual({ ...result.updates.value }, { "acme/s": 2 });
  await unmount();
  setSkills(catalogue);
});

test("« Vérifier » is one request for all, and each versioned source tells its outcome; a failure goes to the banner and no row changes", async () => {
  gateway.on("POST /api/skills/sources/update", () => sources);
  const { result, unmount } = await page(() => setSources([{ ...two[0]!, commit: "def5678" }, two[1]!]));
  setSources(two);
  assert.equal(await result.check(), true);
  assert.deepEqual(gateway.to("POST /api/skills/sources/update").map((c) => c.body), [{ source: "" }]);
  assert.equal(result.rereads.value["acme/s"]?.from, "abc1234");
  assert.equal(result.rereads.value["acme/t"]?.phase, "current");
  assert.deepEqual(result.said.value.map((s) => [s.source, s.outcome]), [["acme/s", "moved"], ["acme/t", "current"]]);
  await unmount();
});

test("« Vérifier » that fails leaves its why in the page's failure and no row changes", async () => {
  gateway.on("POST /api/skills/sources/update", () => { throw gateway.failure(404, "acme/s: git fetch a échoué"); });
  const { result, unmount } = await page();
  assert.equal(await result.check(), false);
  assert.match(result.failure.value, /git fetch/);
  assert.deepEqual(result.rereads.value, {});
  assert.deepEqual(result.said.value, []);
  await unmount();
});
