import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, nuxt, settle, startEach } from "../../test/composable.ts";
import type { HomeReads } from "../utils/home.ts";
import { rememberBoard, useHome } from "./useHome.ts";

startEach(import.meta.url);

const board = (id: string) => ({ id, name: id.toUpperCase(), color: "violet", icon: "rocket" });
const wait = (id: number, b: string, since: string) => ({ card: { id, board: b, title: `Carte ${id}` }, word: "awaits", since, late: false }) as never;
const attention = (kind: string) => ({ kind, tone: "warn", act: "", session: "", session_name: "", session_title: "", status: "", why: "", cycle: "", count: 0, by: "", latest: "", running: "", source: "", updatable: false, changes: [], unfilled: [], ledger: 0, reads: 0 });
/** What the layout hands over when everything was read and fine; `o` overrides a read. */
const reads = (o: Record<string, unknown> = {}) => ({
  cards: ref([]), cardsError: ref(undefined), boards: ref([board("debussy"), board("site")]), upkeep: ref({ attention: [] }),
  capacity: ref({ running: 1, cap: 3, waiting: 0, paused: false, budget_held: false }), capacityError: ref(undefined),
  host: ref({ level: "ok" }), hostError: ref(undefined), quota: ref({ level: "ok" }), ...o,
}) as unknown as HomeReads;
const open = async (r: HomeReads) => { const m = await mountComposable(() => useHome(r)); await settle(); return m; };

test("the cards that await are grouped by board and counted with what the instance says waits: the Home is not calm", async () => {
  const { result, unmount } = await open(reads({
    cards: ref([wait(1, "site", "2026-11-17T10:00:00Z"), wait(2, "debussy", "2026-11-16T10:00:00Z")]), upkeep: ref({ attention: [attention("behind")] }),
  }));
  assert.deepEqual(result.groups.value.map((g) => [g.board.name, g.cards.length]), [["DEBUSSY", 1], ["SITE", 1]], "no line read: every card stays in its group");
  assert.equal(result.total.value, 3);
  assert.equal(result.calm.value, false);
  assert.deepEqual([result.cards.value, result.attention.value], ["ok", "ok"]);
  await unmount();
});

test("nothing awaits and both reads said so: calm, with the first board to go back to", async () => {
  const { result, unmount } = await open(reads());
  assert.equal(result.calm.value, true);
  assert.equal(result.resume.value?.id, "debussy");
  assert.equal(result.health.value.level, "ok");
  await unmount();
});

test("the last board opened is the one to go back to, found by the path of a page", async () => {
  const { result, unmount } = await open(reads());
  rememberBoard("/boards/site/cards/4");
  rememberBoard("/instance");
  assert.equal(result.resume.value?.id, "site");
  await unmount();
});

test("without a board there is nothing to go back to", async () => {
  const { result, unmount } = await open(reads({ boards: ref([]) }));
  assert.equal(result.resume.value, null);
  await unmount();
});

test("a failed read of the cards is never « nothing waits »: the Home is not calm and says it failed", async () => {
  const { result, unmount } = await open(reads({ cardsError: ref(new Error("502")) }));
  assert.equal(result.cards.value, "failed");
  assert.equal(result.calm.value, false);
  await unmount();
});

test("cards not read yet are loading, not nothing", async () => {
  const { result, unmount } = await open(reads({ cards: ref(undefined) }));
  assert.equal(result.cards.value, "loading");
  assert.equal(result.calm.value, false);
  await unmount();
});

test("a failed read of the instance's attention is not « nothing waits » either, and the line of commands becomes unknown", async () => {
  const { result, unmount } = await open(reads({ upkeep: ref(null) }));
  assert.equal(result.attention.value, "failed");
  assert.equal(result.calm.value, false);
  assert.equal(result.health.value.level, "unknown");
  await unmount();
});

test("the light is the worst of capacity, machine, quota and the line: a line held is a warning, a machine saturated is bad", async () => {
  assert.equal((await openLevel(reads({ upkeep: ref({ attention: [{ ...attention("queue_held"), why: "machine saturée" }] }) }))), "warn");
  const { result, unmount } = await open(reads({ upkeep: ref({ attention: [{ ...attention("queue_held"), why: "file en pause" }] }) }));
  assert.equal(result.health.value.parts.find((p) => p.id === "queue")?.said, "file en pause");   // the attention's why: the pause, or the machine's reason
  await unmount();
  assert.equal((await openLevel(reads({ host: ref({ level: "bad" }) }))), "bad");
});

test("a machine, a capacity or a quota that cannot be read makes the light unknown, never ok", async () => {
  assert.equal((await openLevel(reads({ hostError: ref(new Error("500")) }))), "unknown");
  assert.equal((await openLevel(reads({ capacityError: ref(new Error("500")) }))), "unknown");
  assert.equal((await openLevel(reads({ quota: ref(null) }))), "unknown");
});

async function openLevel(r: HomeReads) {
  const { result, unmount } = await open(r);
  const level = result.health.value.level;
  await unmount();
  return level;
}

const written = (o = {}) => ({ entry: {}, told: "resumed", why: "", ...o });

test("an answer posts the Write to the card's journal and reads the cards again", async () => {
  gateway.on("POST /api/cards/12/journal", written());
  let read = 0;
  const { result, unmount } = await open(reads({ refresh: async () => { read++; } }));
  await result.answer(12, { kind: "answer", to: 4, text: "Oui." });
  assert.deepEqual(gateway.to("POST /api/cards/12/journal")[0]!.body, { kind: "answer", to: 4, text: "Oui." });
  assert.equal(read, 1);
  assert.match(nuxt.toasts[0]!.title, /Réponse envoyée/);
  await unmount();
});

test("« Lui redire » posts the retell of the line, and reads again", async () => {
  gateway.on("POST /api/cards/12/journal/7/retell", { n: 1, name: "Schubert", outcome: "resumed", run: "", session: "s1", why: "" });
  let read = 0;
  const { result, unmount } = await open(reads({ refresh: async () => { read++; } }));
  await result.retell(12, 7);
  assert.equal(gateway.to("POST /api/cards/12/journal/7/retell").length, 1);
  assert.match(nuxt.toasts[0]!.title, /Schubert/);
  assert.equal(read, 1);
  await unmount();
});

test("a refusal says its why in a toast and reads nothing again", async () => {
  gateway.on("POST /api/cards/12/journal/7/retell", () => { throw gateway.failure(422, "ce n'est pas une réponse routée"); });
  let read = 0;
  const { result, unmount } = await open(reads({ refresh: async () => { read++; } }));
  await result.retell(12, 7);
  assert.match(nuxt.toasts[0]!.description!, /pas une réponse routée/);
  assert.equal(read, 0);
  await unmount();
});

test("the answers given come from the read of the cards that await", async () => {
  const { result, unmount } = await open(reads({ answered: ref([{ card: { id: 9 }, receipt: { line: 7 } }]) }));
  assert.equal(result.answered.value.length, 1);
  await unmount();
  const none = await open(reads());
  assert.equal(none.result.answered.value.length, 0);
  await none.unmount();
});

const line = (id: string, o: Record<string, unknown> = {}) => ({ board: id, board_name: id, awaiting: 0, running: 0, queued: 0, failed: 0, delivered_7d: 0, paused: false, problem: "", ...o });

test("a board that has a line holds its waiting cards in it, not in a group: the others stay grouped", async () => {
  const { result, unmount } = await open(reads({
    cards: ref([wait(1, "site", "2026-11-17T10:00:00Z"), wait(2, "debussy", "2026-11-16T10:00:00Z")]), lines: ref([line("site", { awaiting: 1 })]), linesError: ref(undefined),
  }));
  assert.deepEqual(result.groups.value.map((g) => g.board.id), ["debussy"]);
  assert.deepEqual(result.boardLines.value.map((l) => [l.board.id, l.cards.length]), [["site", 1]]);
  assert.equal(result.total.value, 2, "a card is counted once, whichever way it is drawn");
  await unmount();
});

test("the hand of a board unfolds and folds its cards", async () => {
  const { result, unmount } = await open(reads({ lines: ref([line("site")]), linesError: ref(undefined) }));
  assert.deepEqual(result.unfolded.value, []);
  result.unfold("site");
  assert.deepEqual(result.unfolded.value, ["site"]);
  result.unfold("site");
  assert.deepEqual(result.unfolded.value, []);
  await unmount();
});

test("a failed read of the lines tells the boards apart and nothing else disappears: the cards stay grouped and the light keeps its verdict", async () => {
  const { result, unmount } = await open(reads({
    cards: ref([wait(1, "site", "2026-11-17T10:00:00Z")]), lines: ref(undefined), linesError: ref(new Error("502")),
  }));
  assert.equal(result.boardsRead.value, "failed");
  assert.deepEqual(result.groups.value.map((g) => g.board.id), ["site"]);
  assert.equal(result.cards.value, "ok");
  assert.equal(result.health.value.level, "ok");
  await unmount();
});

test("lines not read yet are loading", async () => {
  const { result, unmount } = await open(reads({ lines: ref(undefined), linesError: ref(undefined) }));
  assert.equal(result.boardsRead.value, "loading");
  await unmount();
});

test("resuming a board is the layout's act, then the lines are read again", async () => {
  const done: string[] = [];
  const { result, unmount } = await open(reads({ lines: ref([line("site", { paused: true })]), linesError: ref(undefined), resumeBoard: async (id: string) => { done.push(id); } }));
  await result.resumeBoard("site");
  assert.deepEqual(done, ["site"]);
  await unmount();
});
