import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import type { CardDetail } from "../../utils/cards.ts";
import RailSummary from "./RailSummary.vue";

const NOW = Date.parse("2026-11-14T12:00:00Z");
const stage = (id: string, from: number, ...status: string[]) => ({ stage: id, label: "", status: "current", seconds: 0, result: false, decisions: [], pieces: [], steps: status.map((s, i) => ({ state: `s${from + i}`, label: `Étape ${from + i}`, status: s, visits: [], seconds: 0 })) });
const detail = (word: string, more: Partial<CardDetail> = {}): CardDetail => ({
  card: { id: 1, archived_at: null, state: "build" },
  activity: { word, since: "2026-11-14T11:00:00Z", progress: "", cost_usd: 1.5, jobs: [], waits_for: "", waits_on: [] },
  for_reader: true, awaited: [], waiting: [], course: [stage("a", 0, "visited", "current"), stage("b", 2, "never")], groups: [],
  ...more,
}) as unknown as CardDetail;
const on = (verb: string, more: object) => ({ verb, label: "", n: 0, place: 0, why: "", verdict: "", agent: "", agent_name: "", session: "", ...more });

test("a card that waits for another Director says their name, without a call, and offers to open what waits", async () => {
  const card = { id: 1, archived_at: null, state: "build", director: "theo", director_name: "Théo Marchand" } as never;
  const groups = [{ label: "", types: [{ type: "framing", label: "Le cadrage", form: "file", count: 1, versions: [], open: 0 }] }] as never;
  const { find } = await mount(RailSummary, { detail: detail("awaits", { for_reader: false, card, groups, awaited: [{ id: "x", label: "Validation", deposits: [{ type: "framing" }] }] as never }), links: {}, clock: () => NOW });
  assert.match(find("[data-test=rail-activity]")!.textContent!, /^\s*Attend Théo Marchand\s*depuis 1 h$/);
  assert.equal(find("[data-test=rail-summary]")!.getAttribute("data-word"), "theirs");
  assert.equal(find("[data-test=rail-action]")!.textContent!.trim(), "Ouvrir");
});

test("it says what the card does and since when, where it is on its course, and what it cost", async () => {
  const { find, findAll } = await mount(RailSummary, { detail: detail("running"), links: {}, clock: () => NOW });
  assert.match(find("[data-test=rail-activity]")!.textContent!, /En cours\s*depuis 1 h/);
  assert.match(find("[data-test=rail-course]")!.textContent!, /Étape 1\s*étape 2\/3/);
  assert.deepEqual(findAll(".rail-steps i").map((i) => i.getAttribute("data-status")), ["visited", "current", "never"]);
  assert.equal(find("[data-test=rail-total]")!.textContent, "1,50\u00a0$US");
  assert.equal(find("[data-test=rail-action]"), null);
});

test("a card that makes an agent learn says which, and its name leads to the agent's page; any other says nothing", async () => {
  const learns = detail("running", { card: { id: 1, archived_at: null, state: "build", learns: "e3vfdd", learns_name: "Bach" } as never });
  const { find } = await mount(RailSummary, { detail: learns, links: {}, clock: () => NOW });
  assert.match(find("[data-test=card-learns]")!.textContent!, /Fait apprendre\s*Bach/);
  assert.match(find("[data-test=card-learns] a")!.getAttribute("href")!, /\/e3vfdd$/);
  const plain = await mount(RailSummary, { detail: detail("running", { card: { id: 1, archived_at: null, state: "build", learns: "", learns_name: "" } as never }), links: {}, clock: () => NOW });
  assert.equal(plain.find("[data-test=card-learns]"), null);
  assert.equal(plain.find("[data-test=card-asked-from]"), null);
  const asked = await mount(RailSummary, { detail: detail("running", { card: { id: 1, archived_at: null, state: "build", asked_from: "board:garden", asked_from_name: "Potager" } as never }), links: {}, clock: () => NOW });
  assert.match(asked.find("[data-test=card-asked-from]")!.textContent!, /Demandée depuis\s*Potager/);
  const own = await mount(RailSummary, { detail: detail("running", { card: { id: 1, archived_at: null, state: "build", asked_from: "instance", asked_from_name: "instance" } as never }), links: {}, clock: () => NOW });
  assert.match(own.find("[data-test=card-asked-from]")!.textContent!, /Demandée depuis l'instance/);
});

test("what it awaits is said, and its gesture opens the tab where it is decided and unfolds the verdict band", async () => {
  const awaits = detail("awaits", { awaited: [{ label: "Verdict de cadrage", deposits: [{ type: "framing" }] }] as never, groups: [{ label: "", types: [{ type: "framing", label: "Le cadrage", form: "file", count: 1, open: 0, versions: [] }] }] as never });
  const { find, emitted } = await mount(RailSummary, { detail: awaits, links: {}, clock: () => NOW });
  assert.match(find("[data-test=rail-sub]")!.textContent!, /attend : Verdict de cadrage/);
  (find("[data-test=rail-action]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.open, [["framing"]]);
  assert.deepEqual(emitted.decide, [[]]);
});

test("answering is no decision: its gesture opens the tab and leaves the verdict band alone", async () => {
  const asks = detail("asks", { groups: [{ label: "", types: [{ type: "questions", label: "Questions", form: "questionnaire", count: 1, open: 1, versions: [{ n: 1, deposits: [{ id: 3, type: "questions", questions: [{ id: "q", asked: true, answer: null }] }] }] }] }] as never });
  const { find, emitted } = await mount(RailSummary, { detail: asks, links: {}, clock: () => NOW });
  (find("[data-test=rail-action]") as HTMLButtonElement | null)?.click();
  assert.equal(emitted.decide, undefined);
});

test("an open pull request is opened in another tab, with its link, not by the console", async () => {
  const groups = [{ label: "", types: [{ type: "pr", label: "La PR", form: "link", count: 1, versions: [{ n: 1, deposits: [{ id: 7, name: "pr", url: "https://x/pull/7" }] }] }] }] as never;
  const { find } = await mount(RailSummary, { detail: detail("running", { groups }), links: { 7: { id: 7, kind: "pull", state: "open", title: "" } }, clock: () => NOW });
  const a = find("[data-test=rail-action]")!;
  assert.equal(a.getAttribute("href"), "https://x/pull/7");
  assert.match(a.textContent!, /Ouvrir la PR/);
});

test("its last progress is said when nothing is awaited; a card with no course says no step", async () => {
  const { find } = await mount(RailSummary, { detail: detail("running", { activity: { word: "running", since: "", progress: "Plan validé.", cost_usd: 0, jobs: [], waits_for: "", waits_on: [] } as never, course: [] }), links: {}, clock: () => NOW });
  assert.equal(find("[data-test=rail-sub]")!.textContent, "Plan validé.");
  assert.equal(find("[data-test=rail-course]"), null);
});

test("a card whose handler was stopped for a missing tool says why, in place of its last progress", async () => {
  const stopped = detail("failed", { activity: { word: "failed", since: "", progress: "Plan validé.", cost_usd: 0, jobs: [], waits_for: "", waits_on: [], failure: "outils manquants : Bash" } as never });
  const { find } = await mount(RailSummary, { detail: stopped, links: {}, clock: () => NOW });
  assert.match(find("[data-test=rail-activity]")!.textContent!, /En échec/);
  assert.equal(find("[data-test=rail-sub]")!.textContent, "outils manquants : Bash");
});

test("what a card waits for besides the Director is said under its title, after what it awaits", async () => {
  const { find } = await mount(RailSummary, { detail: detail("queued", { activity: { word: "queued", since: "", progress: "Plan validé.", cost_usd: 0, jobs: [], waits_for: "delegation", waits_on: [on("report", { agent_name: "Vivaldi", session: "s-9", label: "Relire" })] } as never, course: [] }), links: {}, clock: () => NOW });
  assert.equal(find("[data-test=rail-sub]")!.textContent, "Attend le rapport de Vivaldi");
  const link = find("[data-test=rail-report]")!;
  assert.deepEqual([link.getAttribute("href"), link.getAttribute("title")], ["/observability/sessions/s-9", "Relire"]);
});

const job = (more: Record<string, unknown>) => ({ id: 1, command: "debussy test --detach", running: false, place: 0, requested_at: "2026-11-14T11:56:00Z", started_at: "", long_at: "2026-11-14T12:16:00Z", ...more });
const withJobs = (jobs: unknown[], more: Record<string, unknown> = {}) => detail("queued", { activity: { word: "queued", since: "", progress: "", cost_usd: 0, waits_for: "job", waits_on: [on("job", { n: 415, label: "x", place: 2 })], jobs, ...more } as never, course: [] });

test("the live jobs are listed in the domain's order, each a link to its panel with its place, its two durations and its command", async () => {
  const running = job({ id: 415, running: true, requested_at: "2026-11-14T11:55:00Z", started_at: "2026-11-14T11:58:00Z", command: "debussy run --detach full" });
  const queued = job({ id: 416, place: 2, command: "debussy test --fast" });
  const { find, findAll } = await mount(RailSummary, { detail: withJobs([running, queued]), links: {}, clock: () => NOW });
  const rows = findAll("[data-test=rail-job]");
  assert.deepEqual(rows.map((r) => r.getAttribute("href")), ["/observability/queue?job=415", "/observability/queue?job=416"]);
  assert.match(rows[0]!.textContent!, /Job 415\s*3 min en file · en cours 2 min/);
  assert.equal(rows[0]!.querySelector("code")!.textContent, "debussy run --detach full");
  assert.match(rows[1]!.textContent!, /Job 416\s*en file n° 2 · 4 min/);
  assert.equal(rows[1]!.querySelector("code")!.textContent, "debussy test --fast");
  assert.equal(find("[data-test=rail-sub]"), null);
});

test("a wait in line past its long_at is warn, as on the tile", async () => {
  const { findAll } = await mount(RailSummary, { detail: withJobs([job({ place: 1, long_at: "2026-11-14T11:58:00Z" }), job({ id: 2, place: 2 })]), links: {}, clock: () => NOW });
  assert.deepEqual(findAll("[data-test=rail-job]").map((r) => r.getAttribute("data-long")), ["true", null]);
});

test("a card without a live job lists none", async () => {
  const { find } = await mount(RailSummary, { detail: withJobs([], { waits_for: "", waits_on: [] }), links: {}, clock: () => NOW });
  assert.equal(find("[data-test=rail-jobs]"), null);
});

test("a handed card says in the rail that its stage steward has it, never the state's id", async () => {
  const { find } = await mount(RailSummary, { detail: detail("handed", { activity: { word: "handed", since: "", progress: "", cost_usd: 0, jobs: [], waits_for: "stage", waits_on: [on("stage", { label: "landing" })], kept_by: "stage-x" } as never, course: [] }), links: {}, clock: () => NOW });
  assert.equal(find("[data-test=rail-activity] b")!.textContent, "En charge");
  assert.equal(find("[data-test=rail-sub]")!.textContent, "Son stage steward l'a en charge");
});

test("470:C5 470:C6 a card born of a routine says which and leads to the routines of its board; a card without one says nothing", async () => {
  const born = await mount(RailSummary, { detail: detail("running", { card: { id: 1, archived_at: null, state: "build", board: "flux", routine: "hygiene" } } as never), links: {}, clock: () => NOW });
  assert.match(born.find("[data-test=card-routine]")!.textContent!, /Née de la routine\s*hygiene/);
  assert.equal(born.find("[data-test=card-routine] a")!.getAttribute("href"), "/boards/flux?rail=routines&routine=hygiene");
  const plain = await mount(RailSummary, { detail: detail("running", { card: { id: 1, archived_at: null, state: "build", board: "flux", routine: "" } } as never), links: {}, clock: () => NOW });
  assert.equal(plain.find("[data-test=card-routine]"), null);
});

test("a mother whose handler rests follows its sub-cards: how far they are, not that it stands still (UX 47)", async () => {
  const split = { parent: 1, title: "Mère", cards: [], done: 0, total: 3, waiting: 1, columns: [] };
  const said = async (more: object) => {
    const { find } = await mount(RailSummary, { detail: detail("idle", { split: { ...split, ...more } as never }), links: {}, clock: () => NOW });
    return [find("[data-test=rail-activity]")!.textContent!.trim(), find("[data-test=rail-sub]")?.textContent, find("[data-test=rail-summary]")!.getAttribute("data-word")];
  };
  assert.deepEqual(await said({}), ["Suit ses sous-cartes", "0/3 finies · 1 attend un Directeur", "follows"]);
  await inLanguage("en", async () => { assert.deepEqual(await said({ waiting: 2 }), ["Follows its sub-cards", "0/3 done · 2 wait for a Director", "follows"]); });
  assert.match((await said({ done: 3 }))[0]!, /^À l'arrêt/, "all are done: the next step is its handler's");
  assert.match((await said({ parent: 9 }))[0]!, /^À l'arrêt/, "a sub-card is not its mother");
});

test("a card that stands still says that its last run ended without the deposit it owes (UX 57)", async () => {
  const idle = (more: object = {}) => detail("idle", { handler: { runs: 2 }, activity: { word: "idle", since: "2026-11-14T11:00:00Z", progress: "", failure: "", cost_usd: 1, jobs: [], waits_for: "handler", waits_on: [on("deposit", { label: "Avant / Après" })] }, ...more } as never);
  const sub = async (d: CardDetail) => (await mount(RailSummary, { detail: d, links: {}, clock: () => NOW })).find("[data-test=rail-sub]")!.textContent;
  assert.equal(await sub(idle()), "Son dernier run a fini sans déposer « Avant / Après »");
  await inLanguage("en", async () => { assert.equal(await sub(idle()), "Its last run ended without depositing “Avant / Après”"); });
  assert.equal(await sub(idle({ handler: { runs: 0 } })), "Son handler doit déposer « Avant / Après »", "no run yet: only what it owes");
});

test("670: an armed card's rail does not repeat « born of the routine », its head says it", async () => {
  const picked = { card: 686, routine: "hygiene", routine_label: "Hygiène", why: "" };
  const { find } = await mount(RailSummary, { detail: detail("running", { card: { id: 1, archived_at: null, state: "build", board: "flux", routine: "hygiene" } as never, picked }), links: {}, clock: () => NOW });
  assert.equal(find("[data-test=card-routine]"), null);
});
