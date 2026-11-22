import { test } from "node:test";
import assert from "node:assert/strict";
import { libraryRedirect, libraryTab, libraryTabQuery, libraryTabs, sourceLine, toSourceRequest } from "./library.ts";
import type { LibrarySkill, SkillSource } from "./agentSkills.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const source = (more: Partial<SkillSource>) => ({ source: "acme/skills", commit: "abc1234", skills: 0, avatars: 0, agents: 0, problem: "", ...more }) as SkillSource;

test("a source is trimmed, and said in a line with what it offers by kind, none at zero, or its problem", () => {
  assert.equal(toSourceRequest("  acme/skills \n"), "acme/skills");
  assert.equal(sourceLine(source({ skills: 3, avatars: 2, agents: 1 }), FR_TONGUE), "acme/skills · @abc1234 · 3 skills · 2 avatars · 1 agent");
  assert.equal(sourceLine(source({ skills: 1 }), FR_TONGUE), "acme/skills · @abc1234 · 1 skill");
  assert.equal(sourceLine(source({ avatars: 2 }), FR_TONGUE), "acme/skills · @abc1234 · 2 avatars");
  assert.equal(sourceLine(source({}), FR_TONGUE), "acme/skills · @abc1234 · 0 skill");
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
  const tabs = libraryTabs([skill("pulled", "x"), skill("library")], [source({})], FR_TONGUE);
  assert.deepEqual(tabs.map((t) => [t.id, t.label]), [["catalogue", "Catalogue (2)"], ["sources", "Sources (1)"], ["updates", "Mises à jour (1)"]]);
});

test("the old addresses of the page Skills lead to the new ones, the tab « libraries » becoming « sources »", () => {
  assert.deepEqual(libraryRedirect({}, {}, ""), { path: "/library", query: {}, hash: "" });
  assert.deepEqual(libraryRedirect({}, { tab: "libraries" }, ""), { path: "/library", query: { tab: "sources" }, hash: "" });
  assert.deepEqual(libraryRedirect({}, { tab: "updates", x: "1" }, "#h"), { path: "/library", query: { tab: "updates", x: "1" }, hash: "#h" });
  assert.deepEqual(libraryRedirect({ name: "a b" }, {}, ""), { path: "/library/skills/a%20b", query: {}, hash: "" });
});
