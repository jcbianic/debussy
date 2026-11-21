import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import type { LibrarySkill } from "../../utils/agentSkills.ts";
import SkillPlug from "./SkillPlug.vue";

const offered = [
  { name: "pdf", description: "Read PDFs", source: "acme/s", path: "pdf", state: "library", version: "", update: "", origin: "", agents: [], installed: false },
  { name: "xlsx", description: "Sheets", source: "acme/s", path: "xlsx", state: "library", version: "", update: "", origin: "", agents: [], installed: false },
] as LibrarySkill[];

test("first the source the Director wrote is plugged, trimmed; with nothing written there is nothing to send", async () => {
  const { find, emitted, set } = await mount(SkillPlug, { open: true, plugged: "", offered: [], source: "  acme/s " });
  assert.match(document.body.textContent!, /Brancher une bibliothèque[\s\S]*owner\/repo/);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.plug, [["acme/s"]]);
  await set({ source: "  " });
  assert.equal((find("button[type=submit]") as HTMLButtonElement).disabled, true);
});

test("once plugged, the skills it offers are picked and pulled; none picked closes it pulling nothing", async () => {
  const { find, findAll, emitted } = await mount(SkillPlug, { open: true, plugged: "acme/s", offered, source: "acme/s", error: "" });
  assert.deepEqual(findAll("[data-test=skills-plug-offered]").map((o) => o.textContent), ["pdf Read PDFs", "xlsx Sheets"]);
  assert.match(find("button[type=submit]")!.textContent!, /Fermer sans rien tirer/);
  (findAll("[data-test=skills-plug-offered] input")[1] as HTMLInputElement).click();
  await nextTick();
  assert.match(find("button[type=submit]")!.textContent!, /Tirer 1 skill/);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.pull, [[["xlsx"]]]);
});

test("a library that offers nothing new, and a refusal, are said", async () => {
  await mount(SkillPlug, { open: true, plugged: "acme/s", offered: [], error: "acme/vide ne contient aucun skill" });
  assert.match(document.body.textContent!, /ne propose rien que l'instance n'ait déjà[\s\S]*aucun skill/);
});
