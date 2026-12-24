import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../test/i18n.ts";
import { homeBand, homeBoardLines, homeGesture, homeThreadGesture, homeCanClose, homeCardThreads, homeDirectThreads, homeGroups, homeHandOff, homeHealth, homeIsFresh, homeThreadCounts, homeThreadGroups, homeThreadView, homeThreads, THREAD_TYPES, type HomeScope } from "./home.ts";
const FR_TONGUE = tongueOf("fr");

const wait = (id: number, board: string, since: string, o: { word?: string; late?: boolean } = {}) =>
  ({ card: { id, board, title: `Carte ${id}` }, word: o.word ?? "awaits", since, late: o.late ?? false }) as never;
const boards = [
  { id: "debussy", name: "Debussy", color: "violet", icon: "rocket" },
  { id: "site", name: "Site", color: "blue", icon: "globe" },
];

test("the cards are grouped by board, each group in the order the brick gave, the groups ordered by their longest wait", () => {
  const groups = homeGroups([
    wait(1, "debussy", "2026-11-17T10:00:00Z"), wait(2, "site", "2026-11-16T08:00:00Z"),
    wait(3, "debussy", "2026-11-15T09:00:00Z"), wait(4, "site", "2026-11-17T09:00:00Z"),
  ], boards);
  assert.deepEqual(groups.map((g) => g.board.id), ["debussy", "site"], "debussy waited since the 15th, site since the 16th");
  assert.deepEqual(groups.map((g) => g.cards.map((a) => a.card.id)), [[1, 3], [2, 4]]);
});

test("641:C9 the order of a group is the brick's (the verdict that frees the most first), not the wait", () => {
  const [g] = homeGroups([wait(1, "debussy", "2026-11-17T10:00:00Z"), wait(2, "debussy", "2026-11-10T10:00:00Z")], boards);
  assert.deepEqual(g!.cards.map((a) => a.card.id), [1, 2]);
});

test("a group counts the cards the brick says are late, and carries its board's look", () => {
  const [g] = homeGroups([wait(1, "debussy", "2026-11-17T10:00:00Z", { late: true }), wait(2, "debussy", "2026-11-17T11:00:00Z")], boards);
  assert.equal(g!.late, 1);
  assert.deepEqual(g!.board, boards[0]);
});

test("a board the list does not know is drawn by its id, and a card of none by a word", () => {
  const groups = homeGroups([wait(1, "ailleurs", "2026-11-17T10:00:00Z"), wait(2, "", "2026-11-17T11:00:00Z")], boards);
  assert.deepEqual(groups.map((g) => g.board.name), ["ailleurs", "Sans board"]);
  assert.equal(groups[0]!.board.color, "");
});

test("nothing awaiting is no group", () => assert.deepEqual(homeGroups([], boards), []));

test("the gesture is to answer a card that asks, and to rule on one that awaits a verdict", () => {
  assert.equal(homeGesture({ word: "asks" }, FR_TONGUE), "Répondre");
  assert.equal(homeGesture({ word: "awaits" }, FR_TONGUE), "Trancher");
  assert.equal(homeGesture({ word: "failed" }, FR_TONGUE), "Voir pourquoi");
});

const calm = { running: 1, cap: 3, waiting: 0, paused: false, budget_held: false } as never;
const host = (level: string) => ({ level }) as never;
const quota = (level: string) => ({ level }) as never;
const read = (o: Record<string, unknown> = {}) => homeHealth({ capacity: calm, host: host("ok"), quota: quota("ok"), held: "", ...o } as never, FR_TONGUE);

test("everything read and fine is the one green light", () => {
  const h = read();
  assert.equal(h.level, "ok");
  assert.equal(h.headline, "Ça tourne.");
  assert.deepEqual(h.parts.map((p) => p.id), ["capacity", "host", "quota", "queue"]);
});

test("a reading that failed is unknown, never ok: each of the four, alone", () => {
  for (const [key, value] of [["capacity", null], ["host", null], ["quota", null], ["held", null]] as const) {
    const h = read({ [key]: value });
    assert.equal(h.level, "unknown", key);
    assert.match(h.headline, /^État inconnu : /);
  }
  assert.equal(read({ capacity: undefined }).level, "unknown", "not read yet is not fine either");
});

test("the worst level wins, and the headline says its reason: bad over warn over unknown over ok", () => {
  assert.equal(read({ host: host("warn") }).level, "warn");
  assert.equal(read({ host: host("warn"), quota: null }).level, "warn", "a warning outranks a reading missing");
  const bad = read({ host: host("warn"), capacity: { ...(calm as object), budget_held: true } });
  assert.equal(bad.level, "bad");
  assert.equal(bad.headline, "Sessions : budget atteint, 1 sur 3 places");
});

test("capacity: full or queueing is a warning, a pause too, the budget holding is bad", () => {
  const level = (c: object) => read({ capacity: { ...(calm as object), ...c } }).level;
  assert.equal(level({ running: 3 }), "warn");
  assert.equal(level({ waiting: 2 }), "warn");
  assert.equal(level({ paused: true }), "warn");
  assert.equal(level({ budget_held: true }), "bad");
});

test("a held line of commands is a warning that says why: the Director's pause or the machine's reason", () => {
  for (const why of ["file en pause", "machine saturée : cpu 91 % : en attente"]) {
    const h = read({ held: why });
    assert.equal(h.level, "warn");
    assert.equal(h.parts.find((p) => p.id === "queue")!.said, why);
  }
  assert.deepEqual([read().parts[3]!.level, read().parts[3]!.said], ["ok", "file libre"]);
});

test("a quota never measured judges nothing: it is neither a failure nor a reason for a green light by itself", () => {
  const h = read({ quota: quota("neutral") });
  assert.equal(h.level, "ok");
  assert.equal(h.parts.find((p) => p.id === "quota")!.level, "none");
  assert.equal(read({ quota: quota("neutral"), host: null }).level, "unknown");
});

test("each part leads to the tab of Observabilité that watches it", () => {
  assert.deepEqual(read().parts.map((p) => p.to), ["/observability/sessions", "/observability/host", "/observability/quota", "/observability/queue"]);
});

test("in English, the light and its parts speak English", () => {
  const en = tongueOf("en");
  assert.equal(homeGesture({ word: "asks" }, en), "Answer");
  assert.equal(homeGesture({ word: "failed" }, en), "See why");
  assert.equal(homeHealth({ capacity: calm, host: host("ok"), quota: quota("ok"), held: false } as never, en).headline, "It runs.");
  const h = homeHealth({ capacity: { running: 3, cap: 3, waiting: 2, paused: false, budget_held: false } as never, host: host("ok"), quota: quota("bad"), held: false } as never, en);
  assert.equal(h.headline, "It is stuck: quota, quota reached.");
  assert.equal(h.parts[0]!.said, "3 of 3 places, 2 waiting");
});

test("UX 1: the line of the capacity names the places of the sessions, in French and in English", () => {
  const full = { running: 7, cap: 8, waiting: 2, paused: false, budget_held: false };
  const said = (o: object, tongue = FR_TONGUE) => homeHealth({ capacity: { ...full, ...o } as never, host: host("ok"), quota: quota("ok"), held: "" }, tongue).headline;
  assert.equal(said({}), "Sessions : 7 sur 8 places, 2 en attente");
  assert.equal(said({ paused: true, waiting: 0 }), "Sessions : en pause, 7 sur 8 places");
  assert.equal(said({}, tongueOf("en")), "Sessions: 7 of 8 places, 2 waiting");
});

const line = (id: string, o: Record<string, unknown> = {}) => ({ board: id, board_name: id.toUpperCase(), awaiting: 0, running: 0, queued: 0, failed: 0, delivered_7d: 0, paused: false, problem: "", ...o }) as never;

test("the lines are joined to the look of their board and ordered as the list of boards is, a board the list lacks last", () => {
  const lines = homeBoardLines([line("ghost"), line("site"), line("debussy")], boards, []);
  assert.deepEqual(lines.map((l) => l.board.id), ["debussy", "site", "ghost"]);
  assert.deepEqual([lines[0]!.board.color, lines[0]!.board.icon, lines[2]!.board.name], ["violet", "rocket", "GHOST"]);
});

test("641:C9 a line carries the cards of its board that wait, in the order the brick gave, and none of another board's", () => {
  const [d] = homeBoardLines([line("debussy", { awaiting: 2 })], boards, [wait(1, "debussy", "2026-11-17T10:00:00Z"), wait(2, "site", "2026-11-10T10:00:00Z"), wait(3, "debussy", "2026-11-15T10:00:00Z")]);
  assert.deepEqual(d!.cards.map((a) => a.card.id), [1, 3]);
});

const band = (o: Record<string, unknown> = {}) => homeBand({ loading: false, hand: 0, cards: 0, agent: 0, queued: 0, failed: 0, calm: false, quota: { level: "ok", reading: { windows: [{ used: 0.62, reset: false }] } } as never, ...o }, FR_TONGUE);

test("the four counters are the hand, what runs, what waits and what failed, each with its tone: a zero has none, the hand is human, a failure bad", () => {
  const b = band({ hand: 3, agent: 2, queued: 1, failed: 4 });
  assert.deepEqual(b.counts.map((c) => [c.key, c.n, c.tone, c.zero]), [["hand", 3, "human", false], ["agent", 2, "", false], ["queued", 1, "", false], ["failed", 4, "bad", false]]);
  assert.deepEqual(band().counts.map((c) => [c.n, c.tone, c.zero]), [[0, "", true], [0, "", true], [0, "", true], [0, "", true]]);
});

test("UX 1: each counter names what it counts, and the hand's title sets its threads and its cards apart, in French and in English", () => {
  const said = (lang: "fr" | "en") => homeBand({ loading: false, hand: 7, cards: 4, agent: 0, queued: 0, failed: 1, calm: false, quota: null }, tongueOf(lang)).counts.map((c) => [c.said, c.title]);
  assert.deepEqual(said("fr"), [["À vous", "3 fils + 4 cartes"], ["Fils en cours", undefined], ["Fils en file", undefined], ["Fils en échec", undefined]]);
  assert.deepEqual(said("en"), [["Yours", "3 threads + 4 cards"], ["Threads running", undefined], ["Threads queued", undefined], ["Threads failed", undefined]]);
  assert.equal(band({ hand: 1, cards: 1 }).counts[0]!.title, "0 fil + 1 carte");
  assert.equal(band().counts[0]!.title, undefined, "a zero adds nothing up");
});

test("calm turns the hand into a tick that says nothing awaits, in the ok tone and with no zero mark", () => {
  const [hand] = band({ calm: true }).counts;
  assert.deepEqual([hand!.tone, hand!.zero, hand!.said], ["ok", false, "Rien ne vous attend"]);
  assert.equal(band({ calm: true }).calm, true);
  assert.equal(band({ hand: 1 }).counts[0]!.said, "À vous");
});

test("while the reads are not done the counters have no figure, never a zero", () => {
  const b = band({ loading: true });
  assert.deepEqual(b.counts.map((c) => c.n), [null, null, null, null]);
  assert.equal(b.counts.some((c) => c.zero), false);
  assert.equal(b.calm, false);
});

test("the quota gauge takes the level the brick judged and the most used window that did not start again", () => {
  const q = band({ quota: { level: "warn", reading: { windows: [{ used: 0.4, reset: false }, { used: 0.91, reset: false }, { used: 0.99, reset: true }] } } }).quota;
  assert.deepEqual([q.state, q.level, q.pct, q.said], ["ok", "warn", 91, "91 %"]);
});

test("a quota never measured says so and draws no gauge: neutral, or no reading, or only windows that started again", () => {
  assert.deepEqual([band({ quota: { level: "neutral", reading: null } }).quota.state, band({ quota: { level: "neutral", reading: null } }).quota.said], ["none", "pas encore mesuré"]);
  assert.equal(band({ quota: { level: "ok", reading: null } }).quota.state, "none");
  assert.equal(band({ quota: { level: "ok", reading: { windows: [{ used: 0.5, reset: true }] } } }).quota.state, "none");
});

test("a quota that could not be read says unreadable, and one not read yet says nothing yet", () => {
  assert.deepEqual([band({ quota: null }).quota.state, band({ quota: null }).quota.said], ["unreadable", "lecture impossible"]);
  assert.deepEqual([band({ quota: undefined }).quota.state, band({ quota: undefined }).quota.said], ["loading", "–"]);
});

test("the light leads to the tab of its worst part", () => {
  const h = homeHealth({ capacity: { running: 1, cap: 3, waiting: 0, paused: false, budget_held: false } as never, host: { level: "bad" } as never, quota: { level: "ok" } as never, held: "" }, FR_TONGUE);
  assert.equal(h.to, "/observability/host");
});

test("in English, the band speaks English", () => {
  const b = homeBand({ loading: false, hand: 0, cards: 0, agent: 0, queued: 0, failed: 0, calm: true, quota: null }, tongueOf("en"));
  assert.equal(b.counts[0]!.said, "Nothing awaits you");
  assert.equal(b.quota.said, "cannot be read");
});

const TNOW = Date.parse("2026-11-27T12:00:00Z");
const ago = (minutes: number) => new Date(TNOW - minutes * 60_000).toISOString();
const conv = (key: string, kind: string, who: string, minutes: number, o: Record<string, unknown> = {}) =>
  ({ kind, board: "", board_name: "", about: "", about_name: "", assignment: { key, name: key, title: `Titre ${key}`, label: `Agent · ${key}`, role_name: "Agent", current: { id: `s-${key}` }, hand: { who, since: ago(minutes), said: who === "director" ? "Tu valides ?" : "" }, ...(o.assignment as object ?? {}) }, ...o }) as never;

test("a thread's type is read from its kind, its state from the hand and its age from the hand's last fact", () => {
  const [talk, recruit, steward, instance, about] = homeThreads([
    conv("a", "talk", "director", 125), conv("b", "recruit", "agent", 5), conv("c", "steward", "queued", 30, { board: "debussy", board_name: "Debussy" }),
    conv("d", "instance", "failed", 10), conv("e", "about", "idle", 10, { about_name: "Ravel" }),
  ], TNOW);
  assert.deepEqual([talk, recruit, steward, instance, about].map((t) => t!.type), ["conversation", "conversation", "board", "instance", "instance"]);
  assert.deepEqual([talk, recruit, steward, instance, about].map((t) => t!.state), ["director", "agent", "queued", "failed", "idle"]);
  assert.equal(talk!.minutes, 125);
  assert.equal(steward!.place, "Debussy");
  assert.equal(about!.place, "Ravel", "a discussion is placed at the agent it is about");
  assert.equal(talk!.session, "s-a");
});

test("a closed conversation's thread carries its outcome, done or dropped; an open one, or an unknown word, carries none", () => {
  const ended = (key: string, who: string, outcome: string) => { const c = conv(key, "talk", who, 5) as { assignment: Record<string, unknown> }; c.assignment.outcome = outcome; return c as never; };
  const [done, dropped, open, odd] = homeThreads([ended("a", "closed", "done"), ended("b", "closed", "dropped"), ended("c", "idle", "done"), ended("d", "closed", "weird")], TNOW);
  assert.deepEqual([done, dropped, open, odd].map((t) => t!.outcome), ["done", "dropped", "", ""]);
});

test("the threads are ordered: yours, failed, working, in line, at rest, closed; the oldest first, and the latest closed first", () => {
  const view = homeThreadView(homeThreads([
    conv("closed-old", "talk", "closed", 600), conv("closed-new", "talk", "closed", 60), conv("idle", "talk", "idle", 5), conv("queued", "talk", "queued", 5),
    conv("agent", "talk", "agent", 5), conv("failed", "talk", "failed", 5), conv("mine-new", "talk", "director", 10), conv("mine-old", "talk", "director", 90),
  ], TNOW), "", ["conversation", "board", "instance"]);
  assert.deepEqual(view.rows.map((t) => t.key), ["mine-old", "mine-new", "failed", "agent", "queued", "idle", "closed-new", "closed-old"]);
});

test("a thread closed for more than 24 hours is out of « Tout » and counted in its foot; « Clos » reaches 7 days and no further", () => {
  const threads = homeThreads([conv("fresh", "talk", "closed", 23 * 60), conv("day", "talk", "closed", 25 * 60), conv("week", "talk", "closed", 6 * 24 * 60), conv("older", "talk", "closed", 8 * 24 * 60), conv("open", "talk", "idle", 5)], TNOW);
  const all = homeThreadView(threads, "", ["conversation"]);
  assert.deepEqual(all.rows.map((t) => t.key), ["open", "fresh"]);
  assert.equal(all.hiddenClosed, 2, "the thread closed for 25 h and the one for 6 days; the one of 8 days is out of the window altogether");
  const closed = homeThreadView(threads, "closed", ["conversation"]);
  assert.deepEqual(closed.rows.map((t) => t.key), ["fresh", "day", "week"]);
  assert.equal(closed.hiddenClosed, 0);
});

test("a thread at rest is shown under « Tout » and has no filter of its own", () => {
  const view = homeThreadView(homeThreads([conv("r", "talk", "idle", 5), conv("a", "talk", "agent", 5)], TNOW), "", ["conversation"]);
  assert.deepEqual(view.rows.map((t) => t.key), ["a", "r"]);
  assert.deepEqual(homeThreadView(homeThreads([conv("r", "talk", "idle", 5)], TNOW), "agent", ["conversation"]).rows, []);
});

test("a filter keeps one state, and the types hidden are out of the rows but not of the counts", () => {
  const threads = homeThreads([conv("a", "talk", "director", 5), conv("b", "steward", "director", 5), conv("c", "instance", "failed", 5)], TNOW);
  assert.deepEqual(homeThreadView(threads, "hand", ["conversation", "board", "instance"]).rows.map((t) => t.key), ["a", "b"]);
  assert.deepEqual(homeThreadView(threads, "hand", ["board"]).rows.map((t) => t.key), ["b"]);
  assert.deepEqual(homeThreadView(threads, "", []).rows, []);
  assert.deepEqual(homeThreadView(threads, "", ["board"]).counts, { hand: 2, agent: 0, queued: 0, failed: 1 });
});

test("the counts are the threads' alone, and the hand adds the cards that wait without counting a thread twice", () => {
  const threads = homeThreads([conv("a", "talk", "director", 5), conv("a", "talk", "director", 5), conv("b", "talk", "agent", 5), conv("c", "talk", "agent", 5), conv("d", "talk", "queued", 5), conv("e", "talk", "failed", 5), conv("f", "talk", "closed", 5), conv("g", "talk", "idle", 5)], TNOW);
  assert.equal(threads.length, 7, "one assignment, one thread");
  assert.deepEqual(homeThreadCounts(threads, 3), { hand: 4, agent: 2, queued: 1, failed: 1 });
  assert.deepEqual(homeThreadCounts([], 0), { hand: 0, agent: 0, queued: 0, failed: 0 });
});

test("a thread is titled by its current session (the Director's opening line), else by the assignment's title, else by its label", () => {
  const title = (a: Record<string, unknown>) => {
    const base = conv("k", "talk", "idle", 5) as unknown as { assignment: Record<string, unknown> };
    return homeThreads([{ ...base, assignment: { ...base.assignment, ...a } } as never], TNOW)[0]!.title;
  };
  assert.equal(title({ current: { id: "s", title: "Ouverture" }, title: "Mission" }), "Ouverture");
  assert.equal(title({ current: { id: "s", title: "" }, title: "Mission" }), "Mission");
  assert.equal(title({ current: null, title: "", label: "Agent · k" }), "Agent · k");
});

const session = (name: string, status: string, o: Record<string, unknown> = {}) => ({ id: `s-${name}`, name, label: name, title: "", status, owner: "director", requester: "director:alice", started_at: ago(600), ended_at: ["running", "starting", "held"].includes(status) ? null : ago(120), archived: false, archived_at: null, pending: 0, ...o }) as never;

test("UX 7: a session a Director started, with nothing above, is a thread; a failed one falls under « Échoué », a finished one under « Clos »", () => {
  const threads = homeDirectThreads([session("demo-vendredi", "done"), session("meili-typesense", "failed"), session("ci-lente", "running"), session("retenue", "held")], TNOW);
  const under = (scope: "" | "failed" | "closed" | "agent" | "queued" | "hand") => homeThreadView(threads, scope, ["conversation"]).rows.map((t) => t.title);
  assert.deepEqual(under("failed"), ["meili-typesense"]);
  assert.deepEqual(under("closed"), ["demo-vendredi"]);
  assert.deepEqual([under("agent"), under("queued"), under("hand")], [["ci-lente"], ["retenue"], []], "none is at the Director's hand by itself: the counter stays what waits for them");
  assert.deepEqual(threads.map((t) => t.minutes), [120, 120, 600, 600], "since it ended, or since it started");
  assert.ok(threads.every((t) => t.direct && t.session && !t.card));
});

test("UX 7: a direct session told something works again, one archived is closed since then; it is spoken to by its own door and closed on its own page", () => {
  const [told, away] = homeDirectThreads([session("a", "done", { pending: 1 }), session("b", "failed", { archived: true, archived_at: ago(30), title: "Comparer les moteurs" })], TNOW);
  assert.equal(told!.state, "agent");
  assert.deepEqual([away!.state, away!.minutes, away!.title], ["closed", 30, "Comparer les moteurs"]);
  assert.equal(told!.door!.kind, "instance");
  assert.equal(homeCanClose(told!), false);
});

const SELF = { id: "self", name: "Medicis", is_self: true, states: [
  { id: "cadrage", label: "Cadrage", end: "" }, { id: "diff", label: "Diff proposé", end: "" }, { id: "pr", label: "PR à fusionner", end: "" },
  { id: "abandon", label: "Abandonné", end: "failure" }, { id: "merged", label: "Fusionnée", end: "success" },
] };
const POST = { id: "post-hr", name: "Équipe RH", is_self: false, states: [{ id: "ask", label: "Demande", end: "" }, { id: "done", label: "Faite", end: "success" }] };
const card = (id: number, board: string, state: string, minutes: number, o: Record<string, unknown> = {}) =>
  ({ id, board, board_name: board, title: `Carte ${id}`, state, state_at: ago(minutes), learns: "", learns_name: "", requester_name: "director", ...o }) as never;
/** The cards of a board, each with what it is doing (none said: its board did not read). */
const doing = (cards: { id: number }[], words: Record<string, { word: string; since?: string; handler_name?: string }> = {}) => cards.map((c) => ({ word: "", since: "", handler_name: "", ...c, ...words[c.id] })) as never;
const cardThreads = (reads: { board: string; cards?: unknown; failed?: boolean }[], awaiting: number[] = []) =>
  homeCardThreads(reads.map((r) => ({ failed: false, cards: [], ...r })) as never, [SELF, POST] as never, awaiting.map((id) => ({ card: { id }, word: "awaits", since: ago(5) })) as never, TNOW);

test("a learning is a thread of the instance's own board, its stage by the order of the states, the ones that end in failure left out", () => {
  const [t] = cardThreads([{ board: "self", cards: doing([card(7, "self", "pr", 30, { learns: "a1", learns_name: "Ravel" })], { 7: { word: "idle" } }) }]);
  assert.deepEqual([t!.type, t!.agent, t!.title, t!.card, t!.session], ["learning", "Ravel", "Carte 7", 7, ""]);
  assert.deepEqual(t!.step, { at: 2, of: 4, label: "PR à fusionner" }, "4 stages: the abandoned state is not one");
});

test("a card that awaits the Director is his by /cards/awaiting, else its activity word says whose turn it is", () => {
  const cards = [1, 2, 3, 4, 5, 6].map((id) => card(id, "self", "cadrage", 30, { learns: "a" }));
  const words = { 1: "running", 2: "handed", 3: "queued", 4: "failed", 5: "idle", 6: "awaits" };
  const act = Object.fromEntries(Object.entries(words).map(([k, w]) => [k, { word: w }]));
  const states = cardThreads([{ board: "self", cards: doing(cards, act) }], [5]).map((t) => [t.card, t.state]);
  assert.deepEqual(states, [[1, "agent"], [2, "agent"], [3, "queued"], [4, "failed"], [5, "director"], [6, "director"]], "5 idles but awaits the Director: his; 6 awaits by its word alone");
});

test("a request is a thread whose place is the name of its post board", () => {
  const [t] = cardThreads([{ board: "post-hr", cards: doing([card(9, "post-hr", "ask", 10)], { 9: { word: "running", handler_name: "Cécile" } }) }]);
  assert.deepEqual([t!.type, t!.place, t!.state, t!.agent, t!.step], ["request", "Équipe RH", "agent", "Cécile", { at: 0, of: 2, label: "Demande" }]);
});

test("a card in an end state is closed, its outcome the state's, and it is aged from the day it entered it", () => {
  const [ok, ko] = cardThreads([{ board: "self", cards: doing([card(1, "self", "merged", 90, { learns: "a" }), card(2, "self", "abandon", 40, { learns: "a" })], { 1: { word: "done" }, 2: { word: "done" } }) }]);
  assert.deepEqual([ok!.state, ok!.outcome, ok!.minutes, ok!.step!.at], ["closed", "success", 90, 3]);
  assert.deepEqual([ko!.state, ko!.outcome, ko!.step], ["closed", "failure", null], "abandoned is no stage of the course");
});

test("a card closed for less than 7 days is kept, and one past it is out; an open one is never aged out", () => {
  const cards = [card(1, "self", "merged", 6 * 24 * 60, { learns: "a" }), card(2, "self", "merged", 8 * 24 * 60, { learns: "a" }), card(3, "self", "cadrage", 20 * 24 * 60, { learns: "a" })];
  const act = { 1: { word: "done" }, 2: { word: "done" }, 3: { word: "idle" } };
  const view = homeThreadView(cardThreads([{ board: "self", cards: doing(cards, act) }]), "closed", ["learning"]);
  assert.deepEqual(view.rows.map((t) => t.card), [1]);
  assert.deepEqual(homeThreadView(cardThreads([{ board: "self", cards: doing(cards, act) }]), "", ["learning"]).rows.map((t) => t.card), [3], "open for 20 days: still there");
});

test("a card of the own board that makes no agent learn is a request, never lost; a source that failed gives no thread and a board unknown none", () => {
  const [t] = cardThreads([{ board: "self", cards: doing([card(4, "self", "cadrage", 5)], { 4: { word: "idle" } }) }]);
  assert.equal(t!.type, "request");
  assert.deepEqual(cardThreads([{ board: "self", failed: true }, { board: "elsewhere", cards: doing([card(1, "elsewhere", "x", 5)]) }]), []);
});

test("a conversation carries the door it is spoken to by (its kind, agent, board, name, the agent a discussion is about) and what it last said", () => {
  const withA = (kind: string, top: Record<string, unknown>, a: Record<string, unknown>) => {
    const base = conv("k", kind, "director", 5) as unknown as { assignment: Record<string, unknown> };
    return { ...base, ...top, assignment: { ...base.assignment, ...a } } as never;
  };
  const [talk, about] = homeThreads([withA("talk", {}, { key: "a", name: "talk-a1", role: "a1" }), withA("about", { about: "a2" }, { key: "e", name: "agent-a2", role: "steward" })], TNOW);
  assert.deepEqual(talk!.door, { kind: "talk", agent: "a1", board: "", name: "talk-a1", about: "" });
  assert.equal(talk!.said, "Tu valides ?");
  assert.deepEqual([about!.door!.kind, about!.door!.about], ["about", "a2"]);
});

test("a card's thread carries the questions that wait on it, to be answered in place, and no door of a conversation", () => {
  const line = { id: 4, text: "Quel nom ?", answerable: [{ id: "answer" }] };
  const awaiting = [{ card: { id: 5 }, word: "asks", since: ago(5), waiting: [line] }] as never;
  const [t] = homeCardThreads([{ failed: false, board: "self", cards: doing([card(5, "self", "cadrage", 30, { learns: "a" })], { 5: { word: "asks" } }) }] as never, [SELF] as never, awaiting, TNOW);
  assert.deepEqual(t!.waiting, [line]);
  assert.equal(t!.door, undefined);
});

test("off the Home the hand is the cards counted by the sidebar and the conversations at the Director's hand, no more", () => {
  const conv = (key: string, who: string) => ({ kind: "talk", board: "", board_name: "", about: "", about_name: "", assignment: { key, name: key, role: "a", role_name: "A", title: "", label: "", hand: { who, since: "2026-11-27T10:00:00Z", said: "" }, current: null } }) as never;
  assert.equal(homeHandOff(2, [conv("a", "director"), conv("b", "agent"), conv("c", "director"), conv("d", "closed")], 0), 4);
  assert.equal(homeHandOff(0, undefined, 0), 0, "conversations not read yet");
  assert.equal(homeHandOff(0, [conv("a", "director"), conv("a", "director")], 0), 1, "one assignment is one thread");
});

test("the thread a request just made is found by its session or its card, never by a zero that means none", () => {
  const th = (o: Record<string, unknown>) => ({ key: "k", session: "", ...o }) as never;
  assert.equal(homeIsFresh(th({ session: "s9" }), { session: "s9", card: 0 }), true);
  assert.equal(homeIsFresh(th({ card: 41 }), { session: "", card: 41 }), true);
  assert.equal(homeIsFresh(th({ session: "" }), { session: "", card: 0 }), false, "an empty session is no match");
  assert.equal(homeIsFresh(th({ session: "s1" }), { session: "s9", card: 0 }), false);
  assert.equal(homeIsFresh(th({ session: "s9" }), null), false);
});

test("631:C9 closable: a conversation neither closed, at work, in line nor working for a delegation; a card never", () => {
  const th = (o: Record<string, unknown>) => ({ key: "k", type: "conversation", state: "director", ...o }) as never;
  for (const [state, can] of [["director", true], ["failed", true], ["idle", true], ["agent", false], ["queued", false], ["closed", false]] as const) {
    assert.equal(homeCanClose(th({ state })), can, state);
    assert.equal(homeCanClose(th({ state, working: true })), false, `${state}, working`);
    assert.equal(homeCanClose(th({ state, card: 7 })), false, `${state}, card`);
  }
});

test("631:C9 a thread says when its assignment still works for a delegation", () => {
  const busy = conv("a", "talk", "failed", 5) as { assignment: Record<string, unknown> };
  busy.assignment.working = true;
  const [a, b] = homeThreads([busy as never, conv("b", "talk", "failed", 5)], TNOW);
  assert.deepEqual([a!.working, b!.working], [true, undefined]);
});

const HNOW = Date.parse("2026-11-27T12:00:00Z");
const groupsOf = (cards: unknown[], threads = homeThreads([], HNOW), scope: HomeScope = "", looks = boards) =>
  homeThreadGroups(homeThreadView(threads, scope, THREAD_TYPES).rows, scope, cards as never, looks, HNOW);

test("631:C1 a board's steward and recruit go under their board; an agent, a learning and a request off the boards", () => {
  const threads = [
    ...homeThreads([conv("talk", "talk", "director", 5), conv("steward", "steward", "director", 9, { board: "debussy", board_name: "Debussy" }),
      conv("recruit", "recruit", "agent", 9, { board: "site", board_name: "Site" })], HNOW),
    ...cardThreads([{ board: "self", cards: doing([card(1, "self", "cadrage", 30, { learns: "a" })]) }, { board: "post-hr", cards: doing([card(2, "post-hr", "ask", 30)]) }]),
  ];
  const groups = groupsOf([], threads);
  assert.deepEqual(Object.fromEntries(groups.map((g) => [g.key, g.rows.map((r) => r.key).sort()])),
    { "board:debussy": ["steward"], "board:site": ["recruit"], off: ["card:1", "card:2", "talk"] });
  assert.deepEqual([groups.find((g) => g.key === "board:site")!.board, groups.find((g) => g.key === "off")!.board], [boards[1], null]);
});

test("631:C1 the groups that await the Director come first, the longest wait at the head; then the others as the boards are listed, off the boards last; none is empty", () => {
  const threads = homeThreads([
    conv("off-agent", "talk", "agent", 500), conv("site-agent", "steward", "agent", 500, { board: "site" }),
    conv("debussy-agent", "steward", "agent", 1, { board: "debussy" }), conv("c-mine", "steward", "director", 10, { board: "cc", board_name: "CC" }),
    conv("d-mine", "steward", "director", 90, { board: "dd", board_name: "DD" }),
  ], HNOW);
  const looks = [...boards, { id: "empty", name: "Vide", color: "", icon: "" }];
  assert.deepEqual(groupsOf([], threads, "", looks).map((g) => g.key), ["board:dd", "board:cc", "board:debussy", "board:site", "off"]);
});

test("641:C9 a verdict's row says what it frees, in the hand as in a thread of the instance's boards", () => {
  const unblocks = [{ id: 610, still: [] }];
  const [g] = groupsOf([{ ...(wait(1, "debussy", "2026-11-27T10:00:00Z") as object), unblocks }]);
  assert.deepEqual(g!.rows[0]!.unblocks, unblocks);
  const awaiting = [{ card: { id: 7 }, word: "awaits", since: ago(5), unblocks }] as never;
  const [t] = homeCardThreads([{ board: "self", failed: false, cards: doing([card(7, "self", "pr", 30)]) }], [SELF] as never, awaiting, TNOW);
  assert.deepEqual(t!.unblocks, unblocks);
});

test("641:C9 among the Director's threads, the verdicts that free a card come first, in the order the brick gave", () => {
  const u = (still: number[] = []) => [{ id: 900, still }];
  const awaiting = [
    { card: { id: 2 }, word: "awaits", since: ago(5), unblocks: u() },
    { card: { id: 3 }, word: "awaits", since: ago(50), unblocks: u() },
    { card: { id: 4 }, word: "awaits", since: ago(500), unblocks: u([8]) },
  ] as never;
  const cards = [1, 2, 3, 4].map((id) => card(id, "self", "pr", id === 1 ? 900 : 30));
  const threads = homeCardThreads([{ board: "self", failed: false, cards: doing(cards, { 1: { word: "awaits" } }) }], [SELF] as never, awaiting, TNOW);
  assert.deepEqual(homeThreadView(threads, "hand", ["request"]).rows.map((t) => t.card), [2, 3, 1, 4], "4 frees nothing yet: it waits for 8 too");
});

test("631:C1 off the boards takes its place among the groups that await by its longest wait", () => {
  const threads = homeThreads([conv("a", "talk", "director", 3000)], HNOW);
  assert.deepEqual(groupsOf([wait(1, "debussy", "2026-11-26T10:00:00Z")], threads).map((g) => [g.key, g.oldest]), [["off", 3000], ["board:debussy", 1560]]);
});

test("631:C2 the cards that await are rows of their board under « Tout » and « À vous » only", () => {
  const cards = [wait(1, "debussy", "2026-11-26T10:00:00Z", { word: "asks" })];
  for (const scope of ["", "hand"] as const) assert.deepEqual(groupsOf(cards, homeThreads([], HNOW), scope).map((g) => g.rows.map((r) => [r.key, r.type, r.state, r.card, r.board])), [[["card:1", "card", "director", 1, "debussy"]]], scope);
  for (const scope of ["agent", "queued", "failed", "closed"] as const) assert.deepEqual(groupsOf(cards, homeThreads([], HNOW), scope), [], scope);
});

test("631:C1 in a group the order of the states holds, then the longest wait, cards among the threads", () => {
  const steward = (key: string, who: string, minutes: number) => conv(key, "recruit", who, minutes, { board: "debussy" });
  const threads = homeThreads([steward("idle", "idle", 5), steward("agent", "agent", 5), steward("failed", "failed", 5), steward("mine", "director", 60)], HNOW);
  const [g] = groupsOf([wait(1, "debussy", "2026-11-27T08:00:00Z"), wait(2, "debussy", "2026-11-27T11:30:00Z")], threads);
  assert.deepEqual(g!.rows.map((r) => r.key), ["card:1", "mine", "card:2", "failed", "agent", "idle"]);
});

test("563:C4 a group keeps the order given and counts its longest wait, the groups by their longest wait, with the late ones counted", () => {
  const groups = groupsOf([
    wait(1, "debussy", "2026-11-27T10:00:00Z", { late: true }), wait(2, "debussy", "2026-11-27T08:00:00Z"),
    wait(3, "site", "2026-11-26T12:00:00Z", { late: true }), wait(4, "site", "2026-11-27T11:00:00Z", { late: true }),
  ]);
  assert.deepEqual(groups.map((g) => g.key), ["board:site", "board:debussy"]);
  assert.deepEqual(groups.map((g) => g.rows.map((r) => r.card)), [[3, 4], [1, 2]]);
  assert.deepEqual(groups.map((g) => [g.late, g.oldest]), [[2, 1440], [1, 240]]);
  assert.equal(groups[1]!.rows[0]!.late, true);
});

test("563:C4 under « Tout » and « À vous » a recent answer stays before an older verdict, the conversations of the board placed by their wait without moving a card", () => {
  const cards = [wait(1, "debussy", "2026-11-27T11:00:00Z", { word: "asks" }), wait(2, "debussy", "2026-11-27T02:00:00Z"), wait(3, "site", "2026-11-27T11:30:00Z")];
  const threads = homeThreads([conv("older", "steward", "director", 300, { board: "debussy" }), conv("newer", "steward", "director", 10, { board: "debussy" })], HNOW);
  for (const scope of ["", "hand"] as const) {
    assert.deepEqual(groupsOf(cards, homeThreads([], HNOW), scope)[0]!.rows.map((r) => r.card), [1, 2], scope);
    assert.deepEqual(groupsOf(cards, threads, scope)[0]!.rows.map((r) => r.key), ["older", "card:1", "card:2", "newer"], scope);
  }
});

test("631:C3 a group counts its rows, the ones at the Director's hand, the late ones and the longest wait; with nothing waiting it has none", () => {
  const threads = homeThreads([conv("a", "steward", "agent", 500, { board: "site" })], HNOW);
  const groups = groupsOf([wait(1, "debussy", "2026-11-27T10:00:00Z", { late: true }), wait(2, "debussy", "2026-11-27T08:00:00Z")], threads);
  assert.deepEqual(groups.map((g) => [g.key, g.rows.length, g.hand, g.late, g.oldest]), [["board:debussy", 2, 2, 1, 240], ["board:site", 1, 0, 0, -1]]);
});

test("631:C6 a line held keeps its place in its group and is not counted; one still listed closed takes its outcome and stays counted", () => {
  const all = homeThreads([conv("a", "talk", "director", 90), conv("b", "talk", "director", 5), conv("s", "steward", "director", 200, { board: "site" })], HNOW);
  const [a, b, s] = all;
  const order = ["assignment-unknown", "a", "b", "s"];
  const gone = { a: { ...a!, state: "closed" as const, outcome: "done" as const, trace: "closed" as const } };
  const shape = (rows: typeof all) => homeThreadGroups(rows, "hand", [], boards, HNOW, { order, gone }).map((g) => [g.key, g.count, g.hand, g.rows.map((r) => [r.key, r.state, r.trace ?? ""])]);
  assert.deepEqual(shape([b!, s!]), [["off", 1, 1, [["a", "closed", "closed"], ["b", "director", ""]]], ["board:site", 1, 1, [["s", "director", ""]]]]);
  assert.deepEqual(shape([a!, b!, s!])[0], ["off", 2, 1, [["a", "closed", "closed"], ["b", "director", ""]]], "still listed: closed, counted, not at the hand");
});

test("631:C6 a card answered stays where it was, said; one still listed is untouched", () => {
  const cards = [wait(1, "debussy", "2026-11-26T10:00:00Z")];
  const [g] = groupsOf(cards);
  const gone = { "card:1": { ...g!.rows[0]!, state: "agent" as const, trace: "said" as const } };
  const groups = (list: unknown[]) => homeThreadGroups([], "hand", list as never, boards, HNOW, { order: ["card:1"], gone });
  assert.deepEqual(groups([]).map((x) => [x.count, x.hand, x.rows.map((r) => r.trace)]), [[0, 0, ["said"]]]);
  assert.deepEqual(groups(cards)[0]!.rows.map((r) => [r.state, r.trace ?? ""]), [["director", ""]]);
});

test("631:C1 a board the list does not know is named by what the card or the conversation carries, never by its id", () => {
  const card = { card: { id: 7, board: "b-9f3", board_name: "Ailleurs", title: "x" }, word: "asks", since: "2026-11-26T10:00:00Z", late: false };
  const threads = homeThreads([conv("a", "steward", "director", 5, { board: "b-2", board_name: "Plus loin" })], HNOW);
  assert.deepEqual(groupsOf([card], threads).map((g) => g.board!.name), ["Ailleurs", "Plus loin"]);
});

test("631:C1 nothing to list is no group", () => assert.deepEqual(groupsOf([]), []));

test("563:C5 the gesture of a row: a card asks, awaits or failed by its word; a conversation is resumed", () => {
  const row = (o: Record<string, unknown>) => ({ key: "k", type: "card", state: "director", agent: "", title: "T", place: "", since: "", minutes: 0, session: "", ...o }) as never;
  assert.deepEqual(["asks", "awaits", "failed"].map((word) => homeThreadGesture(row({ card: 1, word }))), ["asks", "awaits", "failed"]);
  assert.equal(homeThreadGesture(row({ card: 1 })), "awaits", "a card with no word awaits a verdict");
  assert.equal(homeThreadGesture(row({ type: "conversation", card: undefined })), "resume");
  assert.equal(homeGesture({ word: "weird" }, FR_TONGUE), "Trancher", "homeGesture says what it said");
});

test("563:C5 the card of the hand carries its word and why, on its row and in the board's group", () => {
  const w = { ...(wait(1, "debussy", "2026-11-26T10:00:00Z", { word: "failed" }) as object), why: "outil manquant" } as never;
  const row = groupsOf([w]).find((g) => g.key === "board:debussy")!.rows[0]!;
  assert.deepEqual([row.word, row.why], ["failed", "outil manquant"]);
  const [t] = homeCardThreads([{ failed: false, board: "self", cards: doing([card(7, "self", "pr", 30, { learns: "a" })], { 7: { word: "idle" } }) }] as never, [SELF, POST] as never, [{ card: { id: 7 }, word: "asks", since: ago(5), late: true, why: "pourquoi" }] as never, TNOW);
  assert.deepEqual([t!.word, t!.why, t!.late], ["asks", "pourquoi", true]);
});

test("563:C5 the gesture follows the card and its word, not the type: a learning or a request awaits, asks or failed; a conversation resumes", () => {
  const row = (o: Record<string, unknown>) => ({ key: "k", type: "learning", state: "director", agent: "", title: "T", place: "", since: "", minutes: 0, session: "", ...o }) as never;
  for (const type of ["learning", "request"]) {
    assert.deepEqual(["asks", "awaits", "failed"].map((word) => homeThreadGesture(row({ type, card: 3, word }))), ["asks", "awaits", "failed"]);
    assert.equal(homeThreadGesture(row({ type, card: 3 })), "awaits");
  }
  assert.equal(homeThreadGesture(row({ type: "board", card: undefined, word: "failed" })), "resume");
});
