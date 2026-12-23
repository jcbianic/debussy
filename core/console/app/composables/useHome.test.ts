import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, nuxt, settle, startEach, tick } from "../../test/composable.ts";
import type { HomeReads } from "../utils/home.ts";
import { useHome } from "./useHome.ts";

startEach(import.meta.url);

const board = (id: string) => ({ id, name: id.toUpperCase(), color: "violet", icon: "rocket" });
const wait = (id: number, b: string, since: string) => ({ card: { id, board: b, title: `Carte ${id}` }, word: "awaits", since, late: false }) as never;
const attention = (kind: string) => ({ kind, tone: "warn", act: "", session: "", session_name: "", session_title: "", status: "", why: "", cycle: "", count: 0, by: "", latest: "", running: "", source: "", updatable: false, changes: [], unfilled: [], ledger: 0, reads: 0 });
const reads = (o: Record<string, unknown> = {}) => ({
  cards: ref([]), cardsError: ref(undefined), boards: ref([board("debussy"), board("site")]), upkeep: ref({ attention: [] }),
  capacity: ref({ running: 1, cap: 3, waiting: 0, paused: false, budget_held: false }), capacityError: ref(undefined),
  host: ref({ level: "ok" }), hostError: ref(undefined), quota: ref({ level: "ok" }), conversations: ref([]), conversationsError: ref(undefined), ...o,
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

test("nothing awaits and both reads said so: calm, and the band says so", async () => {
  const { result, unmount } = await open(reads());
  assert.equal(result.calm.value, true);
  assert.equal(result.health.value!.level, "ok");
  assert.equal(result.band.value.calm, true);
  assert.equal(result.fresh.value, false, "a board exists");
  await unmount();
});

test("the hand of the band counts the cards that await, and the filters it presses are the Director's pick, toggled", async () => {
  const { result, unmount } = await open(reads({ cards: ref([wait(1, "site", "2026-11-17T10:00:00Z"), wait(2, "debussy", "2026-11-16T10:00:00Z")]) }));
  assert.deepEqual(result.band.value.counts.map((c) => c.n), [2, 0, 0, 0], "no thread is read yet: what runs, waits and failed are 0");
  assert.equal(result.threadView.value.counts.hand, 2, "the filter « À vous » says the number of the tile");
  assert.equal(result.band.value.counts[0]!.title, "0 fil + 2 cartes");
  assert.equal(result.band.value.calm, false);
  assert.equal(result.filter.value, "");
  result.pick("failed");
  assert.equal(result.filter.value, "failed");
  result.pick("failed");
  assert.equal(result.filter.value, "", "the same counter again lets go");
  await unmount();
});

test("the title says the hand, the number of the sidebar and of the tile, and the instance's notices apart", async () => {
  const cards = ref([wait(1, "site", "2026-11-17T10:00:00Z"), wait(2, "debussy", "2026-11-16T10:00:00Z")]);
  const both = await open(reads({ cards, upkeep: ref({ attention: [attention("behind")] }) }));
  assert.equal(both.result.title.value, "2 à vous · 1 avis de l'instance");
  assert.equal(both.result.hand.value, both.result.band.value.counts[0]!.n);
  await both.unmount();
  const alone = await open(reads({ cards }));
  assert.equal(alone.result.title.value, "2 à vous");
  await alone.unmount();
  const none = await open(reads({}));
  assert.equal(none.result.title.value, "");
  await none.unmount();
});

test("until the cards are read the band is loading, and a failed read is not loading", async () => {
  const loading = await open(reads({ cards: ref(undefined) }));
  assert.equal(loading.result.loading.value, true);
  assert.equal(loading.result.band.value.counts[0]!.n, null);
  await loading.unmount();
  const failed = await open(reads({ cardsError: ref(new Error("502")) }));
  assert.equal(failed.result.loading.value, false);
  assert.equal(failed.result.band.value.calm, false);
  await failed.unmount();
});

test("an instance with no board, no card and nothing to attend to is new, once its reads are done", async () => {
  const fresh = await open(reads({ boards: ref([]), lines: ref([]) }));
  assert.equal(fresh.result.fresh.value, true);
  await fresh.unmount();
  const unread = await open(reads({ boards: ref([]), lines: ref(undefined) }));
  assert.equal(unread.result.fresh.value, false, "the lines are not read: a board may exist");
  await unread.unmount();
  const failed = await open(reads({ boards: ref([]), lines: ref(undefined), linesError: ref(new Error("500")) }));
  assert.equal(failed.result.fresh.value, false, "a failed read is not « nothing »");
  await failed.unmount();
  const requests = await open(reads({ boards: ref([{ ...board("k7m2qx"), model: "poste" }]), lines: ref([]), cardThreads: ref([{ board: "k7m2qx", failed: false, listing: { cards: [], total: 0, activity: {} } }]) }));
  assert.equal(requests.result.fresh.value, true, "the board of the Instance Steward's requests is the core's: the instance still has none");
  await requests.unmount();
  const own = await open(reads({ boards: ref([{ ...board("k7m2qx"), is_self: true }]), lines: ref([]) }));
  assert.equal(own.result.fresh.value, false, "the instance's own board is a board it made");
  await own.unmount();
  const busy = await open(reads({ boards: ref([]), lines: ref([]), cards: ref([wait(1, "debussy", "2026-11-17T10:00:00Z")]) }));
  assert.equal(busy.result.fresh.value, false);
  await busy.unmount();
});

test("the quota of the band is the one the layout read", async () => {
  const { result, unmount } = await open(reads({ quota: ref({ level: "bad", reading: { windows: [{ used: 0.97, reset: false }] } }) }));
  assert.deepEqual([result.band.value.quota.pct, result.band.value.quota.level], [97, "bad"]);
  await unmount();
});

test("a failed read of the cards is never « nothing waits »: the Home is not calm and says it failed", async () => {
  const { result, unmount } = await open(reads({ cardsError: ref(new Error("502")) }));
  assert.equal(result.cards.value, "failed");
  assert.equal(result.calm.value, false);
  await unmount();
});

test("the health is said once its four parts have answered or failed, and holds neither the counters nor the threads", async () => {
  const parts = { capacity: ref<unknown>(undefined), host: ref<unknown>(undefined), quota: ref<unknown>(undefined), upkeep: ref<unknown>(undefined) };
  const { result, unmount } = await open(reads({ ...parts, cards: ref([wait(1, "site", "2026-11-17T10:00:00Z")]), conversations: ref([thread("a", "director")]) }));
  assert.equal(result.health.value, null, "nothing said of it: neither fine nor unknown");
  assert.deepEqual([result.loading.value, result.listRead.value, result.band.value.counts[0]!.n], [false, "ok", 2]);
  assert.equal(result.band.value.quota.state, "loading");
  parts.capacity.value = { running: 1, cap: 3, waiting: 0, paused: false, budget_held: false };
  parts.host.value = { level: "ok" };
  parts.quota.value = null;   // it failed
  assert.equal(result.health.value, null, "the instance's upkeep, the slowest, is still read");
  parts.upkeep.value = { attention: [] };
  assert.equal(result.health.value!.level, "unknown", "the quota could not be read");
  await unmount();
});

test("the instance's attention not read yet is never « nothing waits », and does not hide that the instance is new", async () => {
  const upkeep = ref<unknown>(undefined);
  const { result, unmount } = await open(reads({ boards: ref([]), lines: ref([]), upkeep }));
  assert.deepEqual([result.attention.value, result.calm.value, result.fresh.value], ["loading", false, true]);
  upkeep.value = { attention: [attention("behind")] };
  assert.deepEqual([result.calm.value, result.fresh.value], [false, false], "what it says to attend to is shown");
  upkeep.value = null;
  assert.equal(result.fresh.value, false, "not read: it may hide something to attend to");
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
  assert.equal(result.health.value!.level, "unknown");
  await unmount();
});

test("the light is the worst of capacity, machine, quota and the line: a line held is a warning, a machine saturated is bad", async () => {
  assert.equal((await openLevel(reads({ upkeep: ref({ attention: [{ ...attention("queue_held"), why: "machine saturée" }] }) }))), "warn");
  const { result, unmount } = await open(reads({ upkeep: ref({ attention: [{ ...attention("queue_held"), why: "file en pause" }] }) }));
  assert.equal(result.health.value!.parts.find((p) => p.id === "queue")?.said, "file en pause");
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
  const level = result.health.value!.level;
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
  assert.equal(result.health.value!.level, "ok");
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

const thread = (key: string, who: string, kind = "talk", o: Record<string, unknown> = {}) =>
  ({ kind, board: "", board_name: "", about: "", about_name: "", assignment: { key, name: key, title: `Titre ${key}`, label: key, role_name: "Agent", current: { id: `s-${key}` }, hand: { who, since: new Date(Date.now() - 600_000).toISOString(), said: "" } }, ...o }) as never;

test("the conversations become threads in the order of the brick's hands, under the scope and the types the Director kept", async () => {
  const { result, unmount } = await open(reads({ conversations: ref([thread("a", "agent"), thread("b", "director"), thread("c", "failed", "steward", { board_name: "Debussy" })]) }));
  assert.equal(result.threadsRead.value, "ok");
  assert.deepEqual(result.threadView.value.rows.map((t) => t.key), ["b", "c", "a"]);
  result.pick("failed");
  assert.deepEqual(result.threadView.value.rows.map((t) => t.key), ["c"]);
  result.setScope("");
  result.toggleType("board");
  assert.deepEqual(result.threadView.value.rows.map((t) => t.key), ["b", "a"], "the board's steward is hidden");
  result.allTypes();
  assert.equal(result.threadView.value.rows.length, 3);
  await unmount();
});

test("631:C6 a conversation closed from its row stays in place, greyed, until the hold releases it", async () => {
  gateway.on("POST /api/assignments/b/close", {});
  const list = ref([thread("a", "director"), thread("b", "director")]);
  const { result, unmount } = await open(reads({ conversations: list, refreshThreads: async () => { list.value = [thread("a", "director"), thread("b", "closed")]; } }));
  result.pick("hand");
  const drawn = () => result.threadView.value.groups.flatMap((g) => g.rows.map((r) => [r.key, r.trace ?? ""]));
  const before = drawn().map(([k]) => k);
  await result.close(result.threadView.value.rows.find((t) => t.key === "b")!, "done");
  await settle();
  assert.deepEqual(drawn().map(([k]) => k), before);
  assert.deepEqual(drawn().find(([k]) => k === "b"), ["b", "closed"]);
  assert.equal(result.hand.value, 1);
  await tick(700);
  assert.deepEqual(drawn(), [["a", ""]]);
  await unmount();
});

test("631:C6 changing the filter or a type lets the held rows go", async () => {
  gateway.on("POST /api/assignments/a/close", {});
  const { result, unmount } = await open(reads({ conversations: ref([thread("a", "director")]) }));
  for (const change of [() => result.pick("hand"), () => result.toggleType("board")]) {
    await result.close(result.threads.value[0]!, "done");
    await tick(600);
    assert.ok(result.threadView.value.groups[0]!.rows[0]!.trace);
    change();
    await settle();
    assert.ok(!result.threadView.value.groups[0]?.rows[0]?.trace);
  }
  await unmount();
});

test("UX 7: the Director's direct sessions are threads beside the conversations, counted by the band, and a reply goes by their session", async () => {
  gateway.on("POST /api/sessions/s9/messages", { outcome: "resumed", why: "" });
  const direct = ref([{ id: "s9", name: "meili-typesense", label: "meili-typesense", title: "", status: "failed", started_at: new Date().toISOString(), ended_at: new Date().toISOString(), archived: false, archived_at: null, pending: 0 }]);
  const { result, unmount } = await open(reads({ conversations: ref([thread("b", "director")]), direct }));
  assert.deepEqual(result.threadView.value.rows.map((t) => t.title), ["Titre b", "meili-typesense"]);
  assert.deepEqual(result.band.value.counts.map((c) => c.n), [1, 0, 0, 1]);
  result.pick("failed");
  await result.act({ act: "send", thread: result.threadView.value.rows[0]!, text: "Recommence." });
  assert.deepEqual(gateway.to("POST /api/sessions/s9/messages")[0]!.body, { text: "Recommence." });
  await unmount();
});

test("the band counts the threads: what runs, what waits in line and what failed, and the hand adds the cards, a thread of the Director's counted once", async () => {
  const { result, unmount } = await open(reads({
    cards: ref([wait(1, "site", "2026-11-17T10:00:00Z")]),
    conversations: ref([thread("a", "director"), thread("a", "director"), thread("b", "agent"), thread("c", "agent"), thread("d", "queued"), thread("e", "failed"), thread("f", "idle")]),
  }));
  assert.deepEqual(result.band.value.counts.map((c) => c.n), [2, 2, 1, 1]);
  assert.equal(result.total.value, 2, "a card and a thread: what awaits the Director");
  assert.equal(result.calm.value, false);
  await unmount();
});

test("a thread at the Director's hand is not calm, and one at rest is", async () => {
  const mine = await open(reads({ conversations: ref([thread("a", "director")]) }));
  assert.equal(mine.result.calm.value, false);
  await mine.unmount();
  const rest = await open(reads({ conversations: ref([thread("a", "idle"), thread("b", "agent")]) }));
  assert.equal(rest.result.calm.value, true);
  await rest.unmount();
});

test("a failed read of the conversations is one notice for the threads: never calm, not loading, and the boards stay as they are", async () => {
  const { result, unmount } = await open(reads({
    conversations: ref(undefined), conversationsError: ref(new Error("500")),
    lines: ref([{ board: "debussy", board_name: "Debussy", awaiting: 0, running: 1, queued: 0, failed: 0, delivered_7d: 0, paused: false, problem: "" }]),
  }));
  assert.equal(result.threadsRead.value, "failed");
  assert.equal(result.calm.value, false);
  assert.equal(result.loading.value, false);
  assert.equal(result.boardsRead.value, "ok");
  assert.deepEqual(result.boardLines.value.map((l) => l.board.id), ["debussy"]);
  assert.equal(result.fresh.value, false);
  await unmount();
});

test("conversations not read yet are loading, never none", async () => {
  const { result, unmount } = await open(reads({ conversations: ref(undefined) }));
  assert.equal(result.threadsRead.value, "loading");
  assert.equal(result.loading.value, true);
  assert.equal(result.calm.value, false);
  await unmount();
});

test("an instance with a conversation is not new", async () => {
  const { result, unmount } = await open(reads({ boards: ref([]), lines: ref([]), conversations: ref([thread("a", "idle")]) }));
  assert.equal(result.fresh.value, false);
  await unmount();
});

test("a click on a thread says the page reads it; ⌘-click goes to the thread's session page", async () => {
  const { result, unmount } = await open(reads({ conversations: ref([thread("a", "director")]) }));
  const [row] = result.threadView.value.rows;
  assert.equal(result.openThread(row!), true);
  result.pageThread(row!);
  assert.deepEqual(nuxt.navigations.at(-1), "/observability/sessions/s-a");
  await unmount();
});

const mine = (o: Record<string, unknown> = {}) => reads({
  boards: ref([board("debussy"), board("site")]), conversations: ref([thread("a", "director")]),
  cards: ref([wait(1, "site", "2026-11-17T10:00:00Z"), wait(2, "debussy", "2026-11-16T10:00:00Z"), wait(3, "debussy", "2026-11-17T10:00:00Z")]), ...o,
});

test("631:C2 the list is in groups under the six filters, the cards among them under « Tout » and « À vous », and a folded group stays folded from one filter to the other", async () => {
  const { result, unmount } = await open(mine({ conversations: ref([thread("a", "director"), thread("b", "agent", "steward", { board: "site" }), thread("c", "closed")]) }));
  const keys = () => result.threadView.value.groups.map((g) => g.key).sort();
  assert.deepEqual(keys(), ["board:debussy", "board:site", "off"]);
  result.fold("board:site");
  for (const [s, groups] of [["hand", ["board:debussy", "board:site", "off"]], ["agent", ["board:site"]], ["queued", []], ["failed", []], ["closed", ["off"]]] as const) {
    result.setScope(s);
    assert.deepEqual(keys(), groups, s);
    assert.deepEqual(result.folded.value, ["board:site"], s);
  }
  await unmount();
});

test("631:C1 « Tout » reads the cards too: the list is reading while they are, and their failure is a notice", async () => {
  const loading = await open(reads({ cards: ref(undefined) }));
  assert.equal(loading.result.listRead.value, "loading");
  loading.result.setScope("agent");
  assert.equal(loading.result.listRead.value, "ok", "no card is listed under « En cours »");
  await loading.unmount();
  const failed = await open(reads({ cardsError: ref(new Error("502")) }));
  assert.deepEqual(failed.result.listNotices.value, ["cards"]);
  failed.result.setScope("closed");
  assert.deepEqual(failed.result.listNotices.value, []);
  await failed.unmount();
});

test("631:C3 the rows under « À vous » add up to the hand of the band, a card counted once", async () => {
  const { result, unmount } = await open(mine());
  result.setScope("hand");
  assert.equal(result.threadView.value.groups.reduce((n, g) => n + g.rows.length, 0), 4);
  assert.equal(result.band.value.counts[0]!.n, 4);
  await unmount();
});

test("563:C3 a card of a board whose cards are threads is counted once, off the boards", async () => {
  const { result, unmount } = await open(reads({
    boards: ref([board("debussy"), own]), cards: ref([wait(5, "self", "2026-11-27T11:30:00Z"), wait(6, "debussy", "2026-11-27T11:30:00Z")]), cardThreads: ref([listed("self", 5)]),
  }));
  result.setScope("hand");
  assert.deepEqual(result.threadView.value.groups.map((g) => [g.key, g.rows.length]).sort(), [["board:debussy", 1], ["off", 1]]);
  assert.equal(result.band.value.counts[0]!.n, 2);
  await unmount();
});

test("563:C7 a folded group stays folded when the reads change, and when it empties then comes back; the others are never folded by it", async () => {
  const cards = ref([wait(1, "site", "2026-11-17T10:00:00Z"), wait(2, "debussy", "2026-11-16T10:00:00Z")]);
  const { result, unmount } = await open(reads({ cards }));
  assert.deepEqual(result.folded.value, [], "all unfolded on arrival");
  result.fold("board:site");
  cards.value = [wait(2, "debussy", "2026-11-16T10:00:00Z"), wait(4, "site", "2026-11-17T12:00:00Z")];
  await settle();
  assert.deepEqual(result.folded.value, ["board:site"]);
  cards.value = [wait(2, "debussy", "2026-11-16T10:00:00Z")];
  await settle();
  cards.value = [wait(2, "debussy", "2026-11-16T10:00:00Z"), wait(5, "site", "2026-11-17T12:00:00Z")];
  await settle();
  assert.deepEqual(result.folded.value, ["board:site"], "it comes back folded");
  result.fold("board:site");
  assert.deepEqual(result.folded.value, [], "a second press unfolds it");
  await unmount();
});

test("563:C6 a card that was answered leaves its group, the group that empties is gone, and the fold of the others holds", async () => {
  const cards = ref([wait(1, "site", "2026-11-17T10:00:00Z"), wait(2, "debussy", "2026-11-16T10:00:00Z"), wait(3, "debussy", "2026-11-16T11:00:00Z")]);
  const { result, unmount } = await open(reads({ cards }));
  result.setScope("hand");
  result.fold("board:debussy");
  cards.value = [wait(2, "debussy", "2026-11-16T10:00:00Z"), wait(3, "debussy", "2026-11-16T11:00:00Z")];
  await settle();
  assert.deepEqual(result.threadView.value.groups.map((g) => [g.key, g.rows.length]), [["board:debussy", 2]]);
  assert.deepEqual(result.folded.value, ["board:debussy"]);
  await unmount();
});

const own = { ...board("self"), is_self: true, model: "", states: [{ id: "cadrage", label: "Cadrage", end: "" }, { id: "merged", label: "Fusionnée", end: "success" }] };
const post = { ...board("post-hr"), name: "Équipe RH", model: "poste", states: [{ id: "ask", label: "Demande", end: "" }, { id: "done", label: "Faite", end: "success" }] };
const listed = (b: string, id: number, o: Record<string, unknown> = {}) => ({
  board: b, failed: false, listing: { cards: [{ id, board: b, title: `Carte ${id}`, state: b === "self" ? "cadrage" : "ask", state_at: "2026-11-27T11:00:00Z", created_at: "2026-11-27T11:00:00Z", learns: b === "self" ? "a1" : "", learns_name: "Ravel" }], total: 1, activity: { [id]: { word: "idle", since: "2026-11-27T11:00:00Z" } } }, ...o,
});

test("the learnings and the requests are threads, and a card that awaits the Director is counted once, in the hand, as a thread", async () => {
  const { result, unmount } = await open(reads({
    boards: ref([board("debussy"), own, post]), lines: ref([line("debussy")]), linesError: ref(undefined),
    cards: ref([wait(5, "self", "2026-11-27T11:30:00Z"), wait(6, "debussy", "2026-11-27T11:30:00Z")]),
    cardThreads: ref([listed("self", 5), listed("post-hr", 9)]),
  }));
  assert.deepEqual(result.threadView.value.rows.map((t) => [t.key, t.type, t.state]), [["card:5", "learning", "director"], ["card:9", "request", "idle"]]);
  assert.deepEqual(result.groups.value, [], "the own board's card is a thread and the other has a line: no group left");
  assert.equal(result.band.value.counts[0]!.n, 2, "the thread at his hand and the card of the line, each once");
  assert.equal(result.total.value, 2);
  assert.deepEqual(result.notices.value, []);
  await unmount();
});

test("a post board that cannot be read gives the « requêtes » notice and the learnings stay; its waiting cards stay in a group, never lost", async () => {
  const { result, unmount } = await open(reads({
    boards: ref([own, post]), cards: ref([wait(9, "post-hr", "2026-11-27T11:30:00Z")]),
    cardThreads: ref([listed("self", 5), { board: "post-hr", failed: true, listing: null }]),
  }));
  assert.deepEqual(result.notices.value, ["requests"]);
  assert.deepEqual(result.threadView.value.rows.map((t) => t.key), ["card:5"]);
  assert.deepEqual(result.groups.value.map((g) => g.board.id), ["post-hr"]);
  assert.equal(result.calm.value, false);
  assert.equal(result.threadsRead.value, "failed");
  await unmount();
});

test("the own board that cannot be read gives the « apprentissages » notice; the conversations' failure gives its own", async () => {
  const a = await open(reads({ boards: ref([own, post]), cardThreads: ref([{ board: "self", failed: true, listing: null }, listed("post-hr", 9)]) }));
  assert.deepEqual(a.result.notices.value, ["learnings"]);
  await a.unmount();
  const b = await open(reads({ conversationsError: ref(new Error("500")), conversations: ref(undefined) }));
  assert.deepEqual(b.result.notices.value, ["conversations"]);
  await b.unmount();
});

test("the cards of the boards not read yet are loading, so the Home is not calm; with no board to read, nothing is loading", async () => {
  const loading = await open(reads({ boards: ref([own]), cardThreads: ref(undefined) }));
  assert.equal(loading.result.threadsRead.value, "loading");
  assert.equal(loading.result.calm.value, false);
  await loading.unmount();
  const none = await open(reads());
  assert.equal(none.result.threadsRead.value, "ok");
  await none.unmount();
});

test("opening a card's thread leads to the card, a conversation's to the layout's panel", async () => {
  const opened: string[] = [];
  const { result, unmount } = await open(reads({ boards: ref([own]), cardThreads: ref([listed("self", 5)]), openThread: (t: { key: string }) => opened.push(t.key) }));
  result.openThread(result.threadView.value.rows[0]!);
  assert.deepEqual(opened, [], "no session to read in a panel");
  assert.equal(nuxt.navigations.at(-1), "/cards/5");
  await unmount();
});

const hthread = (o: Record<string, unknown> = {}) => ({
  key: "assignment:a1", type: "conversation", state: "director", agent: "Ravel", title: "T", place: "", since: "2026-11-27T10:00:00Z", minutes: 5, session: "s1", said: "Tu valides ?",
  door: { kind: "talk", agent: "ag1", board: "", name: "talk-ag1", about: "" }, ...o,
}) as never;
const told = { outcome: "resumed", why: "" };

test("a reply goes by the door of the thread's kind, with the conversation's name", async () => {
  gateway.on("POST /api/agents/ag1/conversations", told);
  gateway.on("POST /api/boards/b1/recruits/ag2/conversations", told);
  gateway.on("POST /api/boards/b1/steward", told);
  gateway.on("POST /api/agents/ag3/discuss", told);
  gateway.on("POST /api/sessions/s9/messages", told);
  const { result, unmount } = await open(reads());
  const door = (kind: string, o: Record<string, string>) => hthread({ session: "s9", door: { kind, agent: "ag1", board: "", name: `n-${kind}`, about: "", ...o } });
  assert.equal(await result.reply(door("talk", {}), "Oui"), true);
  await result.reply(door("recruit", { board: "b1", agent: "ag2" }), "Oui");
  await result.reply(door("steward", { board: "b1" }), "Oui");
  await result.reply(door("about", { about: "ag3" }), "Oui");
  await result.reply(door("instance", {}), "Oui");
  assert.deepEqual(gateway.to("POST /api/agents/ag1/conversations")[0]!.body, { text: "Oui", conversation: "n-talk" });
  assert.deepEqual(gateway.to("POST /api/boards/b1/recruits/ag2/conversations")[0]!.body, { text: "Oui", conversation: "n-recruit" });
  assert.deepEqual(gateway.to("POST /api/boards/b1/steward")[0]!.body, { text: "Oui", conversation: "n-steward" });
  assert.deepEqual(gateway.to("POST /api/agents/ag3/discuss")[0]!.body, { text: "Oui", conversation: "n-about" });
  assert.deepEqual(gateway.to("POST /api/sessions/s9/messages")[0]!.body, { text: "Oui" });
  await unmount();
});

test("a reply read again the conversations and the cards, and one kept by the queue says why in its toast", async () => {
  gateway.on("POST /api/agents/ag1/conversations", { outcome: "held", why: "la file est en pause" });
  let read = 0;
  const { result, unmount } = await open(reads({ refreshThreads: async () => { read++; } }));
  await result.reply(hthread(), "Oui");
  assert.equal(read, 1);
  assert.match(nuxt.toasts[0]!.description!, /pause/);
  await unmount();
});

test("631:C12 a refused reply is written under its row with its why, the draft is kept and nothing is read again", async () => {
  gateway.on("POST /api/agents/ag1/conversations", () => { throw gateway.failure(403, "mise en pause"); });
  let read = 0;
  const { result, unmount } = await open(reads({ refreshThreads: async () => { read++; } }));
  result.act({ act: "draft", thread: hthread(), text: "Oui" });
  assert.equal(await result.reply(hthread(), "Oui"), false);
  assert.deepEqual([result.failed.value!.key, result.failed.value!.act], ["assignment:a1", "send"]);
  assert.match(result.failed.value!.why, /mise en pause/);
  assert.equal(result.drafts.value["assignment:a1"], "Oui");
  assert.equal(nuxt.toasts.length, 0, "written under the row and above the field");
  assert.equal(read, 0);
  await unmount();
});

test("631:C12 an accepted reply empties the draft, says nothing over the page and takes the refusal away", async () => {
  let refuse = true;
  gateway.on("POST /api/agents/ag1/conversations", () => { if (refuse) throw gateway.failure(403, "non"); return told; });
  const { result, unmount } = await open(reads());
  result.act({ act: "draft", thread: hthread(), text: "Oui" });
  await result.reply(hthread(), "Oui");
  refuse = false;
  nuxt.toasts.length = 0;
  assert.equal(await result.reply(hthread(), "Oui"), true);
  assert.equal(result.failed.value, null);
  assert.equal(result.drafts.value["assignment:a1"], undefined);
  assert.equal(nuxt.toasts.length, 0);
  await unmount();
});

test("a thread says whether it can be replied to: a door (an instance's subject needs its session) or a question that waits on a card", async () => {
  const { result, unmount } = await open(reads());
  assert.equal(result.canReply(hthread()), true);
  assert.equal(result.canReply(hthread({ door: { kind: "instance", agent: "", board: "", name: "n", about: "" }, session: "" })), false);
  assert.equal(result.canReply(hthread({ door: undefined, card: 5, waiting: [{ id: 1 }] })), true);
  assert.equal(result.canReply(hthread({ door: undefined, card: 5 })), false);
  await unmount();
});

test("closing a conversation sends the outcome the Director chose to its assignment and reads again", async () => {
  gateway.on("POST /api/assignments/assignment%3Aa1/close", {});
  let read = 0;
  const { result, unmount } = await open(reads({ refreshThreads: async () => { read++; } }));
  assert.equal(await result.close(hthread(), "dropped"), true);
  assert.deepEqual(gateway.to("POST /api/assignments/assignment%3Aa1/close")[0]!.body, { outcome: "dropped" });
  assert.equal(read, 1);
  assert.equal(nuxt.toasts.length, 0, "the row says it");
  await unmount();
});

test("631:C10 a refused closing is written under its row, moves nothing, reads nothing again and answers false", async () => {
  gateway.on("POST /api/assignments/assignment%3Aa1/close", () => { throw gateway.failure(409, "Ravel travaille : arrête d'abord son run"); });
  let read = 0;
  const { result, unmount } = await open(reads({ refreshThreads: async () => { read++; } }));
  assert.equal(await result.close(hthread(), "done"), false);
  assert.deepEqual([result.failed.value!.key, result.failed.value!.act], ["assignment:a1", "close"]);
  assert.match(result.failed.value!.why, /arrête d'abord son run/);
  assert.equal(nuxt.toasts.length, 0);
  assert.equal(read, 0);
  assert.ok(!result.threadView.value.groups[0]?.rows[0]?.trace);
  await unmount();
});

test("631:C8 two closings within 600 ms send one and open nothing", async () => {
  gateway.on("POST /api/assignments/assignment%3Aa1/close", {});
  gateway.on("POST /api/assignments/assignment%3Aa2/close", {});
  const { result, unmount } = await open(reads());
  await result.close(hthread(), "done");
  assert.equal(await result.close(hthread({ key: "assignment:a2" }), "done"), false);
  assert.equal(result.openThread(hthread()), false);
  assert.equal(gateway.calls.filter((c) => c.path.endsWith("/close")).length, 1);
  await tick(600);
  assert.equal(result.openThread(hthread()), true);
  await tick(600);
  assert.equal(await result.close(hthread({ key: "assignment:a2" }), "done"), true);
  await unmount();
});

test("a conversation just opened is closed by no second click, wherever it lands; one opened after another opens; 600 ms later it closes", async () => {
  gateway.on("POST /api/assignments/assignment%3Aa1/close", {});
  const { result, unmount } = await open(reads());
  assert.equal(result.openThread(hthread()), true);
  assert.equal(await result.close(hthread(), "done"), false);
  assert.equal(await result.act({ act: "close", thread: hthread({ key: "assignment:a2" }), outcome: "dropped" }), false);
  assert.equal(gateway.calls.filter((c) => c.path.endsWith("/close")).length, 0);
  assert.equal(result.openThread(hthread({ key: "assignment:a2" })), true);
  await tick(600);
  assert.equal(await result.close(hthread(), "done"), true);
  await unmount();
});

test("a page that moved under the pointer closes nothing for 600 ms: another conversation stepped to, or one answered; it opens", async () => {
  gateway.on("POST /api/assignments/a/close", {});
  gateway.on("POST /api/agents/builder/conversations", { outcome: "started", why: "" });
  const { result, unmount } = await open(reads({ conversations: ref([thread("a", "director"), thread("b", "director")]) }));
  const [a] = result.threads.value;
  for (const move of [async () => result.moved(), () => result.reply(hthread({ key: a!.key, door: { kind: "talk", agent: "builder", board: "", name: "assignment:a1", about: "" } }), "ok")]) {
    await tick(600);
    await move();
    assert.equal(await result.close(a!, "done"), false);
    assert.equal(result.openThread(a!), true);
  }
  assert.equal(gateway.calls.filter((c) => c.path.endsWith("/close")).length, 0);
  await tick(600);
  assert.equal(await result.close(a!, "done"), true);
  await unmount();
});

test("a clock set back after an opening does not hold the closings until it catches up", async (t) => {
  gateway.on("POST /api/assignments/assignment%3Aa1/close", {});
  const { result, unmount } = await open(reads());
  const now = Date.now();
  assert.equal(result.openThread(hthread()), true);
  t.mock.method(Date, "now", () => now - 3_600_000);
  assert.equal(await result.close(hthread(), "done"), true);
  await unmount();
});

test("a thread says whether it can be closed: the rule is the Home's, once", async () => {
  const { result, unmount } = await open(reads());
  assert.equal(result.canClose(hthread()), true);
  assert.equal(result.canClose(hthread({ state: "closed" })), false);
  await unmount();
});

test("relaunching a card goes through the card; a conversation opens its composer instead, and a message relaunches it", async () => {
  gateway.on("POST /api/cards/7/relaunch", { outcome: "resumed", why: "", name: "Ravel" });
  const { result, unmount } = await open(reads());
  await result.relaunchThread(hthread({ key: "card:7", card: 7, door: undefined }));
  assert.equal(gateway.to("POST /api/cards/7/relaunch").length, 1);
  assert.equal(result.composing.value, "");
  await result.relaunchThread(hthread());
  assert.equal(result.composing.value, "assignment:a1");
  assert.equal(gateway.calls.filter((c) => c.path.includes("relaunch")).length, 1, "no call for a conversation");
  await unmount();
});

const detail = (id: number, url: string) => ({ groups: [{ types: [{ form: "link", versions: [{ deposits: [{ id, url }, { id: id + 1, url: "https://notion.so/x" }] }] }] }] });

test("the pull request of a card is read once, from its links, and opens in another tab; a card with none has no link", async () => {
  gateway.on("GET /api/cards/7/links", { links: [{ id: 3, kind: "pull" }, { id: 4, kind: "notion" }] });
  gateway.on("GET /api/cards/7", detail(3, "https://github.com/o/r/pull/9"));
  gateway.on("GET /api/cards/8/links", { links: [{ id: 3, kind: "notion" }] });
  gateway.on("GET /api/cards/8", detail(3, "https://notion.so/y"));
  const { result, unmount } = await open(reads());
  await result.readPull(7);
  await result.readPull(7);
  assert.equal(gateway.to("GET /api/cards/7/links").length, 1, "read once, never again");
  assert.equal(result.pulls.value[7], "https://github.com/o/r/pull/9");
  await result.readPull(8);
  assert.equal(result.pulls.value[8], "");
  result.openPull(7);
  assert.deepEqual(nuxt.navigations[0], "https://github.com/o/r/pull/9");
  await unmount();
});

test("a pull request that cannot be read leaves no link and says nothing, and is read again at the next opening", async () => {
  gateway.on("GET /api/cards/7/links", () => { throw gateway.failure(502, "gh"); });
  const { result, unmount } = await open(reads());
  await result.readPull(7);
  assert.equal(result.pulls.value[7], undefined);
  await result.readPull(7);
  assert.equal(gateway.to("GET /api/cards/7/links").length, 2);
  await unmount();
});

test("Trancher leads to the card, where the verdict is taken", async () => {
  const { result, unmount } = await open(reads());
  result.decideThread(hthread({ card: 7 }));
  assert.equal(nuxt.navigations[0], "/cards/7");
  await unmount();
});

test("a row's gestures reach their acts: the menu opening reads a learning's PR, a send replies, a closing closes, a cancel closes the composer", async () => {
  gateway.on("GET /api/cards/7/links", { links: [] });
  gateway.on("POST /api/agents/ag1/conversations", told);
  gateway.on("POST /api/assignments/assignment%3Aa1/close", {});
  gateway.on("POST /api/cards/12/journal", written());
  const { result, unmount } = await open(reads());
  await result.act({ act: "opened", thread: hthread({ type: "learning", card: 7, door: undefined }) });
  assert.equal(gateway.to("GET /api/cards/7/links").length, 1);
  await result.act({ act: "opened", thread: hthread({ type: "request", card: 8, door: undefined }) });
  assert.equal(gateway.calls.filter((c) => c.path.startsWith("/api/cards/8")).length, 0, "only a learning shows a PR: nothing read for a request");
  await result.act({ act: "send", thread: hthread(), text: "Oui" });
  await result.act({ act: "close", thread: hthread(), outcome: "done" });
  await result.act({ act: "answer", card: 12, reply: { kind: "answer", to: 4, text: "Oui." } });
  assert.equal(gateway.to("POST /api/agents/ag1/conversations").length, 1);
  assert.equal(gateway.to("POST /api/assignments/assignment%3Aa1/close").length, 1);
  assert.equal(gateway.to("POST /api/cards/12/journal").length, 1);
  result.compose(hthread());
  await result.act({ act: "cancel", thread: hthread() });
  assert.equal(result.composing.value, "");
  await unmount();
});

test("« + Demande » is the layout's dialog: the Home asks it open, and a thread it made brings the list to « Tout » with every type", async () => {
  const opened: number[] = [];
  const fresh = ref<{ session: string; card: number } | null>(null);
  const { result, unmount } = await open(reads({ openDemand: () => { opened.push(1); }, fresh }));
  result.openDemand();
  assert.equal(opened.length, 1);
  result.setScope("failed");
  result.toggleType("board");
  fresh.value = { session: "s9", card: 0 };
  await settle();
  assert.equal(result.scope.value, "", "the new thread is not hidden by a filter");
  assert.equal(result.types.value.length, 5);
  assert.deepEqual(result.made.value, { session: "s9", card: 0 });
  await unmount();
});

test("421:C4 the region of the setup is what the layout hands over, and the Home names none: absent, there is none", async () => {
  const Region = { render: () => null };
  const given = await open(reads({ setup: Region }));
  assert.equal(given.result.setup, Region);
  await given.unmount();
  const none = await open(reads());
  assert.equal(none.result.setup, undefined);
  await none.unmount();
});

test("633:C4 a reply written but not delivered is a warning with its why", async () => {
  gateway.on("POST /api/agents/ag1/conversations", { outcome: "held", why: "la file est en pause" });
  const { result, unmount } = await open(reads({ refreshThreads: async () => {} }));
  await result.reply(hthread(), "Oui");
  assert.deepEqual([nuxt.toasts[0]!.color, nuxt.toasts[0]!.title, nuxt.toasts[0]!.description], ["warning", "Réponse écrite, pas remise", "la file est en pause"]);
  await unmount();
});

test("633:C7 a relaunched card is confirmed; one held back is a warning", async () => {
  gateway.on("POST /api/cards/7/relaunch", { outcome: "resumed", why: "", name: "Ravel" });
  const { result, unmount } = await open(reads());
  const card = hthread({ key: "card:7", card: 7, door: undefined });
  await result.relaunchThread(card);
  gateway.on("POST /api/cards/7/relaunch", { outcome: "held", why: "la file est en pause", name: "Ravel" });
  await result.relaunchThread(card);
  assert.deepEqual(nuxt.toasts.map((t) => [t.title, t.color]), [["Conversation relancée", undefined], ["Réponse écrite, pas remise", "warning"]]);
  await unmount();
});

test("631:C6 a card answered from its row stays there, said, with no toast over the page; a refusal is written under it", async () => {
  let refuse = true;
  gateway.on("POST /api/cards/1/journal", () => { if (refuse) throw gateway.failure(403, "non"); return written(); });
  const cards = ref([wait(1, "debussy", "2026-11-26T10:00:00Z")]);
  const { result, unmount } = await open(reads({ cards, refresh: async () => { cards.value = []; } }));
  const rows = () => result.threadView.value.groups.flatMap((g) => g.rows.map((r) => [r.key, r.trace ?? ""]));
  await result.answer(1, { kind: "answer", to: 4, text: "Oui" });
  assert.deepEqual([result.failed.value!.key, result.failed.value!.why.includes("non")], ["card:1", true]);
  refuse = false;
  nuxt.toasts.length = 0;
  await result.answer(1, { kind: "answer", to: 4, text: "Oui" });
  await settle();
  assert.deepEqual(rows(), [["card:1", "said"]]);
  assert.equal(nuxt.toasts.length, 0);
  await unmount();
});

test("631:C6 a type hidden while a closing is in flight holds nothing", async () => {
  let answer!: (v: unknown) => void;
  gateway.on("POST /api/assignments/a/close", () => new Promise((done) => { answer = done; }));
  const { result, unmount } = await open(reads({ conversations: ref([thread("a", "director")]) }));
  const closing = result.close(result.threads.value[0]!, "done");
  await settle();
  result.toggleType("conversation");
  await settle();
  answer({});
  await closing;
  assert.deepEqual(result.threadView.value.groups, []);
  await unmount();
});

test("631:C7 reading holds the order of the list; a filter starts it again", async () => {
  const list = ref([thread("a", "director"), thread("b", "director")]);
  const { result, unmount } = await open(reads({ conversations: list }));
  const keys = () => result.threadView.value.groups.flatMap((g) => g.rows.map((r) => r.key));
  const first = keys();
  result.reading(true);
  list.value = [thread("b", "agent"), thread("a", "director")];
  await settle();
  assert.deepEqual(keys(), first, "nothing moves while it is read");
  result.toggleType("board");
  await settle();
  assert.deepEqual(keys(), ["a", "b"], "a change of filter sorts again");
  result.reading(false);
  await unmount();
});

test("631:C7 a closing the server took is told before the lists are read again; a refused one is not, and no toast covers it", async () => {
  let refuse = true;
  gateway.on("POST /api/assignments/a/close", () => { if (refuse) throw gateway.failure(409, "non"); return {}; });
  const order: string[] = [];
  const { result, unmount } = await open(reads({ conversations: ref([thread("a", "director")]), refreshThreads: async () => { order.push("read"); } }));
  await result.close(result.threads.value[0]!, "done", () => order.push("taken"));
  assert.deepEqual([order, nuxt.toasts.length, result.failed.value!.act], [[], 0, "close"]);
  refuse = false;
  await tick(600);
  await result.close(result.threads.value[0]!, "done", () => order.push("taken"));
  assert.deepEqual(order, ["taken", "read"]);
  await unmount();
});

test("631:C9 a conversation is read here, a card opens on its page, and a row just closed opens nothing", async () => {
  const { result, unmount } = await open(reads({ conversations: ref([thread("a", "director")]) }));
  assert.equal(result.openThread(result.threads.value[0]!), true);
  assert.equal(result.openThread({ card: 7 } as never), false);
  assert.equal(nuxt.navigations.at(-1), "/cards/7");
  await unmount();
});

test("a second that moves no age leaves the list, the counts and the band as they are; one that moves an age makes that row again, and those of its neighbours stay", async () => {
  const since = (key: string, seconds: number) => { const c = thread(key, "director") as { assignment: { hand: { since: string } } }; c.assignment.hand.since = new Date(Date.now() - seconds * 1000).toISOString(); return c; };
  const { result, unmount } = await open(reads({ conversations: ref([since("a", 90), since("b", 3600)]), cards: ref([wait(1, "site", new Date(Date.now() - 7200_000).toISOString())]) }));
  const drawn = () => ({ view: result.threadView.value, threads: result.threads.value, band: result.band.value, rows: new Map(result.threadView.value.groups.flatMap((g) => g.rows).map((r) => [r.key, r])) });
  const first = drawn();
  await tick(5000);
  const rested = drawn();
  assert.ok(rested.view === first.view && rested.threads === first.threads && rested.band === first.band, "five ticks, and nothing the page draws was made again");
  await tick(26_000);   // the first one's 1 min becomes 2 min
  const aged = drawn();
  assert.equal(aged.rows.get("a")!.minutes, 2);
  assert.deepEqual([...first.rows].filter(([key, row]) => aged.rows.get(key) !== row).map(([key]) => key), ["a"]);
  assert.equal(aged.band, first.band, "an age is no count");
  await unmount();
});
