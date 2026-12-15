import { test } from "node:test";
import assert from "node:assert/strict";
import { mount as mountPanel } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import type { BoardStewardState } from "../../utils/boardStewards.ts";
import StewardsPanel from "./StewardsPanel.vue";

startEach(import.meta.url);

const NOW = Date.parse("2026-11-19T10:00:00Z");
const holder = (agent: string) => ({ agent, agent_name: agent, tunable: false });
const keeper = (name: string, status: string, more = {}) => ({ name, session: `id-${name}`, status, cost_usd: 1.5, last_said: `Mot de ${name}`, last_card: 0, cards: [], ...more });
const seat = (name: string, status = "idle", more = {}) => ({ id: 1, name, owner: "x", sessions: 2, current: { id: `id-${name}`, name, status, archived: false, pending: 0, started_at: "2026-11-19T09:36:00Z", ended_at: null }, ...more });
const card = (n: number, told: boolean, more = {}) => ({ card: n, title: `Carte ${n}`, since: "2026-11-19T09:36:00Z", at: "2026-11-19T09:51:00Z", told, kept_by: "", ...more });
const task = (more: Partial<BoardStewardState> = {}) => ({
  id: "watch", kind: "task", state: "", post: { function: "board-steward", ...holder("board-steward") }, brief: "Tu es le task steward.", after: 0, archiving: false, stalled: 15, pool: 5,
  agents: [seat("task-flux-1", "running"), seat("task-flux-2")], keepers: [keeper("task-flux-1", "running", { last_card: 57 }), keeper("task-flux-2", "idle")], status: "running", in_charge: 1, cost_usd: 4.2, held: 0, off_since: "",
  cards: [card(57, true), card(61, false)], next_card: 61, next_at: "2026-11-19T10:04:00Z", handled: [{ card: 52, title: "Pagination", at: "2026-11-19T09:05:00Z", outcome: "lifted", keeper: "task-flux-2", n: 1, since: "", to: "" }], ...more,
}) as unknown as BoardStewardState;
const stage = (more: Partial<BoardStewardState> = {}) => task({ id: "stage:landing", kind: "stage", state: "landing", stalled: 0, pool: 0, post: { function: "lander", ...holder("lander") }, agents: [], keepers: [], status: "unborn", in_charge: 0, cost_usd: 0, cards: [], next_card: 0, next_at: "", handled: [], reliefs: [], reliefs_out: 0, ...more });
const base = {
  open: true, view: "activity", board: { id: "flux", name: "Flux" }, entry: task(), states: [{ id: "staging", label: "Staging" }, { id: "landing", label: "Atterrissage" }], keeper: "",
  target: task().keepers[0], session: { id: "id-task-flux-1", name: "task-flux-1" }, live: null, clock: () => NOW, busy: false, failure: "", asking: "", relief: null, reason: "", relievedKeeper: "",
};
// The conversation of the keeper's session stays mounted behind the activity (hidden): its session is read on the fake gateway.
async function mount(...args: Parameters<typeof mountPanel>) {
  for (const id of ["id-task-flux-1", "id-task-flux-2"]) {
    gateway.on(`GET /api/sessions/${id}`, { session: { id, name: id, status: "done", owner: "" }, runs: [], messages: [] });
    gateway.on(`GET /api/sessions/${id}/trace`, { runs: [] });
  }
  const m = await mountPanel(...args);
  await settle();
  return m;
}
const text = (el: Element | null): string => { const out: string[] = []; const walk = (n: Node) => { if (n.nodeType === 3) out.push(n.textContent!.trim()); else n.childNodes.forEach(walk); }; walk(el!); return out.filter(Boolean).join(" ").replace(/ ([,.])/g, "$1"); };

test("a task steward's panel gives its context and title, who it is, its status and since when, its cost", async () => {
  const { find } = await mount(StewardsPanel, base);
  assert.equal(find("[data-slideover]")!.getAttribute("data-slideover"), "Task Steward");
  assert.equal(find("[data-description]")!.textContent, "Board Flux · task steward");
  assert.equal(text(find("[data-test=steward-who]")), "2 stewards · board-steward");
  assert.ok(find(".steward-who__id [data-test=steward-who]"), "the name sits in the identity column the stylesheet lays out");
  assert.ok(find(".steward-who__cost [data-test=steward-cost]"), "the cost sits in its own column, whose line wraps");
  assert.equal(find("[data-test=stewards-status]")!.getAttribute("data-status"), "running");
  assert.equal(text(find("[data-test=steward-since]")), "1 au travail · 1 au repos");
  assert.equal(text(find("[data-test=steward-cost]")), "$4.20");
});

test("a stage steward's panel names its state, its agent and its keeper; the archivist says what it is", async () => {
  const entry = stage({ status: "idle", agents: [seat("stage-flux-landing")] as never, keepers: [keeper("stage-flux-landing", "idle")] as never });
  const { find, set } = await mount(StewardsPanel, { ...base, entry, target: entry.keepers[0], session: null });
  assert.equal(find("[data-slideover]")!.getAttribute("data-slideover"), "Stage Steward · Atterrissage");
  assert.equal(find("[data-description]")!.textContent, "État « Atterrissage » · maître d'étape");
  assert.equal(text(find("[data-test=steward-who]")), "lander");
  assert.match(text(find("[data-test=steward-since]")), /^depuis /);
  await set({ entry: { ...entry, archiving: true } });
  assert.equal(find("[data-slideover]")!.getAttribute("data-slideover"), "Archiviste · Atterrissage");
});

test("the panel is read from top to bottom with no tab: Maintenant, the keepers, the queue, the rule", async () => {
  const { find, findAll } = await mount(StewardsPanel, base);
  assert.deepEqual(findAll(".steward-label").map(text).filter((t) => ["Maintenant · task-flux-1", "Stewards", "Sa file", "Sa règle"].includes(t)), ["Maintenant · task-flux-1", "Stewards", "Sa file", "Sa règle"]);
  assert.equal(find("[data-test=stewards-tabs]"), null);
  assert.equal(find("[data-test=steward-now]")!.getAttribute("data-status"), "running");
  assert.equal(findAll("[data-test=steward-keepers] li").length, 2);
  assert.equal(findAll("[data-test=steward-upcoming] li").length, 1);
  assert.equal(find("[data-test=steward-rule]")!.hasAttribute("open"), false);
});

test("the card at work is the keeper shown's, its title read from what the steward knows", async () => {
  const { find } = await mount(StewardsPanel, base);
  assert.match(text(find("[data-test=steward-now-card]")), /n° 57 Carte 57/);
});

test("the keepers of a stage steward are not listed, and a task steward with none says nothing of them", async () => {
  const entry = stage({ status: "idle", keepers: [keeper("stage-1", "idle")] as never });
  const { find, set } = await mount(StewardsPanel, { ...base, entry, target: entry.keepers[0] });
  assert.equal(find("[data-test=steward-keepers]"), null);
  await set({ entry: task({ keepers: [], status: "unborn" }), target: undefined, session: null });
  assert.equal(find("[data-test=steward-keepers]"), null);
});

test("choosing a keeper, or letting the filter go, is asked; the queue shows only the chosen keeper's", async () => {
  const { find, findAll, emitted, set } = await mount(StewardsPanel, base);
  (find("[data-test=steward-keeper-task-flux-2]") as HTMLElement).click();
  assert.deepEqual(emitted.choose, [["task-flux-2"]]);
  await set({ keeper: "task-flux-2", target: task().keepers[1], session: { id: "id-task-flux-2", name: "task-flux-2" } });
  assert.deepEqual(findAll("[data-test=steward-handled] li").map((li) => text(li).slice(0, 12)), ["n° 52 Pagina"]);
  assert.equal(findAll("[data-test=steward-upcoming] a").length, 0);
  (find("[data-test=steward-unfilter]") as HTMLElement).click();
  assert.deepEqual(emitted.choose![1], ["task-flux-2"]);   // the page's toggle lets it go
});

test("a stage steward's panel queue has no Traitées group", async () => {
  const entry = stage({ status: "idle", keepers: [keeper("stage-1", "idle")] as never });
  const { find } = await mount(StewardsPanel, { ...base, entry, target: entry.keepers[0] });
  assert.equal(find("[data-test=steward-handled]"), null);
  assert.ok(find("[data-test=steward-handled-note]"));
});

test("the switch turns the panel into the conversation, and back; the rule and the queue give way to the chat", async () => {
  const { find, findAll, emitted, set } = await mount(StewardsPanel, base);
  assert.deepEqual(findAll("[data-test=steward-view] button").map(text), ["Activité", "Conversation"]);
  assert.equal(find("[data-test=steward-view] [aria-pressed=true]")!.textContent, "Activité");
  (findAll("[data-test=steward-view] button")[1] as HTMLElement).click();
  assert.deepEqual(emitted["update:view"], [["talk"]]);
  await set({ view: "talk" });
  assert.ok(find("[data-test=steward-talk]"));
  assert.equal(find("[data-test=steward-line]"), null);
  assert.equal(find("[data-test=board-stewards-switch]"), null);
  assert.equal(find("[data-slideover]")!.getAttribute("data-slideover"), "Task Steward");   // the same panel: nothing opens over it
});

test("a message being written says so on the switch whichever view is shown, and Conversation is out of reach with nobody to talk to", async () => {
  const { find, findAll, set } = await mount(StewardsPanel, base);
  assert.equal(text(findAll("[data-test=steward-view] button")[1]!), "Conversation");
  const area = find("[data-test=steward-talk-composer]") as HTMLTextAreaElement;
  area.value = "Où en es-tu ?";
  area.dispatchEvent(new Event("input"));
  await settle();
  assert.match(text(findAll("[data-test=steward-view] button")[1]!), /message en cours/);
  await set({ view: "talk" });
  assert.equal(text(findAll("[data-test=steward-view] button")[1]!), "Conversation");
  await set({ view: "activity", entry: stage(), target: undefined, session: null });
  assert.equal((findAll("[data-test=steward-view] button")[1] as HTMLButtonElement).disabled, true);
});

test("the conversation is read behind the activity, and shown on the switch", async () => {
  const { find, set } = await mount(StewardsPanel, base);
  assert.equal(gateway.to("GET /api/sessions/id-task-flux-1").length, 1);
  assert.equal((find("[data-test=steward-talk]") as HTMLElement).style.display, "none");
  await set({ view: "talk" });
  assert.notEqual((find("[data-test=steward-talk]") as HTMLElement).style.display, "none");
});

test("a change of rule is asked of the Board Steward", async () => {
  const { find, emitted } = await mount(StewardsPanel, base);
  (find("[data-test=stewards-ask]") as HTMLElement).click();
  assert.equal(emitted.ask!.length, 1);
});

test("Converser is offered at the foot on the keeper shown, and switches to the conversation; it is absent while the steward is not born", async () => {
  const { find, set, emitted } = await mount(StewardsPanel, base);
  (find("[data-test=talk-button]") as HTMLElement).click();
  assert.deepEqual(emitted["update:view"], [["talk"]]);
  await set({ entry: stage(), target: undefined, session: null });
  assert.equal(find("[data-test=talk-button]"), null);
});

test("the menu ⋯ is in the header: it relieves, suspends and asks for a rule, the panel emitting what the page confirms", async () => {
  const { find, emitted } = await mount(StewardsPanel, { ...base, target: task().keepers[1] });
  assert.ok(find("[data-slideover] [data-test=steward-menu-items]"));
  (find("[data-test=steward-menu-relieve]") as HTMLElement).click();
  (find("[data-test=steward-menu-suspend]") as HTMLElement).click();
  (find("[data-test=steward-menu-ask]") as HTMLElement).click();
  assert.deepEqual(emitted.confirming, [["relieve"], ["suspend"]]);
  assert.equal(emitted.ask!.length, 1);
});

test("the menu refuses the relief of a keeper at work with its words, and nothing is asked", async () => {
  const { find, emitted } = await mount(StewardsPanel, base);   // the target is task-flux-1, at work
  assert.match(text(find("[data-test=steward-menu-refusal]")), /^Refusé pendant qu'il travaille/);
  (find("[data-test=steward-menu-relieve]") as HTMLElement).click();
  assert.equal(emitted.confirming, undefined);
});

test("the foot keeps no switch: suspending is in the menu, confirmed", async () => {
  const { find, emitted } = await mount(StewardsPanel, base);
  assert.equal(find("[data-test=board-stewards-switch]"), null);
  assert.equal(find("[data-test=steward-confirm]"), null);
  (find("[data-test=steward-menu-suspend]") as HTMLElement).click();
  assert.deepEqual(emitted.confirming, [["suspend"]]);
});

test("a confirmation open asks nothing until it is confirmed: suspending then emits the switch of the post, resuming its contrary", async () => {
  const { find, set, emitted } = await mount(StewardsPanel, { ...base, asking: "suspend" });
  assert.match(text(find("[data-test=steward-confirm-says]")), /rien ne lui est dit/i);
  find("[data-test=steward-confirm]")!.dispatchEvent(new Event("submit"));
  assert.deepEqual(emitted.switch, [["watch", false]]);
  await set({ entry: task({ status: "off", off_since: "2026-11-19T09:05:00Z", held: 2 } as Partial<BoardStewardState>), asking: "resume" });
  find("[data-test=steward-confirm]")!.dispatchEvent(new Event("submit"));
  assert.deepEqual(emitted.switch, [["watch", false], ["watch", true]]);
});

test("a relief confirmed emits the relief, and the reason is what the page holds", async () => {
  const { find, emitted } = await mount(StewardsPanel, { ...base, asking: "relieve", reason: "tourne en rond" });
  find("[data-test=steward-confirm]")!.dispatchEvent(new Event("submit"));
  assert.equal(emitted.relieve!.length, 1);
  (find("[data-test=steward-confirm-cancel]") as HTMLElement).click();
  assert.equal(emitted.dismiss!.length, 1);
});

test("a post switched off says so in « Maintenant » with the notices it holds, and the menu and « Maintenant » offer to resume it", async () => {
  const entry = task({ status: "off", off_since: "2026-11-19T09:05:00Z", held: 2 } as Partial<BoardStewardState>);
  const { find, emitted } = await mount(StewardsPanel, { ...base, entry });
  assert.equal(find("[data-test=stewards-status]")!.getAttribute("data-status"), "off");
  assert.equal(text(find("[data-test=steward-since]")), "depuis 09:05 · sur cette machine");
  assert.match(text(find("[data-test=steward-now-held]")), /2 avis retenus/);
  assert.match(text(find("[data-test=steward-upcoming]")), /retenu/);
  assert.match(text(find("[data-test=steward-menu-resume]")), /Reprendre… 2 avis retenus partiront d'un coup/);
  (find("[data-test=steward-now-resume]") as HTMLElement).click();
  (find("[data-test=steward-menu-resume]") as HTMLElement).click();
  assert.deepEqual(emitted.confirming, [["resume"], ["resume"]]);
});

test("a failure of the switch is shown at the foot", async () => {
  const { find } = await mount(StewardsPanel, { ...base, failure: "Refusé." });
  assert.equal(text(find("[role=alert]")), "Refusé.");
});

test("a post is named by its agent's name, never by its raw id", async () => {
  const entry = task({ post: { function: "board-steward", agent: "nch03g", agent_name: "Watcher" } as never });
  const { find } = await mount(StewardsPanel, { ...base, entry });
  assert.equal(text(find("[data-test=steward-who]")), "2 stewards · Watcher");
});

test("a stage steward's panel has the Relèves section between Maintenant and the queue; the guard's has none", async () => {
  const entry = stage({ reliefs: [{ assignment: "assignment:1", n: 1, born_at: "2026-11-19T09:00:00Z", ended_at: "", live: true, cards: [] }] as never });
  const { find } = await mount(StewardsPanel, { ...base, entry, target: undefined, session: null });
  const sections = [...document.querySelectorAll(".steward-sec, [data-test=steward-line]")].map((e) => e.getAttribute("data-test") ?? e.className);
  assert.ok(find("[data-test=steward-reliefs]"));
  assert.equal(find("[data-test=steward-reliefs] [data-test=relief]") !== null, true, sections.join());
  const guard = await mount(StewardsPanel, base);
  assert.equal(guard.find("[data-test=steward-reliefs]"), null);
});

test("« Maintenant » draws the run the Session layer's region reads for the keeper at work, its duration and its last step", async () => {
  gateway.on("GET /api/sessions/id-run", { session: { id: "id-run", name: "task-flux-1", status: "running", owner: "", failure: "" }, runs: [{ id: 1, started_at: "2026-11-19T09:57:20Z", result: "" }], messages: [], steps: [{ kind: "Read", text: "src/export.py" }] });
  const { find } = await mount(StewardsPanel, { ...base, live: { session: "id-run", signature: "id-run:running:" } });
  assert.equal(text(find("[data-test=steward-now-run]")), "run 2 min 40 s");
  assert.match(text(find("[data-test=steward-now-step]")), /Read src\/export\.py/);
});

test("a task steward with several keepers keeps its keeper selector when the chosen one has no session yet, and says there is nobody to read", async () => {
  const { find, findAll } = await mount(StewardsPanel, { ...base, view: "talk", session: null });
  assert.deepEqual(findAll("[data-test=steward-talk-to] button").map((b) => text(b)), ["task-flux-1", "task-flux-2"]);
  assert.ok(find("[data-test=steward-talk] .steward-talk__start"));
});

test("510:C2 a steward's face is its persona's: the image when it has one, its initial when it has none", async () => {
  const entry = stage({ status: "idle", agents: [seat("stage-flux-landing")] as never, keepers: [keeper("stage-flux-landing", "idle")] as never });
  const { find, set } = await mount(StewardsPanel, { ...base, entry, target: entry.keepers[0], session: null, face: { id: "lander", name: "Élodie", has_face: true } });
  assert.equal(find(".steward-face img")!.getAttribute("src"), "/api/agents/lander/face");
  await set({ face: { id: "lander", name: "Élodie", has_face: false } });
  assert.equal(find(".steward-face img"), null);
  assert.equal(text(find(".steward-face .persona__initial")), "É");
  await set({ face: undefined });
  assert.equal(find(".steward-face img"), null, "an agent not known is never the provider's logo");
  assert.equal(text(find(".steward-face .persona__initial")), "L");
  assert.equal(find(".steward-face .persona__face")!.getAttribute("data-status"), "idle");
});

test("510:C2 the panel counts a task's keepers on its face, 9+ past nine, nothing for one or none", async () => {
  const many = (n: number) => task({ keepers: Array.from({ length: n }, (_, i) => keeper(`task-flux-${i}`, "idle")) as never });
  const { find, set } = await mount(StewardsPanel, { ...base, entry: many(3) });
  assert.equal(text(find(".steward-count")), "3");
  await set({ entry: many(12) });
  assert.equal(text(find(".steward-count")), "9+");
  await set({ entry: many(1) });
  assert.equal(find(".steward-count"), null);
  await set({ entry: many(0) });
  assert.equal(find(".steward-count"), null);
});

test("510:C2 the title still reads the state's label from the states it is given", async () => {
  const { find } = await mount(StewardsPanel, { ...base, entry: stage({ status: "idle" }) });
  assert.equal(find("[data-slideover]")!.getAttribute("data-slideover"), "Stage Steward · Atterrissage");
});
