import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardStewardState } from "../../utils/boardStewards.ts";
import type { BoardRoutine } from "../../utils/boards.ts";
import StewardsPanel from "./StewardsPanel.vue";

const NOW = Date.parse("2026-11-19T10:00:00Z");
const holder = (agent: string, share = 100) => ({ agent, agent_name: agent, weight: 1, share });
const seat = (name: string, status = "idle") => ({ id: 1, name, owner: "x", current: { id: `id-${name}`, name, status, archived: false, pending: 0 } }) as unknown as BoardStewardState["agents"][number];
const card = (n: number, told: boolean, more = {}) => ({ card: n, title: `Carte ${n}`, since: "2026-11-19T09:36:00Z", at: "2026-11-19T09:51:00Z", told, kept_by: "", ...more });
const task = (more: Partial<BoardStewardState> = {}) => ({
  id: "watch", kind: "task", state: "", post: { function: "board-steward", agents: [holder("board-steward")] }, brief: "Tu es le task steward.", after: 0, archiving: false, stalled: 15, pool: 5,
  agents: [seat("task-flux-1", "running")], status: "running", in_charge: 1, cards: [card(53, true, { kept_by: "task-flux-1" }), card(57, false), card(55, false)], next_card: 57, next_at: "2026-11-19T10:04:00Z", ...more,
}) as unknown as BoardStewardState;
const stage = (more: Partial<BoardStewardState> = {}) => task({ id: "stage:landing", kind: "stage", state: "landing", stalled: 0, pool: 0, post: { function: "lander", agents: [holder("lander")] }, agents: [], status: "unborn", in_charge: 0, cards: [], next_card: 0, next_at: "", ...more });
const routine = () => ({ routine: { id: "hygiene", label: "Hygiène d'architecture", every: 360, title: "T", type: "", brief: "Relis l'architecture.", quota: "", places: 0 }, on: true, card: 51, last_at: "2026-11-19T04:12:00Z", next_at: "2026-11-19T10:12:00Z", held: "waiting", why: "" }) as unknown as BoardRoutine;
const base = { open: true, board: { id: "flux", name: "Flux" }, entry: task(), routine: undefined, stateLabel: "", tab: "overview", highlight: 0, now: NOW, busy: false, failure: "" };
const flat = (el: Element): string => { const out: string[] = []; const walk = (n: Node) => { if (n.nodeType === 3) out.push(n.textContent!.trim()); else n.childNodes.forEach(walk); }; walk(el); return out.filter(Boolean).join(" "); };
const text = (find: (s: string) => Element | null, s: string) => flat(find(s)!);

test("a task steward's panel gives its context and title, its status, what it does, its holders", async () => {
  const { find } = await mount(StewardsPanel, base);
  assert.equal(find("[data-slideover]")!.getAttribute("data-slideover"), "Task Steward");
  assert.equal(find("[data-description]")!.textContent, "Board Flux · gardien de cartes");
  assert.equal(find("[data-test=stewards-status]")!.getAttribute("data-status"), "running");
  assert.match(text(find, "[data-test=stewards-does]"), /^Prévenu de chaque carte arrêtée sans un mot depuis plus de 15 min/);
  assert.match(text(find, "[data-test=stewards-holders]"), /board-steward 100 %/);
});

test("a stage steward's panel names its state and its context, and says what it does at its entry or after its delay", async () => {
  const { find, set } = await mount(StewardsPanel, { ...base, entry: stage(), stateLabel: "Atterrissage" });
  assert.equal(find("[data-slideover]")!.getAttribute("data-slideover"), "Stage Steward · Atterrissage");
  assert.equal(find("[data-description]")!.textContent, "État « Atterrissage » · maître d'étape");
  assert.match(text(find, "[data-test=stewards-does]"), /^Prévenu de chaque carte qui entre en Atterrissage, à son entrée/);
  await set({ entry: stage({ after: 240 }) });
  assert.match(text(find, "[data-test=stewards-does]"), /une fois qu'elle y est restée 4 h/);
  await set({ entry: stage({ archiving: true }) });
  assert.match(text(find, "[data-test=stewards-does]"), /^Archiviste/);
  assert.equal(find("[data-slideover]")!.getAttribute("data-slideover"), "Archiviste · Atterrissage");
});

test("a steward at work leads to its live session; one not yet born says its first card will make it born", async () => {
  const { find, set } = await mount(StewardsPanel, base);
  assert.equal(find("[data-test=stewards-banner]")!.getAttribute("data-kind"), "running");
  assert.equal(find("[data-test=stewards-banner] a")!.getAttribute("href"), "/observability/sessions/id-task-flux-1");
  await set({ entry: stage() });
  assert.equal(find("[data-test=stewards-banner]")!.getAttribute("data-kind"), "unborn");
  assert.match(text(find, "[data-test=stewards-banner]"), /la première carte qui lui sera dite le fera naître/);
  await set({ entry: task({ status: "idle", agents: [seat("task-flux-1")] }) });
  assert.equal(find("[data-test=stewards-banner]"), null);
});

test("the tabs are the overview, the cards, the sessions and the brief, and a click on one asks for it", async () => {
  const { find, findAll, emitted } = await mount(StewardsPanel, base);
  assert.deepEqual(findAll("[data-test=stewards-tabs] button").map((b) => flat(b)), ["Aperçu", "Cartes 3", "Sessions 1", "Brief"]);
  assert.equal(find("[data-test=stewards-tabs] [aria-pressed=true]")!.textContent, "Aperçu");
  (findAll("[data-test=stewards-tabs] button")[1] as HTMLElement).click();
  assert.deepEqual(emitted.tab, [["cards"]]);
});

test("the overview gives the trigger, the threshold and the pool, the status, the next card and the cards in charge", async () => {
  const { find } = await mount(StewardsPanel, base);
  const t = text(find, "[data-test=stewards-overview]");
  assert.match(t, /Déclencheur Une carte arrêtée/);
  assert.match(t, /Seuil · pool 15 min · 5 cartes/);
  assert.match(t, /Statut en cours/);
  assert.match(t, /Prochaine échéance n° 57 dans 4 min/);
  assert.match(t, /En charge 1/);
});

test("a stage steward's overview says its state and, with no known next card, « à la prochaine entrée »", async () => {
  const { find } = await mount(StewardsPanel, { ...base, entry: stage(), stateLabel: "Atterrissage" });
  const t = text(find, "[data-test=stewards-overview]");
  assert.match(t, /Déclencheur Entrée dans l'état/);
  assert.match(t, /État Atterrissage/);
  assert.match(t, /Prochaine échéance à la prochaine entrée/);
});

test("the cards are two groups, told and to tell, in the order received, the next one marked, each card leading to its page", async () => {
  const { find, findAll } = await mount(StewardsPanel, { ...base, tab: "cards" });
  const told = findAll("[data-test=stewards-told] li").map((li) => flat(li));
  const due = findAll("[data-test=stewards-due] li").map((li) => flat(li));
  assert.equal(told.length, 1);
  assert.match(told[0]!, /n° 53 Carte 53 arrêtée depuis 24 min · gardée par task-flux-1 dite/);
  assert.equal(due.length, 2);
  assert.match(due[0]!, /n° 57/);
  assert.match(due[1]!, /n° 55/);
  assert.match(due[0]!, /pas encore dite/);
  assert.equal(findAll("[data-test=stewards-told] li, [data-test=stewards-due] li").filter((li) => li.getAttribute("data-next")).length, 1);
  assert.equal(find("[data-test=stewards-due] li[data-next]")!.textContent!.includes("n° 57"), true);
  assert.equal(find("[data-test=stewards-told] a")!.getAttribute("href"), "/boards/flux/cards/53");
});

test("a stage steward's cards say « dans l'état depuis », and the card to light is marked", async () => {
  const { find } = await mount(StewardsPanel, { ...base, entry: stage({ cards: [card(48, true)], in_charge: 1 }), stateLabel: "Atterrissage", tab: "cards", highlight: 48 });
  assert.match(text(find, "[data-test=stewards-told]"), /dans l'état depuis/);
  assert.equal(find("[data-test=stewards-told] li")!.getAttribute("data-lit"), "true");
});

test("the sessions are a line per assignment: its name, its current session by its id, its status", async () => {
  const { find, findAll } = await mount(StewardsPanel, { ...base, entry: task({ agents: [seat("task-flux-2"), seat("task-flux-1", "running")] }), tab: "sessions" });
  const rows = findAll("[data-test=stewards-sessions] li");
  assert.equal(rows.length, 2);
  assert.equal(rows[0]!.querySelector("a")!.getAttribute("href"), "/observability/sessions/id-task-flux-2");
  assert.equal(rows[1]!.querySelector("a")!.getAttribute("href"), "/observability/sessions/id-task-flux-1");
  assert.match(rows[1]!.textContent!, /running/);
  assert.ok(find("[data-test=stewards-sessions]"));
});

test("the brief is the post's, and a change is asked of the steward", async () => {
  const { find, emitted } = await mount(StewardsPanel, { ...base, tab: "brief" });
  assert.equal(text(find, "[data-test=stewards-brief]"), "Tu es le task steward.");
  (find("[data-test=stewards-ask]") as HTMLElement).click();
  assert.equal(emitted.ask!.length, 1);
});

test("Converser is offered on the session of the first holder, and asks to talk; it is absent while the steward is not born", async () => {
  const { find, set, emitted } = await mount(StewardsPanel, base);
  (find("[data-test=talk-button]") as HTMLElement).click();
  assert.equal(emitted.talk!.length, 1);
  await set({ entry: stage() });
  assert.equal(find("[data-test=talk-button]"), null);
});

test("a routine opens the same panel with no tab: its presenter with its actions, then the brief of its card", async () => {
  const { find, findAll, emitted } = await mount(StewardsPanel, { ...base, entry: undefined, routine: routine() });
  assert.equal(find("[data-slideover]")!.getAttribute("data-slideover"), "Hygiène d'architecture");
  assert.equal(find("[data-test=stewards-tabs]"), null);
  assert.ok(find("[data-test=board-routine-hygiene]"));
  assert.equal(text(find, "[data-test=stewards-brief]"), "Relis l'architecture.");
  (find("[data-test=board-routine-run]") as HTMLElement).click();
  (find("[data-test=board-routine-switch]") as HTMLElement).click();
  assert.deepEqual(emitted.run, [["hygiene"]]);
  assert.deepEqual(emitted.switch, [["hygiene", false]]);
  assert.equal(findAll("[data-test=talk-button]").length, 0);
});

test("the foot offers to suspend a post, with a note, and asks for it without a confirmation", async () => {
  const { find, emitted } = await mount(StewardsPanel, base);
  const button = find("[data-test=board-stewards-switch]") as HTMLButtonElement;
  assert.equal(flat(button), "Suspendre");
  assert.match(flat(find("[data-test=board-stewards-switch-note]")!), /Suspendre vaut pour tout le poste \(tous ses task stewards\), sur cette machine ; le fichier du board ne change pas\./);
  assert.equal(find("[data-test=board-stewards-off]"), null);
  button.click();
  assert.deepEqual(emitted.switch, [["watch", false]]);
});

test("a post switched off says so in a banner (both effects), and its button resumes it", async () => {
  const { find, emitted } = await mount(StewardsPanel, { ...base, entry: task({ status: "off", off_since: "2026-11-19T09:05:00Z" } as Partial<BoardStewardState>) });
  assert.match(text(find, "[data-test=board-stewards-off]"), /^Suspendu sur cette machine depuis 09:05 : rien ne lui est dit\. Une session déjà au travail continue\. À la reprise, tout ce qui est dû part d'un coup, et de nouveaux task stewards peuvent naître, un par tranche de 5 cartes\.$/);
  assert.equal(find("[data-test=stewards-status]")!.getAttribute("data-status"), "off");
  const button = find("[data-test=board-stewards-switch]") as HTMLButtonElement;
  assert.equal(flat(button), "Reprendre");
  button.click();
  assert.deepEqual(emitted.switch, [["watch", true]]);
});

test("a stage steward's banner has no word of new task stewards; a routine has no such button", async () => {
  const { find, set } = await mount(StewardsPanel, { ...base, entry: stage({ status: "off", off_since: "2026-11-19T09:05:00Z" } as Partial<BoardStewardState>), stateLabel: "Atterrissage" });
  assert.doesNotMatch(text(find, "[data-test=board-stewards-off]"), /task stewards/);
  await set({ entry: undefined, routine: routine() });
  assert.equal(find("[data-test=board-stewards-switch]"), null);
});
