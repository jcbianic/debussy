import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { LibrarySkill } from "../../utils/agentSkills.ts";
import type { AvatarView } from "../../utils/library.ts";
import type { AgentListing, PersonaView } from "../../utils/assignments.ts";
import LibraryUpdates from "./LibraryUpdates.vue";

const skills = [
  { name: "tdd", description: "", source: "acme/s", path: "tdd", state: "pulled", version: "abc1234", update: "def5678", origin: "", agents: ["lead"], installed: false, form: "skill", brings: {} },
] as LibrarySkill[];
const agents = { agents: [{ id: "lead", name: "Ravel", department: "", face: "" }] } as unknown as AgentListing;
const avatars = [
  { name: "bach.png", source: "acme/s", state: "pulled", version: "aaaaaaa", update: "bbbbbbb" },
  { name: "liszt.jpg", source: "acme/s", state: "pulled", version: "aaaaaaa", update: "ccccccc" },
] as AvatarView[];

test("each skill update says from which to which version and its agents; each is applied alone", async () => {
  const { find, emitted } = await mount(LibraryUpdates, { skills, avatars: [], agents });
  assert.match(find("[data-test=skills-pending]")!.textContent!, /tdd[\s\S]*acme\/s · abc1234 → def5678 · sur Ravel/);
  (find("[data-test=skills-upgrade]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.upgrade, [[["tdd"]]]);
  assert.equal(find("[data-test=skills-upgrade-all]"), null, "« update all » is the page's, in its toolbar");
  assert.equal(find("[data-test=library-updates-avatars]"), null);
});

test("one group a kind, each titled and counted, and only those that moved", async () => {
  const { findAll } = await mount(LibraryUpdates, { skills, avatars, personas: characters, agents });
  const groups = findAll("[data-test=library-updates-skills], [data-test=library-updates-avatars], [data-test=library-updates-personas]");
  assert.deepEqual(groups.map((g) => g.querySelector(".fold__title")!.textContent), ["Skills", "Avatars", "Personas"]);
  assert.deepEqual(groups.map((g) => g.querySelector(".fold__head .num")!.textContent), ["1", "2", "1"]);
  assert.equal(groups.map((g) => g.querySelectorAll("li").length).join(), "1,2,1");
});

test("one size of button for every gesture, in every kind", async () => {
  const { findAll } = await mount(LibraryUpdates, { skills, avatars, personas: characters, agents });
  const gestures = findAll("li button, li a[size]");
  assert.ok(gestures.length >= 8, "every gesture of the three kinds is counted");
  assert.deepEqual([...new Set(gestures.map((b) => b.getAttribute("size")))], ["xs"]);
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

test("with everything up to date the page says so and offers to check, which reads the sources again", async () => {
  const { find, emitted } = await mount(LibraryUpdates, { skills: [], avatars: [], personas: [], agents });
  assert.match(find("[data-test=updates-none]")!.textContent!, /Tout est à jour\./);
  (find("[data-test=updates-check]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.check, [[]]);
});
