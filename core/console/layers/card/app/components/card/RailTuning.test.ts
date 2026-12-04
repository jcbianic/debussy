import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardDetail } from "../../utils/cards.ts";
import { detail as fixture } from "../../../test/fixtures.ts";
import RailTuning from "./RailTuning.vue";

const HARNESSES = [{ harness: "claude", name: "Claude Code", default: true, models: true, why: "" }, { harness: "vibe", name: "Mistral Vibe", default: false, models: false, why: "" }];
const tuned = (more: Record<string, unknown> = {}) => ({
  harness: "claude", harness_from: "instance", model: "opus", model_from: "agent", effort: "high", effort_from: "agent",
  harnesses: HARNESSES, unheld: [], cleared: [], agent_file: true, ...more,
});
const base = fixture();
const detail = (t: unknown = tuned()): CardDetail => ({ ...base, tuned: t as never });
const text = (el: Element | null) => el?.textContent?.replace(/\s+/g, " ").trim();
const rows = (findAll: (s: string) => Element[]) => findAll("[data-test=card-tuning-row]").map((r) => `${text(r.querySelector("dt"))} ${text(r.querySelector("dd"))}`);

test("353:C11 three lines, locked at creation, each value with the origin the domain gives it, even before any session", async () => {
  const { find, findAll } = await mount(RailTuning, { detail: detail() });
  assert.match(text(find("[data-test=card-rail-tuning]"))!, /Réglage.*fixé à la création/);
  assert.deepEqual(rows(findAll), ["Harnais Claude Code défaut de l'instance · claude", "Modèle Opus défaut de l'agent · opus", "Effort Haut défaut de l'agent · high"]);
});

test("353:C11 what the card chose says so; an effort nobody sets is the harness's", async () => {
  const { findAll } = await mount(RailTuning, { detail: detail(tuned({ model: "sonnet", model_from: "asked", effort: "", effort_from: "harness" })) });
  assert.deepEqual(rows(findAll), ["Harnais Claude Code défaut de l'instance · claude", "Modèle Sonnet choisi pour cette carte", "Effort le harnais choisit défaut du harnais"]);
});

test("353:C11 a harness that holds no model has its model and effort at its own defaults, said by what the domain says it holds", async () => {
  const { findAll } = await mount(RailTuning, { detail: detail(tuned({ harness: "vibe", harness_from: "asked", model: "", model_from: "harness", effort: "", effort_from: "harness" })) });
  assert.deepEqual(rows(findAll), ["Harnais Mistral Vibe choisi pour cette carte", "Modèle défauts de Mistral Vibe", "Effort défauts de Mistral Vibe"]);
});

test("a card whose type offers no tuning shows nothing", async () => {
  const { find } = await mount(RailTuning, { detail: detail(null) });
  assert.equal(find("[data-test=card-rail-tuning]"), null);
});
