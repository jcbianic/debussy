import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../test/i18n.ts";
import { homeBoardLines, homeBoardOf, homeGesture, homeGroups, homeHealth } from "./home.ts";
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

test("the board of a path is the one it opens, or none", () => {
  assert.equal(homeBoardOf("/boards/debussy"), "debussy");
  assert.equal(homeBoardOf("/boards/debussy/cards/12?vue=x"), "debussy");
  assert.equal(homeBoardOf("/boards/a%20b"), "a b");
  assert.equal(homeBoardOf("/instance/boards/debussy"), "");
  assert.equal(homeBoardOf("/"), "");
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
