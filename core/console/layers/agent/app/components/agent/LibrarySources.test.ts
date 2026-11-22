import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { SkillSource } from "../../utils/agentSkills.ts";
import LibrarySources from "./LibrarySources.vue";

const sources = [
  { source: "acme/skills", commit: "abc1234", skills: 3, avatars: 2, agents: 1, path: "/rt/acme", problem: "" },
  { source: "./mine", commit: "", skills: 0, avatars: 0, agents: 0, path: "./mine", problem: "un dossier n'est plus une bibliothèque" },
] as SkillSource[];

test("each source says its version and what it offers by kind, or its problem, and is unplugged", async () => {
  const { findAll, emitted } = await mount(LibrarySources, { sources });
  const [acme, folder] = findAll("[data-test=library-source]");
  assert.match(acme!.textContent!, /acme\/skills · @abc1234 · 3 skills · 2 avatars · 1 agent/);
  assert.match(folder!.textContent!, /un dossier n'est plus une bibliothèque/);
  assert.ok(folder!.querySelector(".agent-error"));
  (folder!.querySelector("[data-test=skills-unplug]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.unplug, [["./mine"]]);
});

test("no source says so", async () => {
  const { find } = await mount(LibrarySources, { sources: [] });
  assert.match(find("[data-test=library-sources]")!.textContent!, /Aucune source branchée/);
});
