import { test } from "node:test";
import assert from "node:assert/strict";
import { agentsOffered, avatarImage, avatarsOffered, avatarUpdates, libraryKind, libraryKindQuery, libraryKinds, libraryRedirect, libraryTab, libraryTabQuery, libraryTabs, screenBlocked, sourceLine, toSourceRequest, type AgentPreview, type AvatarView, type TemplateView } from "./library.ts";
import type { LibrarySkill, SkillSource } from "./agentSkills.ts";
import type { LibraryKindLink } from "../../../../app/utils/libraryKinds.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const source = (more: Partial<SkillSource>) => ({ source: "acme/skills", commit: "abc1234", offers: {}, problem: "", ...more }) as SkillSource;

test("a source is trimmed, and said in a line with what it offers by kind, none at zero, or its problem", () => {
  assert.equal(toSourceRequest("  acme/skills \n"), "acme/skills");
  assert.equal(sourceLine(source({ offers: { skill: 12, avatar: 2, agent: 1 } }), FR_TONGUE), "acme/skills · @abc1234 · 2 avatars · 1 agent");
  assert.equal(sourceLine(source({ offers: { avatar: 2 } }), FR_TONGUE), "acme/skills · @abc1234 · 2 avatars");
  assert.equal(sourceLine(source({}), FR_TONGUE), "acme/skills · @abc1234");
  assert.equal(sourceLine(source({ commit: "", problem: "un dossier" }), FR_TONGUE), "acme/skills · un dossier");
});

test("a source writes each kind beyond skills by the message its page declares, and none a page does not declare: no raw word", () => {
  const units = { ticket: (n: number) => `${n} ticket${n > 1 ? "s" : ""}`, palette: (n: number) => `${n} palette${n > 1 ? "s" : ""}` };
  const line = sourceLine(source({ offers: { skill: 4, ticket: 1, palette: 2, lot: 3 } }), FR_TONGUE, units);
  assert.equal(line, "acme/skills · @abc1234 · 1 ticket · 2 palettes");
  assert.doesNotMatch(line, /lot/);
  assert.equal(sourceLine(source({ offers: { ticket: 1, lot: 3 } }), FR_TONGUE), "acme/skills · @abc1234");   // no page declares them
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
  const tabs = libraryTabs([skill("pulled", "x"), skill("library")], [source({})], [portrait("a.png", "bbbbbbb"), portrait("b.png")], FR_TONGUE);
  assert.deepEqual(tabs.map((t) => [t.id, t.label]), [["catalogue", "Catalogue (2)"], ["sources", "Sources (1)"], ["updates", "Mises à jour (2)"]]);   // a skill and an avatar moved upstream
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
  assert.deepEqual(libraryKinds([skill("pulled"), skill("library")], [avatar({})], [template("a/b"), template("")], [], [], FR_TONGUE).map((k) => [k.id, k.label]), [["skills", "Skills (2)"], ["avatars", "Avatars (1)"], ["agents", "Agents (1)"]]);
});

test("each kind a page declares is an option of the selector, after the three, counted from what the sources offer, its id the page's address", () => {
  const links: LibraryKindLink[] = [
    { to: "/library/tickets", label: "Tickets", kinds: { ticket: (n: number) => `${n} ticket` } },
    { to: "/library/palettes", label: "Palettes", kinds: { palette: (n: number) => `${n} palette` } },
  ];
  const sources = [source({ offers: { ticket: 1 } }), source({ source: "acme/more", offers: { ticket: 2, palette: 1 } })];
  const options = libraryKinds([], [], [], links, sources, FR_TONGUE);
  assert.deepEqual(options, [
    { id: "skills", label: "Skills (0)" }, { id: "avatars", label: "Avatars (0)" }, { id: "agents", label: "Agents (0)" },
    { id: "/library/tickets", label: "Tickets (3)" }, { id: "/library/palettes", label: "Palettes (1)" },
  ]);
  assert.equal(libraryKinds([], [], [], [{ to: "/library/x", label: "X", kinds: {} }], sources, FR_TONGUE).at(-1)!.label, "X (0)");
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
