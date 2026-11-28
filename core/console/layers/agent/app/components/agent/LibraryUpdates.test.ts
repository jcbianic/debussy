import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { LibrarySkill } from "../../utils/agentSkills.ts";
import type { AvatarView } from "../../utils/library.ts";
import type { AgentListing, PersonaView } from "../../utils/assignments.ts";
import LibraryUpdates from "./LibraryUpdates.vue";

const skills = [
  { name: "tdd", description: "", source: "acme/s", path: "tdd", state: "pulled", version: "abc1234", update: "def5678", origin: "", agents: ["lead"], installed: false },
] as LibrarySkill[];
const agents = { agents: [{ id: "lead", name: "Ravel", department: "", face: "" }] } as unknown as AgentListing;
const avatars = [
  { name: "bach.png", source: "acme/s", state: "pulled", version: "aaaaaaa", update: "bbbbbbb" },
  { name: "liszt.jpg", source: "acme/s", state: "pulled", version: "aaaaaaa", update: "ccccccc" },
] as AvatarView[];

test("each skill update says from which to which version and its agents; one or all are applied", async () => {
  const { find, emitted } = await mount(LibraryUpdates, { skills, avatars: [], agents });
  assert.match(find("[data-test=skills-pending]")!.textContent!, /tdd[\s\S]*acme\/s · abc1234 → def5678 · sur Ravel/);
  (find("[data-test=skills-upgrade]") as HTMLButtonElement).click();
  (find("[data-test=skills-upgrade-all]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.upgrade, [[["tdd"]], [[]]]);
  assert.equal(find("[data-test=library-updates-avatars]"), null);
});

test("each avatar changed in its source shows its two images; replace and keep say which avatar", async () => {
  const { find, findAll, emitted } = await mount(LibraryUpdates, { skills: [], avatars });
  assert.equal(find("[data-test=library-updates-skills]"), null);
  const rows = findAll("[data-test=avatar-pending]");
  assert.equal(rows.length, 2);
  assert.match(rows[0]!.textContent!, /bach\.png/);
  assert.equal(rows[0]!.querySelectorAll("img").length, 2);
  (rows[0]!.querySelector("[data-test=avatar-replace]") as HTMLButtonElement).click();
  (rows[1]!.querySelector("[data-test=avatar-keep]") as HTMLButtonElement).click();
  assert.deepEqual([emitted.replace, emitted.keep], [[["bach.png"]], [["liszt.jpg"]]]);
});

test("nothing moved says that everything is up to date", async () => {
  const { find } = await mount(LibraryUpdates, { skills: [], avatars: [] });
  assert.match(find("[data-test=library-updates]")!.textContent!, /Tout est à jour/);
});

const characters = [{ word: "farrenc", name: "Farrenc", face: "", personality: "", agent: "", agent_name: "", state: "pulled", source: "acme/s", version: "aaaaaaa", update: "bbbbbbb" }] as PersonaView[];

test("a persona changed in its source says from which to which version; replace and keep say which persona", async () => {
  const { find, emitted } = await mount(LibraryUpdates, { skills: [], avatars: [], personas: characters });
  assert.match(find("[data-test=persona-pending]")!.textContent!, /Farrenc[\s\S]*acme\/s · aaaaaaa → bbbbbbb/);
  assert.equal(find("[data-test=library-updates]")!.textContent!.includes("Tout est à jour"), false);
  (find("[data-test=persona-replace]") as HTMLButtonElement).click();
  (find("[data-test=persona-keep]") as HTMLButtonElement).click();
  assert.deepEqual([emitted.replacePersona, emitted.keepPersona], [[["farrenc"]], [["farrenc"]]]);
});

test("filtered by a source, the button says « these n » and sends the names shown, never none, which the server takes for all", async () => {
  const two = [...skills, { ...skills[0]!, name: "review" }];
  const { find, emitted, set } = await mount(LibraryUpdates, { skills: two, avatars: [], agents, filtered: true });
  assert.match(find("[data-test=skills-upgrade-all]")!.textContent!, /Mettre à jour ces 2 skills/);
  (find("[data-test=skills-upgrade-all]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.upgrade, [[["tdd", "review"]]]);
  await set({ skills, filtered: true });
  assert.match(find("[data-test=skills-upgrade-all]")!.textContent!, /Mettre à jour ce skill/);
  await set({ skills: two, filtered: false });
  (find("[data-test=skills-upgrade-all]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.upgrade.at(-1), [[]], "unfiltered: all of them, as before");
});
