import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardStewardState } from "../../utils/boardStewards.ts";
import type { BoardRecruit, BoardWatch } from "../../utils/boardTeam.ts";
import type { BoardRoutine } from "../../utils/boardRoutines.ts";
import type { BoardView } from "../../utils/boards.ts";
import Stewards from "./Stewards.vue";

const NOW = Date.parse("2026-11-19T10:00:00Z");
const post = (agent: string) => ({ function: "f", agent, agent_name: agent, tunable: false });
const entry = (id: string, more: Partial<BoardStewardState> = {}) => ({
  id, kind: id === "watch" ? "task" : "stage", state: id === "watch" ? "" : id.slice(6), post: post("board-steward"), brief: "", after: 0, archiving: false, stalled: 15, pool: 5,
  agents: [], status: "idle", in_charge: 2, cards: [], next_card: 0, next_at: "", ...more,
}) as unknown as BoardStewardState;
const states = (...ids: string[]) => ids.map((id) => ({ id, label: id.toUpperCase() }));
const routine = (more = {}) => ({ routine: { id: "hygiene", label: "Hygiène d'architecture", every: 360, title: "T", type: "", brief: "", quota: "", places: 0, empty: false }, on: true, card: 0, last_at: "", next_at: "2026-11-19T10:12:00Z", held: "waiting", why: "", ...more }) as unknown as BoardRoutine;
const board = (more = {}) => ({ id: "flux", name: "Flux", problem: "", steward: post("lead"), watch: { pool: 5, stalled: 15 }, ...more }) as unknown as BoardView;
const recruit = (agent: string) => ({ agent, agent_name: agent.toUpperCase(), has_face: false, posts: [], department: "", working: false, awaits: false, cards: 0, reliefs: 0 }) as unknown as BoardRecruit;
const props = (more = {}) => ({ board: board(), stewards: [entry("watch")], states: states("a", "b", "c"), routines: [], now: NOW, watch: null, recruits: [recruit("board-steward")], atWork: null, busy: false, failure: "", ...more });
const watching = (): BoardWatch => ({
  board: "flux", unsaid: [9], stopped: 2,
  keepers: [
    { name: "task-flux-1", session: "id-1", status: "running", cost_usd: 0.4, last_said: "", last_card: 7, cards: [
      { id: 4, title: "Le tableau", state: "build", since: "2026-11-19T14:30:00Z", told_at: "2026-11-19T14:52:00Z", n: 1, tries: 2, asks: false },
      { id: 7, title: "La grille", state: "framing", since: "2026-11-19T13:00:00Z", told_at: "2026-11-19T14:10:00Z", n: 2, tries: 2, asks: true },
    ] },
    { name: "task-flux-2", session: "", status: "", cost_usd: 0, last_said: "", last_card: 0, cards: [] },
  ],
});
const flat = (el: Element): string => { const out: string[] = []; const walk = (n: Node) => { if (n.nodeType === 3) out.push(n.textContent!.trim()); else n.childNodes.forEach(walk); }; walk(el); return out.filter(Boolean).join(" "); };
const text = (find: (s: string) => Element | null, s: string) => flat(find(s)!);
const parts = (findAll: (s: string) => Element[]) => findAll("[data-test=board-stewards] .veille__part").map((e) => e.getAttribute("data-test"));
const fold = "[data-test=board-stewards]";

test("the Veille is a fold of the rail, with the guard, the watched states, then the routines", async () => {
  const { find, findAll } = await mount(Stewards, props({ routines: [routine()] }));
  assert.equal(find(fold)!.tagName, "SECTION");
  assert.match(text(find, `${fold} .fold__title`), /Veille/);
  assert.deepEqual(parts(findAll), ["board-veille-guard", "board-veille-states", "board-veille-routines"]);
});

test("its count is the brick's figure of the cards stopped, each once (a kept card whose Director is asked is not one): it counts none itself", async () => {
  const { find, set } = await mount(Stewards, props({ watch: watching() }));
  assert.equal(text(find, `${fold} .fold__head b`), "2");
  await set({ watch: null });
  assert.equal(text(find, `${fold} .fold__head b`), "0");
  assert.equal(find(`${fold} .fold__head b`)!.getAttribute("title"), "Nombre de cartes arrêtées");
});

test("the task steward says its cards in charge and its threshold, and its status is its dot", async () => {
  const { find, emitted } = await mount(Stewards, props({ stewards: [entry("watch", { in_charge: 3, status: "running", stalled: 15 })] }));
  assert.equal(text(find, "[data-test=board-stewards-task]"), "Task Steward 3 cartes en charge · seuil 15 min");
  assert.equal(find("[data-test=board-stewards-task] [data-status]")!.getAttribute("data-status"), "running");
  (find("[data-test=board-stewards-task]") as HTMLElement).click();
  assert.deepEqual(emitted.open, [["watch"]]);
});

test("a task steward switched off says since when", async () => {
  const { find } = await mount(Stewards, props({ stewards: [entry("watch", { status: "off", off_since: "2026-11-19T09:05:00Z" } as Partial<BoardStewardState>)] }));
  assert.match(text(find, "[data-test=board-stewards-task]"), /suspendu depuis 09:05/);
});

test("the guard lists each task steward with its cards: link, state, try n of N, since when, and whether the Director is asked", async () => {
  const { find, findAll } = await mount(Stewards, props({ watch: watching() }));
  const keepers = findAll("[data-test=board-watch-keeper]");
  assert.deepEqual(keepers.map((k) => k.querySelector("b")!.textContent), ["task-flux-1", "task-flux-2"]);
  assert.match(keepers[0]!.textContent!, /\$0\.40/);
  const cards = findAll("[data-test=board-watch-card]");
  assert.deepEqual(cards.map((c) => c.querySelector("a")!.getAttribute("href")), ["/cards/4", "/cards/7"]);
  assert.match(cards[0]!.textContent!, /Le tableau[\s\S]*build[\s\S]*essai 1\/2[\s\S]*signalée 19\/11 15:52/);   // the reader's zone: the test script pins Europe/Paris, so 14:52Z reads 15:52
  assert.match(cards[1]!.textContent!, /essai 2\/2[\s\S]*le Directeur est interrogé/);
  assert.match(keepers[1]!.textContent!, /ne garde aucune carte/);
  assert.match(find("[data-test=board-watch-unsaid]")!.textContent!, /1 carte arrêtée, pas encore signalée/);
});

test("a click on a keeper opens its panel, by its name", async () => {
  const { find, emitted } = await mount(Stewards, props({ watch: watching() }));
  (find("[data-test=board-watch-keeper] button") as HTMLElement).click();
  assert.deepEqual(emitted.open, [["watch", "task-flux-1"]]);
});

test("with no keeper, the guard says once that no card is stopped, and lists no row", async () => {
  const { find, findAll } = await mount(Stewards, props({ watch: { ...watching(), keepers: [], stopped: 0, unsaid: [] } }));
  assert.equal(findAll("[data-test=board-watch-keeper]").length, 0);
  assert.equal(text(find, "[data-test=board-watch-none]"), "Aucune carte n'est arrêtée.");
});

test("a board that has not read its watch shows no list of kept cards", async () => {
  const { find } = await mount(Stewards, props());
  assert.equal(find("[data-test=board-watch]"), null);
});

test("a row per watched state, in the order of the states: its label, its agent's face and state, the cards in its charge; a click opens its steward", async () => {
  const stewards = [entry("watch"), entry("stage:c", { post: post("lead"), in_charge: 1 }), entry("stage:a", { post: post("lead"), status: "running" })];
  const { find, findAll, emitted } = await mount(Stewards, props({ stewards, recruits: [recruit("lead")], atWork: ["lead"] }));
  const rows = findAll("[data-test=board-veille-states] button");
  assert.deepEqual(rows.map((r) => r.getAttribute("data-test")), ["board-veille-state-a", "board-veille-state-c"]);
  assert.equal(text(find, "[data-test=board-veille-state-a] .veille__text"), "A LEAD · au travail · 2 en charge");
  assert.ok(find("[data-test=board-veille-state-a] .persona__face"));
  assert.equal(find("[data-test=board-veille-state-a] [data-status]")!.getAttribute("data-status"), "running");
  (rows[1] as HTMLElement).click();
  assert.deepEqual(emitted.open, [["stage:c"]]);
});

test("a watched state whose agent is no recruit says its name, and no state while the board cannot say one", async () => {
  const { find } = await mount(Stewards, props({ stewards: [entry("stage:a", { post: post("lander") })], recruits: [] }));
  assert.equal(text(find, "[data-test=board-veille-state-a] .veille__text"), "A lander · 2 en charge");
  assert.equal(find("[data-test=board-veille-state-a] .persona__face"), null);
});

test("with no state watched, it says « Aucun état veillé sur 7 »", async () => {
  const { find } = await mount(Stewards, props({ states: states("a", "b", "c", "d", "e", "f", "g") }));
  assert.equal(text(find, "[data-test=board-veille-none]"), "Aucun état veillé sur 7.");
});

test("a board without a [watch] but with a steward offers to ask for a guard, and no task steward", async () => {
  const { find, emitted } = await mount(Stewards, props({ board: board({ watch: null }), stewards: [] }));
  assert.equal(find("[data-test=board-stewards-task]"), null);
  assert.match(text(find, "[data-test=board-stewards-ghost]"), /Pas de task steward Demander une garde au steward/);
  (find("[data-test=board-stewards-ghost]") as HTMLElement).click();
  assert.equal(emitted.ghost!.length, 1);
});

test("a board with a [watch] offers no guard to ask for, and a board without a steward neither", async () => {
  const { find, set } = await mount(Stewards, props());
  assert.equal(find("[data-test=board-stewards-ghost]"), null);
  await set({ board: board({ steward: null, watch: null }), stewards: [] });
  assert.equal(find("[data-test=board-stewards-ghost]"), null);
});

test("the routines are in it, and Lancer and Couper are asked through it, busy and failure reaching them", async () => {
  const { find, set, emitted } = await mount(Stewards, props({ routines: [routine()] }));
  (find("[data-test=board-routine-hygiene] [data-test=board-routine-run]") as HTMLElement).click();
  (find("[data-test=board-routine-hygiene] [data-test=board-routine-switch]") as HTMLElement).click();
  assert.deepEqual(emitted.run, [["hygiene"]]);
  assert.deepEqual(emitted.switch, [["hygiene", false]]);
  await set({ busy: true, failure: "Déjà une carte" });
  assert.ok((find("[data-test=board-routine-run]") as HTMLButtonElement).disabled);
  assert.equal(text(find, "[data-test=board-routine-error]"), "Déjà une carte");
});

test("without a routine, no routines section", async () => {
  const { find } = await mount(Stewards, props());
  assert.equal(find("[data-test=board-veille-routines]"), null);
});

test("on a definition that does not read, there is no Veille at all", async () => {
  const { find } = await mount(Stewards, props({ board: board({ problem: "boom" }), stewards: [], routines: [routine()] }));
  assert.equal(find(fold), null);
});
