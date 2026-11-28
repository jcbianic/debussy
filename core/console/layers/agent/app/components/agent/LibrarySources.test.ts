import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { SkillSource } from "../../utils/agentSkills.ts";
import LibrarySources from "./LibrarySources.vue";

const sources = [
  { source: "acme/skills", commit: "abc1234", available: 12, pulled: 3, adopted: 2, used: 1, offers: { skill: 12, avatar: 2, agent: 1 }, path: "/rt/acme", problem: "" },
  { source: "./mine", commit: "", available: null, pulled: 1, adopted: 0, used: null, offers: { skill: 0, avatar: 0, agent: 0 }, path: "./mine", problem: "un dossier n'est plus une bibliothèque" },
] as SkillSource[];

test("each source says its version, what it offers beyond skills and its funnel, or its problem, and is unplugged", async () => {
  const { findAll, emitted } = await mount(LibrarySources, { sources });
  const [acme, folder] = findAll("[data-test=library-source]");
  assert.match(acme!.textContent!, /acme\/skills · @abc1234 · 2 avatars · 1 agent/);
  const figures = (row: Element) => [...row.querySelectorAll("[data-test=skills-figure]")].map((f) => `${f.querySelector("dt")!.textContent} ${f.querySelector("dd")!.textContent}`);
  assert.deepEqual(figures(acme!), ["Disponibles 12", "Tirés 3", "Adoptés 2", "Utilisés 1"]);
  assert.deepEqual(figures(folder!), ["Disponibles —", "Tirés 1", "Adoptés 0", "Utilisés —"]);
  assert.match(folder!.textContent!, /un dossier n'est plus une bibliothèque/);
  assert.ok(folder!.querySelector(".agent-error"));
  (folder!.querySelector("[data-test=skills-unplug]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.unplug, [["./mine"]]);
});

test("no source says so", async () => {
  const { find } = await mount(LibrarySources, { sources: [] });
  assert.match(find("[data-test=library-sources]")!.textContent!, /Aucune source branchée/);
});

test("« Utilisés » says it is being read, without touching the other figures", async () => {
  const { findAll } = await mount(LibrarySources, { sources, reading: true });
  const [acme, folder] = findAll("[data-test=library-source]");
  const used = (row: Element) => row.querySelectorAll("[data-test=skills-figure]")[3]!.querySelector("dd")!.textContent;
  assert.equal(used(acme!), "1"); // a figure already read stays
  assert.equal(used(folder!), "…");
  assert.match(folder!.textContent!, /Adoptés0/);
});

test("a click on the name of a source asks to filter by it", async () => {
  const { findAll, emitted } = await mount(LibrarySources, { sources });
  const by = findAll("[data-test=library-by]");
  assert.ok(by.length, "the name of a source is a button");
  by[0]!.dispatchEvent(new Event("click", { bubbles: true }));
  assert.deepEqual(emitted.source, [["acme/skills"]]);
});
