import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../test/i18n.ts";
import { readFileSync } from "node:fs";
import { homeBand, homeBoardLines, homeGesture, homeGroups, homeHealth } from "./home.ts";
const FR_TONGUE = tongueOf("fr");

const wait = (id: number, board: string, since: string, o: { word?: string; late?: boolean } = {}) =>
  ({ card: { id, board, title: `Carte ${id}` }, word: o.word ?? "awaits", since, late: o.late ?? false }) as never;
const boards = [
  { id: "debussy", name: "Debussy", color: "violet", icon: "rocket" },
  { id: "site", name: "Site", color: "blue", icon: "globe" },
];

test("the cards are grouped by board, each group the longest wait first, the groups ordered by their longest wait", () => {
  const groups = homeGroups([
    wait(1, "debussy", "2026-11-17T10:00:00Z"), wait(2, "site", "2026-11-16T08:00:00Z"),
    wait(3, "debussy", "2026-11-15T09:00:00Z"), wait(4, "site", "2026-11-17T09:00:00Z"),
  ], boards);
  assert.deepEqual(groups.map((g) => g.board.id), ["debussy", "site"], "debussy waited since the 15th, site since the 16th");
  assert.deepEqual(groups.map((g) => g.cards.map((a) => a.card.id)), [[3, 1], [2, 4]]);
});

test("the order of the cards the brick gave is not the order of a group: the wait is", () => {
  const [g] = homeGroups([wait(1, "debussy", "2026-11-17T10:00:00Z", { word: "asks" }), wait(2, "debussy", "2026-11-10T10:00:00Z")], boards);
  assert.deepEqual(g!.cards.map((a) => a.card.id), [2, 1]);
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
  assert.equal(homeGesture({ word: "failed" }, FR_TONGUE), "Voir pourquoi");   // its handler was stopped for a missing tool: look, then relaunch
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
  assert.match(bad.headline, /^Ça coince : sessions, budget atteint/);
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
  assert.equal(h.parts[0]!.said, "3/3 running, 2 waiting");
});

const line = (id: string, o: Record<string, unknown> = {}) => ({ board: id, board_name: id.toUpperCase(), awaiting: 0, running: 0, queued: 0, failed: 0, delivered_7d: 0, paused: false, problem: "", ...o }) as never;

test("the lines are joined to the look of their board and ordered as the list of boards is, a board the list lacks last", () => {
  const lines = homeBoardLines([line("ghost"), line("site"), line("debussy")], boards, []);
  assert.deepEqual(lines.map((l) => l.board.id), ["debussy", "site", "ghost"]);
  assert.deepEqual([lines[0]!.board.color, lines[0]!.board.icon, lines[2]!.board.name], ["violet", "rocket", "GHOST"]);
});

test("a line carries the cards of its board that wait, the longest wait first, and none of another board's", () => {
  const [d] = homeBoardLines([line("debussy", { awaiting: 2 })], boards, [wait(1, "debussy", "2026-11-17T10:00:00Z"), wait(2, "site", "2026-11-10T10:00:00Z"), wait(3, "debussy", "2026-11-15T10:00:00Z")]);
  assert.deepEqual(d!.cards.map((a) => a.card.id), [3, 1]);
});

// The band: the Director's hand, what runs, waits and failed, the quota's gauge, and whether all is calm.
const band = (o: Record<string, unknown> = {}) => homeBand({ loading: false, hand: 0, agent: 0, queued: 0, failed: 0, calm: false, quota: { level: "ok", reading: { windows: [{ used: 0.62, reset: false }] } } as never, ...o }, FR_TONGUE);

test("the four counters are the hand, what runs, what waits and what failed, each with its tone: a zero has none, the hand is human, a failure bad", () => {
  const b = band({ hand: 3, agent: 2, queued: 1, failed: 4 });
  assert.deepEqual(b.counts.map((c) => [c.key, c.n, c.tone, c.zero]), [["hand", 3, "human", false], ["agent", 2, "", false], ["queued", 1, "", false], ["failed", 4, "bad", false]]);
  assert.deepEqual(band().counts.map((c) => [c.n, c.tone, c.zero]), [[0, "", true], [0, "", true], [0, "", true], [0, "", true]]);
});

test("calm turns the hand into a tick that says nothing awaits, in the ok tone and with no zero mark", () => {
  const [hand] = band({ calm: true }).counts;
  assert.deepEqual([hand!.tone, hand!.zero, hand!.said], ["ok", false, "Rien ne t'attend"]);
  assert.equal(band({ calm: true }).calm, true);
  assert.equal(band({ hand: 1 }).counts[0]!.said, "À toi");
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
  const b = homeBand({ loading: false, hand: 0, agent: 0, queued: 0, failed: 0, calm: true, quota: null }, tongueOf("en"));
  assert.equal(b.counts[0]!.said, "Nothing awaits you");
  assert.equal(b.quota.said, "cannot be read");
});

test("the Home says « tu » everywhere: no « vous », « votre » or « vos » in its French", () => {
  const fr = JSON.parse(readFileSync(new URL("../../i18n/locales/fr.json", import.meta.url), "utf8")) as { shell: { home: unknown } };
  const said = JSON.stringify(fr.shell.home);
  assert.doesNotMatch(said, /\b(vous|votre|vos)\b/i);
});
