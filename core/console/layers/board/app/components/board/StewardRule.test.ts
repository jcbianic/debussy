import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardStewardState } from "../../utils/boardStewards.ts";
import StewardRule from "./StewardRule.vue";

const NOW = Date.parse("2026-11-19T10:00:00Z");
const task = (more = {}) => ({ id: "watch", kind: "task", stalled: 15, pool: 5, after: 0, archiving: false, brief: "Tu es le task steward.", post: { function: "x", agents: [{ agent: "k7m2qx", agent_name: "Verdi", weight: 1, share: 70 }, { agent: "p3r9ab", agent_name: "Duparc", weight: 1, share: 30 }] }, next_card: 57, next_at: "2026-11-19T10:04:00Z", ...more }) as unknown as BoardStewardState;
const text = (el: Element | null): string => { const out: string[] = []; const walk = (n: Node) => { if (n.nodeType === 3) out.push(n.textContent!.trim()); else n.childNodes.forEach(walk); }; walk(el!); return out.filter(Boolean).join(" ").replace(/ ([,.])/g, "$1"); };

test("the rule is folded: its summary says what the steward does, and nothing else shows", async () => {
  const { find } = await mount(StewardRule, { entry: task(), stateLabel: "", now: NOW });
  assert.equal(find("[data-test=steward-rule]")!.hasAttribute("open"), false);
  assert.match(text(find("[data-test=stewards-does]")), /^Prévenu de chaque carte arrêtée sans un mot depuis plus de 15 min/);
});

test("a task steward's rule: its trigger, threshold and pool, next due, holders and shares, brief", async () => {
  const { find } = await mount(StewardRule, { entry: task(), stateLabel: "", now: NOW });
  const t = text(find("[data-test=steward-rule]"));
  assert.match(t, /Déclencheur Une carte arrêtée/);
  assert.match(t, /Seuil · pool 15 min · 5 cartes/);
  assert.match(t, /Prochaine échéance n° 57 dans 4 min/);
  assert.match(text(find("[data-test=stewards-holders]")), /Verdi 70 % Duparc 30 %/);
  assert.equal(text(find("[data-test=stewards-brief]")), "Tu es le task steward.");
});

test("a stage steward's rule says its state and, with no known next card, « à la prochaine entrée »", async () => {
  const { find } = await mount(StewardRule, { entry: task({ id: "stage:landing", kind: "stage", stalled: 0, pool: 0, after: 240, next_card: 0 }), stateLabel: "Atterrissage", now: NOW });
  const t = text(find("[data-test=steward-rule]"));
  assert.match(t, /Déclencheur Après 4 h dans l'état/);
  assert.match(t, /État Atterrissage/);
  assert.match(t, /Prochaine échéance à la prochaine entrée/);
});

test("a change of rule is asked of the Board Steward, who writes the file", async () => {
  const { find, emitted } = await mount(StewardRule, { entry: task(), stateLabel: "", now: NOW });
  assert.match(text(find(".steward-rule__ask")), /écrit par son Board Steward/);
  (find("[data-test=stewards-ask]") as HTMLElement).click();
  assert.equal(emitted.ask!.length, 1);
});
