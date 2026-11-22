import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { SkillSource } from "../../utils/agentSkills.ts";
import SkillsLibraries from "./SkillsLibraries.vue";

const sources = [
  { source: "acme/skills", commit: "abc1234", available: 12, pulled: 3, adopted: 2, path: "/rt/acme", problem: "" },
  { source: "./mine", commit: "", available: null, pulled: 1, adopted: 0, path: "./mine", problem: "un dossier n'est plus une bibliothèque" },
] as SkillSource[];

test("each library says its version, then Disponibles · Tirés · Adoptés, a dash for what it offers when it is at fault, and is unplugged", async () => {
  const { findAll, emitted } = await mount(SkillsLibraries, { sources });
  const [acme, folder] = findAll("[data-test=skills-library]");
  assert.match(acme!.textContent!, /acme\/skills · @abc1234/);
  const figures = (row: Element) => [...row.querySelectorAll("[data-test=skills-figure]")].map((f) => `${f.querySelector("dt")!.textContent} ${f.querySelector("dd")!.textContent}`);
  assert.deepEqual(figures(acme!), ["Disponibles 12", "Tirés 3", "Adoptés 2"]);
  assert.deepEqual(figures(folder!), ["Disponibles —", "Tirés 1", "Adoptés 0"]);
  assert.match(folder!.textContent!, /un dossier n'est plus une bibliothèque/);
  assert.ok(folder!.querySelector(".agent-error"));
  (folder!.querySelector("[data-test=skills-unplug]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.unplug, [["./mine"]]);
});

test("no library says so", async () => {
  const { find } = await mount(SkillsLibraries, { sources: [] });
  assert.match(find("[data-test=skills-libraries]")!.textContent!, /Aucune bibliothèque branchée/);
});
