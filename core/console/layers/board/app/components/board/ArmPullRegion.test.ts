import { test } from "node:test";
import assert from "node:assert/strict";
import { shallowRef } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { gateway, nuxt, reset } from "../../../../../test/nuxt.ts";
import { BOARD, state } from "../../../test/fixtures.ts";
import ArmPullRegion from "./ArmPullRegion.vue";

const group = { id: "backend", label: "Remise backend", kind: "pulls", labels: ["remise:backend"], state: "open", assignee: "", milestone: "", status: "", repository: "acme/app", connected: false, criteria: "PR ouvertes avec remise:backend" };
const types = [
  { id: "std", label: "Standard", birth: "todo", artifacts: [], decisions: [], journal: [], handler: null },
  { id: "resume", label: "Reprise", birth: "doing", artifacts: [], decisions: [], journal: [], handler: null },
];
const DETAIL = { board: { ...BOARD, pulls: [group], types, states: [state("todo", null, "À faire"), state("doing", ["todo"], "En cours")] } };
const pull = (number: number, more = {}) => ({
  number, ref: `acme/app#${number}`, title: `PR ${number}`, url: `https://github.com/acme/app/pull/${number}`, body: `corps ${number}`, author: "lea", state: "open", draft: false,
  head: `branche-${number}`, base: "main", card: null, refusal: "", why: "", last_type: "", ...more,
});
const LIST = { board: "flux", group, repository: "acme/app", last_type: "resume", pulls: [pull(418), pull(409, { card: 312, refusal: "ARMED", why: "Déjà armée par la carte 312." })] };
const wait = async (until: () => boolean) => { for (let i = 0; i < 60 && !until(); i++) await new Promise((r) => setTimeout(r, 10)); };
const click = (el: Element | null) => (el as HTMLElement).click();

function serve() {
  reset();
  gateway.on("GET /api/boards/flux", DETAIL);
  gateway.on("GET /api/cards/board/flux/pulls", LIST);
  gateway.on("GET /api/cards/board/flux/pull", (c: { query?: Record<string, unknown> }) => {
    const n = Number(String(c.query?.address).replace(/\D/g, ""));
    return n === 409 ? LIST.pulls[1] : pull(n, { last_type: "resume" });
  });
}

test("442:C9 arms a pull request chosen in its group", async () => {
  serve();
  gateway.on("POST /api/cards/arm", { id: 451 });
  const { find, findAll, emitted } = await mount(ArmPullRegion, { board: "flux", open: true });
  await wait(() => findAll("[data-test=board-pull-row]").length === 2);
  click(findAll("[data-test=board-pull-row]")[0]!);
  await wait(() => !!find("[data-test=board-pull-submit]"));
  assert.deepEqual(gateway.to("GET /api/cards/board/flux/pull").map((c) => c.query), [{ address: "acme/app#418" }]);   // the list's row is read by its address
  assert.match(find("[data-test=board-pull-preview]")!.textContent!, /PR 418/);
  click(find("[data-test=board-pull-submit]"));
  await wait(() => !!emitted.armed);
  assert.deepEqual(gateway.to("POST /api/cards/arm").map((c) => c.body), [{ board: "flux", pull: "acme/app#418", type: "resume", brief: "" }]);
  assert.equal(emitted.armed!.length, 1);
});

test("442:C9 arms a pull request from its address after its preview, with the brief added", async () => {
  serve();
  gateway.on("POST /api/cards/arm", { id: 452 });
  const { find, findAll, set } = await mount(ArmPullRegion, { board: "flux", open: true });
  await wait(() => findAll("[data-test=board-pull-row]").length === 2);
  const input = find("[data-test=board-pull-address]") as HTMLInputElement;
  input.value = "#425"; input.dispatchEvent(new Event("input", { bubbles: true }));
  await set({});
  click(find("[data-test=board-pull-look]"));
  await wait(() => !!find("[data-test=board-pull-submit]"));
  assert.deepEqual(gateway.to("GET /api/cards/board/flux/pull").map((c) => c.query), [{ address: "#425" }]);
  const brief = find("[data-test=board-pull-brief]") as HTMLTextAreaElement;
  brief.value = "Reste le HTTP."; brief.dispatchEvent(new Event("input", { bubbles: true }));
  await set({});
  click(find("[data-test=board-pull-submit]"));
  await wait(() => gateway.to("POST /api/cards/arm").length > 0);
  assert.deepEqual(gateway.to("POST /api/cards/arm").map((c) => c.body), [{ board: "flux", pull: "acme/app#425", type: "resume", brief: "Reste le HTTP." }]);
});

test("442:C9 a refusal shows in the tab, with no button, and arms nothing; an unreadable address says so", async () => {
  serve();
  const { find, findAll, set } = await mount(ArmPullRegion, { board: "flux", open: true });
  await wait(() => findAll("[data-test=board-pull-row]").length === 2);
  const rows = findAll("[data-test=board-pull-row]") as HTMLButtonElement[];
  assert.equal(rows[1]!.disabled, true);   // armed by card 312: not chosen from the list
  assert.equal(find("[data-test=board-pull-card]")!.getAttribute("href"), "/cards/312");
  const input = find("[data-test=board-pull-address]") as HTMLInputElement;
  input.value = "#409"; input.dispatchEvent(new Event("input", { bubbles: true }));
  await set({});
  click(find("[data-test=board-pull-look]"));
  await wait(() => !!find("[data-test=board-pull-refusal]"));
  assert.match(find("[data-test=board-pull-refusal]")!.textContent!, /Déjà armée par la carte 312/);
  assert.equal(find("[data-test=board-pull-submit]"), null);
  assert.equal(gateway.to("POST /api/cards/arm").length, 0);
  gateway.on("GET /api/cards/board/flux/pull", () => { throw gateway.failure(404, "acme/app#9999 : aucune PR à cette adresse sur GitHub."); });
  input.value = "#9999"; input.dispatchEvent(new Event("input", { bubbles: true }));
  await set({});
  click(find("[data-test=board-pull-look]"));
  await wait(() => !!find("[data-test=board-pull-address-failure]"));
  assert.match(find("[data-test=board-pull-address-failure]")!.textContent!, /aucune PR à cette adresse/);
});

test("442:C9 a refusal of the arming itself (409 HELD) stays in the tab, and the dialog is not told", async () => {
  serve();
  gateway.on("POST /api/cards/arm", () => { throw gateway.failure(409, "Sa branche est tenue par la carte 298.", "HELD"); });
  const { find, findAll, emitted } = await mount(ArmPullRegion, { board: "flux", open: true });
  await wait(() => findAll("[data-test=board-pull-row]").length === 2);
  click(findAll("[data-test=board-pull-row]")[0]!);
  await wait(() => !!find("[data-test=board-pull-submit]"));
  click(find("[data-test=board-pull-submit]"));
  await wait(() => !!find("[data-test=board-pull-error]"));
  assert.match(find("[data-test=board-pull-error]")!.textContent!, /tenue par la carte 298/);
  assert.equal(emitted.armed, undefined);
});

test("442:C9 each type says the state its card is born in; the last type armed is chosen first", async () => {
  serve();
  const { find, findAll } = await mount(ArmPullRegion, { board: "flux", open: true });
  await wait(() => findAll("[data-test=board-pull-row]").length === 2);
  click(findAll("[data-test=board-pull-row]")[0]!);
  await wait(() => findAll("[data-test=board-pull-type]").length === 2);
  const labels = findAll("[data-test=board-pull-types] label").map((l) => l.textContent!.replace(/\s+/g, " ").trim());
  assert.match(labels[0]!, /^Standard\s*naît en À faire$/);
  assert.match(labels[1]!, /^Reprise\s*naît en En cours$/);
  assert.deepEqual((findAll("[data-test=board-pull-type]") as HTMLInputElement[]).map((i) => i.checked), [false, true]);
  assert.match(find("[data-test=board-pull-consequence]")!.textContent!, /naîtra en En cours sur branche-418/);
});

test("442:C9 on the page, where the board is already read, the list is read as the tab shows: no click on « Relire »", async () => {
  serve();
  nuxt.data.set("board-flux", { data: shallowRef(structuredClone(DETAIL)), error: shallowRef(undefined) });   // what the page has read before the dialog
  const { findAll } = await mount(ArmPullRegion, { board: "flux", open: true });
  await wait(() => findAll("[data-test=board-pull-row]").length === 2);
  assert.equal(gateway.to("GET /api/cards/board/flux/pulls").length, 1);   // once: neither twice, nor on a click
});

test("442:C9 two pull requests read one after the other: the preview is of the last one asked, whatever answers last", async () => {
  serve();
  let release!: () => void;
  const held = new Promise<void>((r) => { release = r; });
  gateway.on("GET /api/cards/board/flux/pull", async (c: { query?: Record<string, unknown> }) => {
    const n = Number(String(c.query?.address).replace(/\D/g, ""));
    if (n === 418) await held;   // the first answers last
    return pull(n);
  });
  const { find, findAll, set } = await mount(ArmPullRegion, { board: "flux", open: true });
  await wait(() => findAll("[data-test=board-pull-row]").length === 2);
  const input = find("[data-test=board-pull-address]") as HTMLInputElement;
  const look = async (a: string) => { input.value = a; input.dispatchEvent(new Event("input", { bubbles: true })); await set({}); click(find("[data-test=board-pull-look]")); };
  await look("#418");
  await look("#425");
  await wait(() => /PR 425/.test(find("[data-test=board-pull-preview]")!.textContent!));
  release();
  await new Promise((r) => setTimeout(r, 30));
  assert.match(find("[data-test=board-pull-preview]")!.textContent!, /PR 425/);
});

test("473:C7 a pull group without labels says the brick's criteria, in its tab and when it lists nothing", async () => {
  reset();
  const open = { ...group, id: "ouvertes", label: "Ouvertes", labels: [] as string[], criteria: "toutes les PR ouvertes (100 au plus)" };
  gateway.on("GET /api/boards/flux", { board: { ...BOARD, pulls: [group, open], types, states: DETAIL.board.states } });
  gateway.on("GET /api/cards/board/flux/pulls", { ...LIST, group: open, pulls: [] });
  const { find, findAll } = await mount(ArmPullRegion, { board: "flux", open: true });
  await wait(() => !!find("[data-test=board-pull-none]"));
  assert.match(find("[data-test=board-pull-none]")!.textContent!, /« toutes les PR ouvertes \(100 au plus\) » dans acme\/app/);
  const tabs = findAll("[data-test=board-pull-group] button").map((b) => b.textContent!.replace(/\s+/g, " ").trim());
  assert.match(tabs[1]!, /toutes les PR ouvertes/);
});

// Card 473 (T3b): « Reprendre à l'état », the states a card of the type may be born at, as the core gives them (`births`).
const owes = { decision: "framing", label: "Verdict de cadrage", gate: "build", gate_label: "Implémentation" };
const born = (rows: [string, string, unknown[]][]) => rows.map(([state, label, o]) => ({ state, label, owes: o }));
const WITH_BIRTHS = { board: { ...DETAIL.board, types: [
  { ...types[0]!, id: "work", label: "Travail", birth: "framing", births: born([["framing", "Cadrage", []], ["build", "Implémentation", []], ["review", "Revue", [owes]]]) },
  { ...types[1]!, id: "resume", label: "Reprise", birth: "review", births: born([["review", "Revue", []], ["landing", "Atterrissage", []]]) },
] } };
const entries = (findAll: (s: string) => Element[]) => (findAll("[data-test=board-pull-state]") as HTMLInputElement[]).map((i) => [i.value, i.checked]);

async function opened() {
  serve();
  gateway.on("GET /api/boards/flux", WITH_BIRTHS);
  gateway.on("POST /api/cards/arm", { id: 460 });
  const view = await mount(ArmPullRegion, { board: "flux", open: true });
  await wait(() => view.findAll("[data-test=board-pull-row]").length === 2);
  click(view.findAll("[data-test=board-pull-row]")[0]!);
  await wait(() => view.findAll("[data-test=board-pull-state]").length > 0);
  return view;
}

test("473:C12 Reprise starts at Revue and owes nothing", async () => {
  const { find, findAll } = await opened();
  assert.deepEqual(entries(findAll), [["review", true], ["landing", false]]);   // the last type armed is Reprise
  assert.equal(find("[data-test=board-pull-owed]"), null);
  assert.match(find("[data-test=board-pull-consequence]")!.textContent!, /naîtra en Revue sur branche-418/);
});

test("473:C12 choosing Work puts the state back at Cadrage", async () => {
  const { findAll, set } = await opened();
  click(findAll("[data-test=board-pull-state]")[1]!);   // Atterrissage, chosen by hand
  await set({});
  click(findAll("[data-test=board-pull-type]")[0]!);   // Work
  await wait(() => entries(findAll)[0]?.[0] === "framing");
  assert.deepEqual(entries(findAll), [["framing", true], ["build", false], ["review", false]]);
});

test("473:C12 Work at Revue says it will still owe Verdict de cadrage", async () => {
  const { find, findAll, set } = await opened();
  click(findAll("[data-test=board-pull-type]")[0]!);
  await wait(() => entries(findAll)[0]?.[0] === "framing");
  assert.equal(find("[data-test=board-pull-owed]"), null);
  click(findAll("[data-test=board-pull-state]")[2]!);
  await set({});
  assert.match(find("[data-test=board-pull-owed]")!.textContent!, /devra encore : Verdict de cadrage, pour revenir en Implémentation/);
  assert.match(find("[data-test=board-pull-consequence]")!.textContent!, /naîtra en Revue/);
});

test("473:C12 arming sends the state chosen", async () => {
  const { find, findAll, set, emitted } = await opened();
  click(findAll("[data-test=board-pull-state]")[1]!);
  await set({});
  click(find("[data-test=board-pull-submit]"));
  await wait(() => !!emitted.armed);
  assert.deepEqual(gateway.to("POST /api/cards/arm").map((c) => c.body), [{ board: "flux", pull: "acme/app#418", type: "resume", brief: "", state: "landing" }]);
});
