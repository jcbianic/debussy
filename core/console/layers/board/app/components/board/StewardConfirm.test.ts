import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardStewardState } from "../../utils/boardStewards.ts";
import StewardConfirm from "./StewardConfirm.vue";

const NOW = Date.parse("2026-11-19T10:00:00Z");
const keeper = (name: string, cards: number[] = []) => ({ name, session: `s-${name}`, status: "idle", cost_usd: 1, last_said: "", last_card: 0, cards: cards.map((id) => ({ id, title: `Carte ${id}`, told_at: "" })) });
const seat = (name: string) => ({ name, sessions: 1, current: { id: `s-${name}`, name: `${name}.2`, started_at: "2026-11-19T09:00:00Z", ended_at: null } });
const entry = (more: Partial<BoardStewardState> = {}) => ({
  id: "watch", kind: "task", status: "idle", held: 0, pool: 5, post: { function: "x", agents: [{ agent: "board-steward" }] }, agents: [seat("task-1"), seat("task-2")],
  keepers: [keeper("task-1", [57, 61]), keeper("task-2")], cards: [], ...more,
}) as unknown as BoardStewardState;
const base = { kind: "relieve", entry: entry(), stateLabel: "Revue", now: NOW, busy: false, failure: "", reason: "", keeper: "task-1" };
const text = (el: Element | null) => (el?.textContent ?? "").replace(/\s+/g, " ").trim();

test("nothing is drawn while no confirmation is open", async () => {
  const { find } = await mount(StewardConfirm, { ...base, kind: "" });
  assert.equal(find("[data-test=steward-confirm]"), null);
});

test("relieving says what happens, asks the keeper among several and a reason, and cannot be sent without one", async () => {
  const { find, findAll, set, emitted } = await mount(StewardConfirm, base);
  assert.equal(find("[data-modal]")!.getAttribute("data-modal"), "Relever task-1 ?");
  assert.match(text(find("[data-test=steward-confirm]")), /task-1\.2 est archivée/);
  assert.equal(text(find("[data-test=steward-confirm-kept]")), "Elle reçoit, en données, les cartes qu'il garde : n° 57, n° 61.");
  assert.equal(findAll("[data-test=steward-confirm-keepers] input").length, 2);
  const ok = find("[data-test=steward-confirm-ok]") as HTMLButtonElement;
  assert.equal(ok.disabled, true);
  find("[data-test=steward-confirm]")!.dispatchEvent(new Event("submit"));
  assert.equal(emitted.confirm, undefined);
  await set({ reason: "   " });
  assert.equal((find("[data-test=steward-confirm-ok]") as HTMLButtonElement).disabled, true);
  await set({ reason: "son contexte est plein" });
  assert.equal((find("[data-test=steward-confirm-ok]") as HTMLButtonElement).disabled, false);
  find("[data-test=steward-confirm]")!.dispatchEvent(new Event("submit"));
  assert.equal(emitted.confirm!.length, 1);
});

test("choosing another keeper changes who is relieved and what it keeps", async () => {
  const { find, emitted } = await mount(StewardConfirm, base);
  const radio = find("[data-test=steward-confirm-keeper-task-2]") as HTMLInputElement;
  radio.checked = true;
  radio.dispatchEvent(new Event("change"));
  assert.deepEqual(emitted["update:keeper"], [["task-2"]]);
});

test("a single keeper is not asked, and one that keeps nothing says so", async () => {
  const one = entry({ keepers: [keeper("task-1")], agents: [seat("task-1")] } as never);
  const { find } = await mount(StewardConfirm, { ...base, entry: one });
  assert.equal(find("[data-test=steward-confirm-keepers]"), null);
  assert.equal(text(find("[data-test=steward-confirm-kept]")), "Il ne garde aucune carte.");
});

test("a stage steward's relief is titled by its agent", async () => {
  const stage = entry({ kind: "stage", keepers: [keeper("stage-1")], agents: [seat("stage-1")] } as never);
  const { find } = await mount(StewardConfirm, { ...base, entry: stage });
  assert.equal(find("[data-modal]")!.getAttribute("data-modal"), "Relever board-steward ?");
});

test("suspending says what is held back, the notices due within the hour, and that it holds for the whole post", async () => {
  const cards = [{ card: 61, title: "Filtre", told: false, at: "2026-11-19T10:20:00Z" }, { card: 63, title: "Export", told: false, at: "2026-11-19T13:00:00Z" }];
  const { find, set } = await mount(StewardConfirm, { ...base, kind: "suspend", entry: entry({ cards } as never) });
  assert.equal(find("[data-modal]")!.getAttribute("data-modal"), "Suspendre le task steward ?");
  assert.match(text(find("[data-test=steward-confirm]")), /retenus : 1 est dû dans l'heure \(n° 61\) ; ils partiront d'un coup à la reprise\./);
  assert.match(text(find("[data-test=steward-confirm]")), /Vaut pour tout le poste : ses 2 gardiens\./);
  assert.match(text(find("[data-test=steward-confirm]")), /Sur cette machine seulement ; le fichier du board ne change pas\./);
  await set({ entry: entry({ kind: "stage", cards: [] } as never) });
  assert.equal(find("[data-modal]")!.getAttribute("data-modal"), "Suspendre le stage steward de Revue ?");
  assert.doesNotMatch(text(find("[data-test=steward-confirm]")), /tout le poste/);
});

test("resuming says how many notices leave at once, which ones, and that new task stewards may be born one per slice of N cards", async () => {
  const cards = [{ card: 61, title: "Filtre", told: false, at: "2026-11-19T09:00:00Z" }, { card: 63, title: "Export", told: false, at: "2026-11-19T09:10:00Z" }];
  const { find, set } = await mount(StewardConfirm, { ...base, kind: "resume", entry: entry({ status: "off", held: 2, cards } as never) });
  assert.equal(text(find("[data-test=steward-confirm-says]")), "2 avis retenus partent maintenant, d'un coup : n° 61 « Filtre », n° 63 « Export ».");
  assert.equal(text(find("[data-test=steward-confirm-born]")), "De nouveaux task stewards peuvent naître, un par tranche de 5 cartes.");
  await set({ entry: entry({ kind: "stage", status: "off", held: 1, cards: [cards[0]] } as never) });
  assert.match(text(find("[data-test=steward-confirm-says]")), /^1 avis retenu part maintenant/);
  assert.equal(find("[data-test=steward-confirm-born]"), null);
});

test("the brick's refusal is shown in its own words, and cancelling closes", async () => {
  const { find, emitted } = await mount(StewardConfirm, { ...base, reason: "x", failure: "Il travaille : réessayez à son repos." });
  assert.equal(text(find("[role=alert]")), "Il travaille : réessayez à son repos.");
  (find("[data-test=steward-confirm-cancel]") as HTMLElement).click();
  assert.equal(emitted.close!.length, 1);
});
