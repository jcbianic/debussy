import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { SkillSource } from "../../utils/agentSkills.ts";
import SkillsLibraries from "./SkillsLibraries.vue";

const sources = [
  { source: "acme/skills", commit: "abc1234", skills: 3, path: "/rt/acme", problem: "" },
  { source: "./mine", commit: "", skills: 0, path: "./mine", problem: "un dossier n'est plus une bibliothèque" },
] as SkillSource[];

test("each library says its version and what it offers, or its problem, and is unplugged", async () => {
  const { findAll, emitted } = await mount(SkillsLibraries, { sources });
  const [acme, folder] = findAll("[data-test=skills-library]");
  assert.match(acme!.textContent!, /acme\/skills · @abc1234 · 3 skills/);
  assert.match(folder!.textContent!, /un dossier n'est plus une bibliothèque/);
  assert.ok(folder!.querySelector(".agent-error"));
  (folder!.querySelector("[data-test=skills-unplug]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.unplug, [["./mine"]]);
});

test("no library says so", async () => {
  const { find } = await mount(SkillsLibraries, { sources: [] });
  assert.match(find("[data-test=skills-libraries]")!.textContent!, /Aucune bibliothèque branchée/);
});
