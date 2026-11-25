import { test } from "node:test";
import assert from "node:assert/strict";
import { agentsOffered, avatarImage, avatarsOffered, avatarUpdates, libraryKind, libraryKindQuery, libraryKinds, libraryRedirect, libraryTab, libraryTabQuery, libraryTabs, personaFace, personaUpdates, personasOffered, screenBlocked, screenPins, sourceLine, toSourceRequest, type AgentPreview, type AvatarView, type TemplateView } from "./library.ts";
import type { LibrarySkill, SkillSource } from "./agentSkills.ts";
import type { PersonaView } from "./assignments.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const persona = (more: Partial<PersonaView>) => ({ word: "farrenc", name: "Farrenc", face: "avatars/farrenc.png", personality: "", agent: "", agent_name: "", state: "pulled", source: "acme/s", version: "aaaaaaa", update: "", ...more }) as PersonaView;
const source = (more: Partial<SkillSource>) => ({ source: "acme/skills", commit: "abc1234", offers: {}, problem: "", ...more }) as SkillSource;

test("a source is trimmed, and said in a line with what it offers by kind, none at zero, or its problem", () => {
  assert.equal(toSourceRequest("  acme/skills \n"), "acme/skills");
  assert.equal(sourceLine(source({ offers: { skill: 12, avatar: 2, agent: 1, persona: 3 } }), FR_TONGUE), "acme/skills · @abc1234 · 2 avatars · 1 agent · 3 personas");
  assert.equal(sourceLine(source({ offers: { avatar: 2 } }), FR_TONGUE), "acme/skills · @abc1234 · 2 avatars");
  assert.equal(sourceLine(source({}), FR_TONGUE), "acme/skills · @abc1234");
  assert.equal(sourceLine(source({ commit: "", problem: "un dossier" }), FR_TONGUE), "acme/skills · un dossier");
});

test("the page's tabs are read from the URL, written into it, and counted", () => {
  assert.equal(libraryTab({}), "catalogue");
  assert.equal(libraryTab({ tab: "updates" }), "updates");
  assert.equal(libraryTab({ tab: "sources" }), "sources");
  assert.equal(libraryTab({ tab: "libraries" }), "catalogue");   // the old word is the redirect's, not the page's
  assert.equal(libraryTab({ tab: "odd" }), "catalogue");
  assert.deepEqual(libraryTabQuery("catalogue"), {});
  assert.deepEqual(libraryTabQuery("sources"), { tab: "sources" });
  const skill = (state: LibrarySkill["state"], update = "") => ({ state, update }) as LibrarySkill;
  const portrait = (name: string, update = "") => ({ name, source: "acme/s", state: "pulled", version: "aaaaaaa", update }) as AvatarView;
  const tabs = libraryTabs([skill("pulled", "x"), skill("library")], [source({})], [portrait("a.png", "bbbbbbb"), portrait("b.png")], [persona({ update: "ccccccc" })], FR_TONGUE);
  assert.deepEqual(tabs.map((t) => [t.id, t.label]), [["catalogue", "Catalogue (2)"], ["sources", "Sources (1)"], ["updates", "Mises à jour (3)"]]);   // a skill, an avatar and a persona moved upstream
  assert.deepEqual(avatarUpdates([portrait("a.png", "bbbbbbb"), portrait("b.png")]).map((a) => a.name), ["a.png"]);
});

test("the old addresses of the page Skills lead to the new ones, the tab « libraries » becoming « sources »", () => {
  assert.deepEqual(libraryRedirect({}, {}, ""), { path: "/library", query: {}, hash: "" });
  assert.deepEqual(libraryRedirect({}, { tab: "libraries" }, ""), { path: "/library", query: { tab: "sources" }, hash: "" });
  assert.deepEqual(libraryRedirect({}, { tab: "updates", x: "1" }, "#h"), { path: "/library", query: { tab: "updates", x: "1" }, hash: "#h" });
  assert.deepEqual(libraryRedirect({ name: "a b" }, {}, ""), { path: "/library/skills/a%20b", query: {}, hash: "" });
});

const avatar = (more: Partial<AvatarView>) => ({ name: "bach.png", source: "acme/s", state: "offered", version: "", update: "", ...more }) as AvatarView;

test("the kind of the catalogue is read from the URL, skills by default, and written into it", () => {
  assert.equal(libraryKind({}), "skills");
  assert.equal(libraryKind({ kind: "avatars" }), "avatars");
  assert.equal(libraryKind({ kind: "odd" }), "skills");
  assert.deepEqual(libraryKindQuery("skills"), {});
  assert.deepEqual(libraryKindQuery("avatars"), { kind: "avatars" });
  const skill = (state: LibrarySkill["state"]) => ({ state }) as LibrarySkill;
  assert.equal(libraryKind({ kind: "agents" }), "agents");
  assert.deepEqual(libraryKindQuery("agents"), { kind: "agents" });
  const template = (source: string) => ({ source }) as TemplateView;
  assert.deepEqual(libraryKinds([skill("pulled"), skill("library")], [avatar({})], [template("a/b"), template("")], [persona({}), persona({ word: "clara" })], FR_TONGUE).map((k) => [k.id, k.label]), [["skills", "Skills (2)"], ["avatars", "Avatars (1)"], ["agents", "Agents (1)"], ["personas", "Personas (2)"]]);
  assert.equal(libraryKind({ kind: "personas" }), "personas");
  assert.deepEqual(libraryKindQuery("personas"), { kind: "personas" });
});

test("an avatar's image is the instance's once pulled, the source's while offered; the box lists what the plugged source offers", () => {
  assert.equal(avatarImage(avatar({ state: "pulled" })), "/api/avatars/bach.png");
  assert.equal(avatarImage(avatar({ name: "a b.png" })), "/api/avatars/a%20b.png/upstream");
  const all = [avatar({ name: "a.png" }), avatar({ name: "b.png", source: "other/s" }), avatar({ name: "c.png", state: "pulled" })];
  assert.deepEqual(avatarsOffered(all, "acme/s").map((a) => a.name), ["a.png"]);
});

const template = (more: Partial<TemplateView>) => ({ id: "ravel", state: "to_pull", agent: "", source: "acme/s", update: "", ...more }) as TemplateView;

test("the catalogue of agents holds the templates of the sources, not the package's; the box lists what the plugged source offers", () => {
  const all = [template({}), template({ id: "hr", source: "" }), template({ id: "liszt", source: "other/s" })];
  assert.deepEqual(agentsOffered(all).map((t) => t.id), ["ravel", "liszt"]);
  assert.deepEqual(agentsOffered(all, "acme/s").map((t) => t.id), ["ravel"]);
});

test("a screen with a command the CLI lacks blocks the pull; one whose commands all exist does not", () => {
  const screen = (...wrong: string[]) => ({ commands: wrong.map((w) => ({ wrong: w })) }) as AgentPreview;
  assert.equal(screenBlocked(screen("", "")), false);
  assert.equal(screenBlocked(screen("", "no command `debussy x`")), true);
  assert.equal(screenBlocked(screen()), false);
});

test("the screen's pins are the skills shown to pin, at the version shown, and no other", () => {
  const needed = [
    { name: "tdd", state: "to_pin", source: "acme/s", version: "abc1234" },
    { name: "pr", state: "here", source: "", version: "" },
    { name: "ci", state: "unknown", source: "", version: "" },
  ];
  assert.deepEqual(screenPins({ skills_needed: needed }), { tdd: "abc1234" });
  assert.deepEqual(screenPins({ skills_needed: [] }), {});
});

test("a persona's face is its avatar, the instance's once it has it, the source's while offered; none without a face; the box lists what the source offers", () => {
  assert.equal(personaFace(persona({})), "/api/avatars/farrenc.png");
  assert.equal(personaFace(persona({ state: "offered" })), "/api/avatars/farrenc.png/upstream");
  assert.equal(personaFace(persona({ face: "" })), "");
  assert.equal(personaFace(persona({ face: "elsewhere/x.png" })), "", "only an avatar of avatars/ is served");
  const all = [persona({ word: "a", state: "offered" }), persona({ word: "b", state: "offered", source: "other/s" }), persona({ word: "c" })];
  assert.deepEqual(personasOffered(all, "acme/s").map((p) => p.word), ["a"]);
  assert.deepEqual(personaUpdates([persona({ update: "x" }), persona({}), persona({ state: "offered", update: "y" })]).length, 1);
});
