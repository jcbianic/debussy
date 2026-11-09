import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardDetail } from "../../utils/cards.ts";
import Rail from "./Rail.vue";

const detail = (archived_at: string | null, board = ""): CardDetail => ({
  card: { id: 1, title: "T", brief: "", state: "todo", state_at: "", board, requester: "director", requester_name: "director", created_at: "", updated_at: "", archived_at, type: "", issue: "", issue_url: "" },
  activity: { word: "manual", since: "", late: false, orchestrator: "", orchestrator_name: "", active: 0, cost_usd: 0, deposited: [], progress: "", progress_at: "", turn: 0 },
  journal: [], sessions: [], moves: [], orchestrator: null, type: null, outcome: "", stray: false, retypes: [], writable: [], artifacts: [], decisions: [], awaited: [], waiting: [], course: [], since: "", groups: [], waited: 0,
});
const button = (find: (s: string) => Element | null, test: string) => find(`[data-test=${test}]`) as HTMLButtonElement | null;

test("a card is archived in two steps, and an archived card is unarchived in one", async () => {
  const { find, set, emitted } = await mount(Rail, { detail: detail(null), busy: false, failure: "" });
  assert.equal(button(find, "card-unarchive"), null);
  button(find, "card-archive")!.click();
  await set({});
  button(find, "card-archive-confirm")!.click();
  assert.deepEqual(emitted.archive, [[]]);

  await set({ detail: detail("2026-11-09T10:00:00Z") });
  assert.equal(button(find, "card-archive"), null);
  assert.equal(button(find, "card-archive-confirm"), null);
  assert.equal(find("[data-test=card-next-state]"), null);   // an archived card's state no longer changes
  button(find, "card-unarchive")!.click();
  assert.deepEqual(emitted.unarchive, [[]]);
});

test("a card on a board shows its orchestrator, or that it has none, and is told from the rail", async () => {
  const { find, set, emitted } = await mount(Rail, { detail: detail(null), busy: false, failure: "", message: "" });
  assert.equal(find("[data-test=card-tell]"), null); // no board, no orchestrator
  await set({ detail: detail(null, "flux") });
  assert.match(find(".card-none")!.textContent!, /Pas d'orchestrateur/);
  const orchestrator = { id: "s1", name: "card-1", status: "idle" } as unknown as CardDetail["orchestrator"];
  await set({ detail: { ...detail(null, "flux"), orchestrator }, message: "Où en es-tu ?" });
  assert.equal(find("[data-test=card-orchestrator] a")!.getAttribute("href"), "/sessions/s1"); // by its id, never its name
  assert.equal(find("[data-test=card-orchestrator] a")!.textContent, "card-1");
  find("[data-test=card-tell]")!.closest("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.tell, [[]]);
});

test("the kinds the Director may write are offered, and a line is written from the rail", async () => {
  const kinds = [{ id: "answer", label: "Réponse", by: "director", answers: "" }, { id: "phase", label: "Phase", by: "", answers: "" }];
  const lines: unknown[] = [];
  const { find, set, emitted } = await mount(Rail, { detail: detail(null, "flux"), busy: false, failure: "", line: { kind: "", text: "" }, "onUpdate:line": (l: unknown) => lines.push(l) });
  assert.equal(find("[data-test=card-line]"), null); // nothing it may write
  await set({ detail: { ...detail(null, "flux"), writable: kinds } });
  const select = find("[data-test=card-line-kind]") as HTMLSelectElement;
  assert.deepEqual([...select.options].map((o) => o.textContent), ["Réponse", "Phase"]);
  select.value = "phase";
  select.dispatchEvent(new Event("change"));
  assert.deepEqual(lines.at(-1), { kind: "phase", text: "" });
  await set({ line: { kind: "phase", text: "Une seule page." } });
  find("[data-test=card-line]")!.closest("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.write, [[]]);
  await set({ detail: { ...detail(null, "flux"), writable: [kinds[0]!] } });
  assert.equal(find("[data-test=card-line-kind]"), null); // one kind: no choice, its label on the button
  assert.match(find(".card-line, [data-test=card-line]")!.closest("form")!.textContent!, /Écrire : Réponse/);
});

test("on a board, the rail says the card's type and where it stands, and offers the types its board admits", async () => {
  const d: CardDetail = {
    ...detail(null, "flux"),
    outcome: "success",
    retypes: [{ type: "vite", label: "Vite", refused: "" }, { type: "analyse", label: "Analyse", refused: "une carte « Analyse » ne passe pas par todo" }],
  };
  const { find, emitted } = await mount(Rail, { detail: d, busy: false, failure: "" });
  assert.match(find("[data-test=card-facts]")!.textContent!, /Type\s*aucun/);
  assert.match(find("[data-test=card-facts]")!.textContent!, /finie, réussie/);
  const pick = find("[data-test=card-retype]") as HTMLSelectElement;
  assert.deepEqual([...pick.options].map((o) => [o.value, o.disabled]), [["", false], ["vite", false], ["analyse", true]]);
  assert.match(pick.options[2]!.textContent!, /ne passe pas par todo/);
  pick.value = "vite";
  pick.dispatchEvent(new Event("change"));
  await new Promise((r) => setTimeout(r));
  find("[data-test=card-retype-submit]")!.closest("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.type, [["vite"]]);
  assert.equal(find("[data-test=card-stray]"), null);
});

test("a stray says so, and a card on no board has no type to change", async () => {
  const { find, set } = await mount(Rail, { detail: { ...detail(null, "flux"), stray: true }, busy: false, failure: "" });
  assert.match(find("[data-test=card-stray]")!.textContent!, /hors du chemin de son type/);
  await set({ detail: detail(null) });
  assert.equal(find("[data-test=card-retype]"), null);
  assert.doesNotMatch(find("[data-test=card-facts]")!.textContent!, /Type/);
});
