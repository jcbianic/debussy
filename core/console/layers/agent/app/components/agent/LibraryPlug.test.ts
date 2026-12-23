import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import type { LibrarySkill } from "../../utils/agentSkills.ts";
import type { PersonaView } from "../../utils/assignments.ts";
import type { AvatarView, TemplateView } from "../../utils/library.ts";
import LibraryPlug from "./LibraryPlug.vue";

const offered = [
  { name: "pdf", description: "Read PDFs", source: "acme/s", path: "pdf", state: "library", version: "", update: "", origin: "", agents: [], folder: "", installed: false, form: "skill", brings: {} },
  { name: "xlsx", description: "Sheets", source: "acme/s", path: "xlsx", state: "library", version: "", update: "", origin: "", agents: [], folder: "", installed: false, form: "skill", brings: {} },
] as LibrarySkill[];

test("first the source the Director wrote is plugged, trimmed; with nothing written there is nothing to send", async () => {
  const { find, emitted, set } = await mount(LibraryPlug, { open: true, plugged: "", offered: [], avatars: [], source: "  acme/s " });
  assert.match(document.body.textContent!, /Brancher une source[\s\S]*owner\/repo/);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.plug, [["acme/s"]]);
  await set({ source: "  " });
  assert.equal((find("button[type=submit]") as HTMLButtonElement).disabled, true);
});

test("once plugged, the skills it offers are picked and pulled; none picked closes it pulling nothing", async () => {
  const { find, findAll, emitted } = await mount(LibraryPlug, { open: true, plugged: "acme/s", offered, avatars: [], source: "acme/s", error: "" });
  assert.deepEqual(findAll("[data-test=skills-plug-offered]").map((o) => o.textContent), ["pdf Read PDFs", "xlsx Sheets"]);
  assert.match(find("button[type=submit]")!.textContent!, /Fermer sans rien tirer/);
  (findAll("[data-test=skills-plug-offered] input")[1] as HTMLInputElement).click();
  await nextTick();
  assert.match(find("button[type=submit]")!.textContent!, /Tirer 1 skill/);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.pull, [[["xlsx"], [], []]]);
});

test("a library that offers nothing new, and a refusal, are said", async () => {
  await mount(LibraryPlug, { open: true, plugged: "acme/s", offered: [], avatars: [], error: "acme/vide ne contient aucun skill" });
  assert.match(document.body.textContent!, /ne propose rien que l'instance n'ait déjà[\s\S]*aucun skill/);
});

const portraits = [
  { name: "bach.png", source: "acme/s", state: "offered", version: "", update: "" },
  { name: "liszt.jpg", source: "acme/s", state: "offered", version: "", update: "" },
] as AvatarView[];

test("a source that offers only avatars proposes their images, ticked beside the skills, and pulls both kinds in one submit", async () => {
  const { find, findAll, emitted } = await mount(LibraryPlug, { open: true, plugged: "acme/s", offered, avatars: portraits, source: "acme/s", error: "" });
  assert.deepEqual(findAll("[data-test=library-plug-avatar]").map((o) => o.textContent), ["bach.png", "liszt.jpg"]);
  assert.equal(findAll("[data-test=library-plug-avatar] img")[0]!.getAttribute("src"), "/api/avatars/bach.png/upstream");
  (findAll("[data-test=library-plug-avatar] input")[1] as HTMLInputElement).click();
  (findAll("[data-test=skills-plug-offered] input")[0] as HTMLInputElement).click();
  await nextTick();
  assert.match(find("button[type=submit]")!.textContent!, /Tirer 1 skill · 1 avatar/);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.pull, [[["pdf"], ["liszt.jpg"], []]]);
});

test("a source offering avatars alone is not said to offer nothing", async () => {
  const said = () => document.body.textContent!.split("ne propose rien").length;
  const before = said();
  await mount(LibraryPlug, { open: true, plugged: "acme/s", offered: [], avatars: portraits, error: "" });
  assert.equal(said(), before);
});

test("the agents a source offers are listed there, led to the catalogue, with no box to tick", async () => {
  const agents = [{ id: "ravel", state: "to_pull", agent: "", source: "acme/s", update: "" }] as TemplateView[];
  const { find, findAll } = await mount(LibraryPlug, { open: true, plugged: "acme/s", offered: [], avatars: [], agents, error: "" });
  assert.match(findAll("[data-test=library-plug-agent]")[0]!.textContent!, /ravel/);
  assert.equal(findAll("[data-test=library-plug-agent] input").length, 0);
  assert.match(find("[data-test=library-plug-agents]")!.textContent!, /catalogue/);
});

const characters = [
  { word: "farrenc", name: "Farrenc", face: "avatars/farrenc.png", avatar: "farrenc.png", personality: "", agent: "", agent_name: "", state: "offered", source: "acme/s", version: "", update: "" },
  { word: "clara", name: "Clara", face: "", avatar: "", personality: "", agent: "", agent_name: "", state: "offered", source: "acme/s", version: "", update: "" },
] as PersonaView[];

test("a source that offers personas proposes them ticked beside the rest, each with its avatar, and sends their words", async () => {
  const { find, findAll, emitted } = await mount(LibraryPlug, { open: true, plugged: "acme/s", offered: [], avatars: [], personas: characters, source: "acme/s", error: "" });
  assert.match(findAll("[data-test=library-plug-persona]")[0]!.textContent!, /Farrenc[\s\S]*avec son avatar/);
  assert.equal(findAll("[data-test=library-plug-persona] img")[0]!.getAttribute("src"), "/api/avatars/farrenc.png/upstream");
  (findAll("[data-test=library-plug-persona] input")[1] as HTMLInputElement).click();
  await nextTick();
  assert.match(find("button[type=submit]")!.textContent!, /Tirer 1 persona/);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.pull, [[[], [], ["clara"]]]);
});

test("a source offering personas alone is not said to offer nothing", async () => {
  const said = () => document.body.textContent!.split("ne propose rien").length;
  const before = said();
  await mount(LibraryPlug, { open: true, plugged: "acme/s", offered: [], avatars: [], personas: characters, error: "" });
  assert.equal(said(), before);
});
