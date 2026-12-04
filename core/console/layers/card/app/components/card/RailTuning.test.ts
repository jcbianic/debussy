import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardDetail } from "../../utils/cards.ts";
import { detail as fixture } from "../../../test/fixtures.ts";
import RailTuning from "./RailTuning.vue";

const session = (harness: string, model: string, effort: string) => ({ id: "s1", harness, model, effort }) as never;
const base = fixture();
const detail = (over: { tunable?: boolean; tuning?: Record<string, string> | null; session?: unknown } = {}): CardDetail => ({
  ...base,
  tunable: over.tunable ?? true,
  card: { ...base.card, tuning: (over.tuning ?? null) as never },
  activity: { ...base.activity, handler_agent: "ravel" },
  agents: [{ id: "ravel", name: "Ravel", sessions: [over.session ?? session("claude", "opus", "high")] } as never],
});
const text = (el: Element | null) => el?.textContent?.replace(/\s+/g, " ").trim();
const rows = (findAll: (s: string) => Element[]) => findAll("[data-test=card-tuning-row]").map((r) => `${text(r.querySelector("dt"))} ${text(r.querySelector("dd"))}`);

test("353:C11 three lines, locked at creation, always shown on a card of a type that offers them, even when nothing was chosen", async () => {
  const { find, findAll } = await mount(RailTuning, { detail: detail() });
  assert.match(text(find("[data-test=card-rail-tuning]"))!, /Réglage.*fixé à la création/);
  assert.deepEqual(rows(findAll), ["Harnais Claude Code défaut de l'agent · claude", "Modèle Opus défaut de l'agent · opus", "Effort Haut défaut de l'agent · high"]);
});

test("353:C11 what was chosen for the card says so, the rest stays the agent's", async () => {
  const { findAll } = await mount(RailTuning, { detail: detail({ tuning: { harness: "", model: "sonnet", effort: "" } }) });
  assert.deepEqual(rows(findAll), ["Harnais Claude Code défaut de l'agent · claude", "Modèle Sonnet choisi pour cette carte", "Effort Haut défaut de l'agent · high"]);
});

test("353:C11 a card on Vibe has its model and effort at Vibe's defaults; a handler with no session yet shows no value it does not know", async () => {
  const vibe = await mount(RailTuning, { detail: detail({ tuning: { harness: "vibe", model: "", effort: "" }, session: session("vibe", "", "") }) });
  assert.deepEqual(rows(vibe.findAll), ["Harnais Mistral Vibe choisi pour cette carte", "Modèle défauts de Mistral Vibe", "Effort défauts de Mistral Vibe"]);
  const none = await mount(RailTuning, { detail: { ...detail(), agents: [] } });
  assert.deepEqual(rows(none.findAll), ["Harnais — défaut de l'agent", "Modèle — défaut de l'agent", "Effort — défaut de l'agent"]);
});

test("a card whose type does not offer the tuning and that chose none shows nothing", async () => {
  const { find } = await mount(RailTuning, { detail: detail({ tunable: false }) });
  assert.equal(find("[data-test=card-rail-tuning]"), null);
});
