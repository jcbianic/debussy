import { test } from "node:test";
import assert from "node:assert/strict";
import { boardStewardDoes, boardStewardFor, boardStewardNext, boardMinutesText, boardOffText, boardClock, boardKeeperShown, boardKeeperStatus, boardSessionsText, boardSinceText, boardIssue, boardQueue, boardRunOf, boardReliefRefusal, boardKeptText, boardHeldCards, boardDueSoon, boardReliefMark, boardReliefChipTitle, boardReliefSpan, type BoardStewardState } from "./boardStewards.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const steward = (more: Partial<BoardStewardState> = {}): BoardStewardState => ({
  id: "watch", kind: "task", state: "", post: { function: "board-steward", agents: [] }, brief: "", after: 0, archiving: false, stalled: 15, pool: 5,
  agents: [], status: "idle", in_charge: 0, cards: [], next_card: 0, next_at: "", ...more,
} as unknown as BoardStewardState);
const NOW = Date.parse("2026-11-19T10:00:00Z");

test("a duration is said in minutes under an hour, then in hours and minutes", () => {
  assert.deepEqual([5, 60, 90, 240].map((m) => boardMinutesText(m, FR_TONGUE)), ["5 min", "1 h", "1 h 30", "4 h"]);
});

test("an entry is found by its key, the post of a state being « stage:<state> »", () => {
  const all = [steward(), steward({ id: "stage:landing", kind: "stage", state: "landing" })];
  assert.equal(boardStewardFor(all, "landing")?.id, "stage:landing");
  assert.equal(boardStewardFor(all, "build"), undefined);
  assert.equal(boardStewardFor(undefined, "landing"), undefined);
});

test("what a task steward does is turned from its threshold and its pool, without a word from the core", () => {
  assert.equal(boardStewardDoes(steward(), "", FR_TONGUE), "Prévenu de chaque carte arrêtée sans un mot depuis plus de 15 min ; il demande à son handler de dire pourquoi. 5 cartes au plus par agent.");
  assert.match(boardStewardDoes(steward({ pool: 1 }), "", FR_TONGUE), /1 carte au plus par agent/);
});

test("what a stage steward does is turned from its state, and from its delay when it has one", () => {
  const stage = steward({ id: "stage:landing", kind: "stage", state: "landing", stalled: 0, pool: 0 });
  assert.equal(boardStewardDoes(stage, "Atterrissage", FR_TONGUE), "Prévenu de chaque carte qui entre en Atterrissage, à son entrée, une fois par entrée.");
  assert.equal(boardStewardDoes({ ...stage, after: 240 }, "Construction", FR_TONGUE), "Prévenu de chaque carte qui entre en Construction, une fois qu'elle y est restée 4 h, une fois par entrée.");
});

test("the archivist says what it is for, at the final state it serves", () => {
  const archivist = steward({ id: "stage:delivered", kind: "stage", state: "delivered", archiving: true });
  assert.match(boardStewardDoes(archivist, "Livrée", FR_TONGUE), /^Archiviste : prévenu de chaque carte qui atteint l'état de fin Livrée/);
});

test("the next card is said with its delay, as due, or as the next entry when none is known", () => {
  assert.equal(boardStewardNext(steward({ next_card: 57, next_at: "2026-11-19T10:04:00Z" }), NOW, FR_TONGUE), "n° 57 dans 4 min");
  assert.equal(boardStewardNext(steward({ next_card: 57, next_at: "2026-11-19T09:59:00Z" }), NOW, FR_TONGUE), "n° 57 · due");
  assert.equal(boardStewardNext(steward({ next_card: 0 }), NOW, FR_TONGUE), "à la prochaine entrée");
});

test("an instant that is none says nothing", () => {
  assert.equal(boardClock(""), "");
  assert.equal(boardClock("2026-11-19T09:05:30Z"), "09:05");
});

test("a steward switched off says since when, to the minute", () => {
  assert.equal(boardOffText(steward({ status: "off", off_since: "2026-11-19T09:05:30Z" }), FR_TONGUE), "suspendu depuis 09:05");
});

const keeper = (name: string, status: string, more: Record<string, unknown> = {}) => ({ name, session: `s-${name}`, status, cost_usd: 1, last_said: "", last_card: 0, cards: [], ...more });
const seat = (name: string, started_at = "2026-11-19T09:40:00Z", ended_at: string | null = null, sessions = 1) => ({ name, sessions, current: { id: `s-${name}`, started_at, ended_at } });
const guard = (more: Record<string, unknown> = {}) => steward({ keepers: [keeper("task-1", "idle"), keeper("task-2", "running", { last_card: 57 }), keeper("task-3", "failed", { last_card: 46 })], agents: [seat("task-1"), seat("task-2"), seat("task-3")], handled: [], ...more } as never);
const label = (state: string) => state.toUpperCase();

test("the keeper shown is the one chosen, else the one at work, else the one that failed, else the first", () => {
  assert.equal(boardKeeperShown(guard(), "task-1")?.name, "task-1");
  assert.equal(boardKeeperShown(guard(), "")?.name, "task-2");
  assert.equal(boardKeeperShown(guard({ keepers: [keeper("a", "idle"), keeper("b", "failed")] }), "nobody")?.name, "b");
  assert.equal(boardKeeperShown(guard({ keepers: [keeper("a", "idle"), keeper("b", "idle")] }), "")?.name, "a");
  assert.equal(boardKeeperShown(guard({ keepers: [] }), ""), undefined);
});

test("a suspended post puts its keepers at rest with it", () => {
  assert.equal(boardKeeperStatus(guard({ status: "off" }), keeper("task-2", "running") as never), "off");
  assert.equal(boardKeeperStatus(guard(), keeper("task-2", "running") as never), "running");
});

test("the sessions of a post are counted with its reliefs, and an unborn post spent nothing", () => {
  assert.equal(boardSessionsText(guard({ agents: [seat("a", undefined, null, 3), seat("b", undefined, null, 2)] }), FR_TONGUE), "5 sessions, relèves comprises");
  assert.equal(boardSessionsText(guard({ status: "unborn", agents: [] }), FR_TONGUE), "rien dépensé");
});

test("the header says since when it is off, that it will be born, how many keepers work, or since when the keeper has", () => {
  assert.equal(boardSinceText(guard({ status: "off", off_since: "2026-11-19T09:05:00Z" }), NOW, FR_TONGUE), "depuis 09:05 · sur cette machine");
  assert.equal(boardSinceText(guard({ status: "unborn" }), NOW, FR_TONGUE), "naîtra au premier avis");
  assert.equal(boardSinceText(guard(), NOW, FR_TONGUE), "1 au travail · 1 en échec · 1 au repos");
  const stage = steward({ kind: "stage", status: "idle", keepers: [keeper("stage-1", "idle")], agents: [seat("stage-1", "2026-11-19T09:00:00Z", "2026-11-19T09:42:00Z")] } as never);
  assert.equal(boardSinceText(stage, NOW, FR_TONGUE), "depuis 18 min");
});

test("the outcome of a handled card has a word and a tone, a state left being named by its label", () => {
  const h = (outcome: string, to = "") => ({ card: 1, title: "t", at: "2026-11-19T09:00:00Z", outcome, keeper: "", n: 0, since: "", to }) as never;
  assert.deepEqual(["lifted", "raised", "ongoing", "still"].map((o) => boardIssue(h(o), label, FR_TONGUE).label), ["levé", "remonté au Directeur", "pas encore levé", "encore là"]);
  assert.deepEqual(boardIssue(h("left", "staging"), label, FR_TONGUE), { label: "a quitté → STAGING", tone: "ok" });
});

test("the queue gives the cards at work, those to tell and those handled, and a chosen keeper keeps only its own", () => {
  const m = guard({
    cards: [{ card: 57, title: "Export", since: "2026-11-19T09:00:00Z", at: "2026-11-19T09:15:00Z", told: true, kept_by: "task-2" }, { card: 61, title: "Filtre", since: "2026-11-19T09:20:00Z", at: "2026-11-19T10:05:00Z", told: false }],
    handled: [{ card: 52, title: "Pagination", at: "2026-11-19T09:05:00Z", outcome: "lifted", keeper: "task-1", n: 1, since: "", to: "" }, { card: 58, title: "Pièces", at: "2026-11-19T08:50:00Z", outcome: "raised", keeper: "task-2", n: 1, since: "", to: "" }],
  });
  const all = boardQueue(m, "", NOW, label, FR_TONGUE);
  assert.deepEqual(all.current.map((r) => [r.card, r.title, r.sub, r.label, r.tone]), [[57, "Export", "task-2", "en cours", "active"], [46, "", "task-3", "run en échec", "bad"]]);
  assert.deepEqual(all.upcoming.map((r) => [r.card, r.sub, r.label]), [[61, "arrêtée depuis 40 min", "dans 5 min"]]);
  assert.deepEqual(all.handled.map((r) => [r.card, r.sub, r.label]), [[52, "dite à 09:05 · task-1", "levé"], [58, "dite à 08:50 · task-2", "remonté au Directeur"]]);
  const one = boardQueue(m, "task-2", NOW, label, FR_TONGUE);
  assert.deepEqual(one.current.map((r) => [r.card, r.sub]), [[57, ""]]);
  assert.equal(one.upcoming.length, 0);   // the cards to tell have no keeper yet
  assert.deepEqual(one.handled.map((r) => r.card), [58]);
});

test("a suspended post holds back what is due and has nothing at work", () => {
  const m = guard({ status: "off", cards: [{ card: 61, title: "Filtre", since: "2026-11-19T09:20:00Z", at: "2026-11-19T09:35:00Z", told: false }] });
  const q = boardQueue(m, "", NOW, label, FR_TONGUE);
  assert.equal(q.current.length, 0);
  assert.deepEqual(q.upcoming.map((r) => [r.sub, r.label, r.tone]), [["due, retenue par la suspension", "retenu", "warn"]]);
});

test("a stage steward's queue names no keeper and says since when the card is in the state", () => {
  const m = steward({ kind: "stage", status: "running", keepers: [keeper("stage-1", "running", { last_card: 57 })], agents: [], cards: [{ card: 57, title: "Export", since: "2026-11-19T09:36:00Z", at: "2026-11-19T09:46:00Z", told: false }], handled: [{ card: 52, title: "P", at: "2026-11-19T09:05:00Z", outcome: "left", keeper: "", n: 0, since: "", to: "staging" }] } as never);
  const q = boardQueue(m, "", NOW, label, FR_TONGUE);
  assert.equal(q.current[0]!.sub, "");
  assert.equal(q.upcoming[0]!.sub, "dans l'état depuis 24 min");
  assert.deepEqual(q.handled.map((r) => [r.sub, r.label]), [["dite à 09:05", "a quitté → STAGING"]]);
});

test("the run is its duration and the last step of its trace; none without a run", () => {
  const detail = { session: { failure: "" }, runs: [{ started_at: "2026-11-19T09:57:20Z", result: "API Error 529" }], steps: [{ kind: "Lit", text: "a" }, { kind: "Read", text: "b" }] } as never;
  assert.deepEqual(boardRunOf(detail, NOW), { duration: "2 min 40 s", step: { kind: "Read", text: "b" }, error: "API Error 529" });
  assert.equal(boardRunOf({ ...(detail as object), session: { failure: "Outil manquant" } } as never, NOW)!.error, "Outil manquant");
  assert.equal(boardRunOf({ runs: [], steps: [] } as never, NOW), null);
  assert.equal(boardRunOf(null, NOW), null);
});

test("relieving is refused in words before the ask: post suspended, nobody born, keeper at work with its run's age; offered at rest or failed", () => {
  const m = guard();
  const [idle, running, failed] = m.keepers;
  assert.equal(boardReliefRefusal(m, idle, NOW, FR_TONGUE), "");
  assert.equal(boardReliefRefusal(m, failed, NOW, FR_TONGUE), "");
  assert.match(boardReliefRefusal(m, running, NOW, FR_TONGUE), /^Refusé pendant qu'il travaille.* Réessayez à son repos\.$/);
  assert.equal(boardReliefRefusal(m, undefined, NOW, FR_TONGUE), "Personne à relever : il n'est pas encore né.");
  assert.equal(boardReliefRefusal({ ...m, status: "off" }, idle, NOW, FR_TONGUE), "Refusé : le poste est suspendu. Reprenez-le d'abord.");
});

test("the run's age is told in the refusal, read from the keeper's session", () => {
  const m = guard({ agents: [seat("task-1"), seat("task-2", "2026-11-19T09:55:00Z")] });
  assert.match(boardReliefRefusal(m, m.keepers[1], NOW, FR_TONGUE), /\(run en cours depuis 5 min\)/);
});

test("what a relief is told, the cards the keeper keeps, and what a suspension holds are read from the entry", () => {
  const k = keeper("task-1", "idle", { cards: [{ id: 57 }, { id: 61 }] }) as never;
  assert.equal(boardKeptText(k, FR_TONGUE), "n° 57, n° 61");
  const m = steward({ cards: [{ card: 57, told: true, at: "2026-11-19T09:00:00Z" }, { card: 61, told: false, at: "2026-11-19T10:30:00Z" }, { card: 63, told: false, at: "2026-11-19T12:00:00Z" }] as never });
  assert.deepEqual(boardHeldCards(m).map((c) => c.card), [61, 63]);
  assert.deepEqual(boardDueSoon(m, NOW).map((c) => c.card), [61]);
});

test("a steward's agent is the first holder of its post, else the post's function", async () => {
  const { boardStewardAgent } = await import("./boardStewards.ts");
  assert.equal(boardStewardAgent({ post: { function: "f", agents: [{ agent: "lander", weight: 1, share: 100 }] } } as never), "lander");
  assert.equal(boardStewardAgent({ post: { function: "lander", agents: [] } } as never), "lander");
});

test("a steward's agent is read by its name, its id kept for the matching", async () => {
  const { boardStewardAgent, boardStewardAgentName } = await import("./boardStewards.ts");
  const m = { post: { function: "f", agents: [{ agent: "k7m2qx", agent_name: "Verdi", weight: 1, share: 100 }] } } as never;
  assert.equal(boardStewardAgent(m), "k7m2qx");
  assert.equal(boardStewardAgentName(m), "Verdi");
  assert.equal(boardStewardAgentName({ post: { function: "lander", agents: [] } } as never), "lander");
});

const handled = (more = {}) => ({ card: 7, title: "Un titre", at: "2026-11-19T13:05:00Z", outcome: "still", keeper: "", n: 1, since: "", to: "", way: "", came_from: 0, passed_to: 0, ...more }) as never;
const relief = (more = {}) => ({ assignment: "assignment:a", n: 2, born_at: "2026-11-19T09:05:00Z", ended_at: "", live: true, cards: [], ...more }) as never;

test("a card's mark under its relief: passed, forward, back, at work, or stayed", () => {
  assert.equal(boardReliefMark(handled({ passed_to: 3 }), true), "passed");
  assert.equal(boardReliefMark(handled({ outcome: "left", way: "forward", to: "done" }), true), "done");
  assert.equal(boardReliefMark(handled({ outcome: "left", way: "back", to: "review" }), true), "back");
  assert.equal(boardReliefMark(handled(), true), "working");
  assert.equal(boardReliefMark(handled(), false), "stayed");
  assert.equal(boardReliefMark(handled({ outcome: "left", way: "", to: "gone" }), true), "stayed");
});

test("a chip's tooltip gives the title, the state it arrived in and the time of the notice in the reader's zone", () => {
  const label = (s: string) => ({ done: "Fait" })[s] ?? s;
  assert.equal(boardReliefChipTitle(handled({ outcome: "left", way: "forward", to: "done" }), label, "Europe/Paris", FR_TONGUE), "n° 7 « Un titre » · a quitté → Fait · dite à 14:05");
  assert.equal(boardReliefChipTitle(handled({ at: "2026-11-19T13:05:00Z" }), label, "UTC", FR_TONGUE), "n° 7 « Un titre » · encore là · dite à 13:05");
});

test("a relief's span runs from its birth to its end, « … » while it lives", () => {
  assert.equal(boardReliefSpan(relief(), "Europe/Paris"), "10:05→…");
  assert.equal(boardReliefSpan(relief({ ended_at: "2026-11-19T11:47:00Z" }), "UTC"), "09:05→11:47");
});

test("the thread draws a day separator where a birth changes day in the reader's zone, not in UTC", async () => {
  const { boardReliefRows } = await import("./boardStewards.ts");
  const rs = [relief({ assignment: "c", n: 3, born_at: "2026-11-20T10:00:00Z" }), relief({ assignment: "b", n: 2, born_at: "2026-11-19T23:30:00Z" }), relief({ assignment: "a", n: 1, born_at: "2026-11-19T21:00:00Z" })];
  const kinds = (zone: string) => boardReliefRows(rs, zone, false).rows.map((r) => (r.kind === "day" ? `day:${r.day}` : r.kind === "relief" ? `#${r.relief.n}` : r.kind));
  assert.deepEqual(kinds("UTC"), ["day:2026-11-20", "#3", "day:2026-11-19", "#2", "#1"]);
  assert.deepEqual(kinds("Europe/Paris"), ["day:2026-11-20", "#3", "#2", "day:2026-11-19", "#1"], "23:30Z is already the 20th in Paris, 21:00Z still the 19th");
});

test("the thread keeps the 4 latest reliefs and counts the older ones, until they are all asked for", async () => {
  const { boardReliefRows } = await import("./boardStewards.ts");
  const rs = [8, 7, 6, 5, 4, 3, 2, 1].map((n) => relief({ assignment: `x${n}`, n, born_at: "2026-11-19T09:05:00Z" }));
  const folded = boardReliefRows(rs, "UTC", false);
  assert.deepEqual(folded.rows.filter((r) => r.kind === "relief").map((r) => (r as { relief: { n: number } }).relief.n), [8, 7, 6, 5]);
  assert.equal(folded.older, 4);
  const all = boardReliefRows(rs, "UTC", true);
  assert.equal(all.rows.filter((r) => r.kind === "relief").length, 8);
  assert.equal(all.older, 0);
});

test("the unknown relief comes last, never folded and never under a day", async () => {
  const { boardReliefRows } = await import("./boardStewards.ts");
  const rs = [relief({ assignment: "", n: 0, born_at: "" }), ...[6, 5, 4, 3, 2, 1].map((n) => relief({ assignment: `x${n}`, n }))];
  const { rows, older } = boardReliefRows(rs, "UTC", false);
  assert.equal(older, 2);
  assert.equal(rows.at(-1)!.kind, "relief");
  assert.equal((rows.at(-1) as { relief: { n: number } }).relief.n, 0);
  assert.equal(rows.filter((r) => r.kind === "day").length, 1);
});
