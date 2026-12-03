import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, nuxt, tick, startEach } from "../../../../test/composable.ts";
import { CHANGES, SOURCE } from "../../test/fixtures.ts";
import { cardChangeKey } from "../utils/cardReview.ts";
import { useCardDiff } from "./useCardDiff.ts";

startEach(import.meta.url);

const read = (files: typeof CHANGES, sources: unknown[] = [SOURCE]) => gateway.on("GET /api/cards/42/diff", { card: 42, branch: files.length ? "card-42" : "", files, sources });
const keyOf = (i: number) => cardChangeKey(CHANGES[i]!);

test("the first file is open by default, a choice replaces it, and the steps stop at the ends", async () => {
  read(CHANGES);
  const { result, unmount } = await mountComposable(() => useCardDiff(() => "42", () => true, () => 0));
  await tick(0);
  assert.equal(result.selected.value?.path, "core/tri.py");
  result.step(-1);
  assert.equal(result.selected.value?.path, "core/tri.py");
  result.step(1);
  assert.equal(result.selected.value?.path, "notes.md");
  result.step(1);
  assert.equal(result.selected.value?.path, "notes.md");
  result.select(keyOf(0));
  assert.equal(result.selected.value?.path, "core/tri.py");
  await unmount();
});

test("the chosen file stays open when the diff is read again while it is there, else the first is", async () => {
  read(CHANGES);
  const moved = ref(0);
  const { result, unmount } = await mountComposable(() => useCardDiff(() => "42", () => true, () => moved.value));
  await tick(0);
  result.select(keyOf(1));
  moved.value = 1;
  await tick(0);
  assert.equal(gateway.to("GET /api/cards/42/diff").length, 2);
  assert.equal(result.selected.value?.path, "notes.md");
  read([CHANGES[0]!]);
  moved.value = 2;
  await tick(0);
  assert.equal(result.selected.value?.path, "core/tri.py");
  await unmount();
});

test("nothing is chosen while nothing is read, and another card starts again from its first file", async () => {
  read(CHANGES);
  gateway.on("GET /api/cards/43/diff", { card: 43, branch: "card-43", files: [CHANGES[1]!, CHANGES[0]!], sources: [] });
  const id = ref("42");
  const open = ref(false);
  const { result, unmount } = await mountComposable(() => useCardDiff(() => id.value, () => open.value, () => 0));
  await tick(0);
  const path = () => result.selected.value?.path;
  assert.equal(result.selected.value?.path, "core/tri.py", "read once whatever the tab: the course's warning needs it");
  open.value = true;
  await tick(0);
  result.select(keyOf(1));
  id.value = "43";
  await tick(0);
  assert.equal(path(), "notes.md");  
  result.select(keyOf(0));
  id.value = "42";
  await tick(0);
  assert.equal(path(), "core/tri.py", "card 42 again: its first, not the choice made on 43");
  await unmount();
});

test("the diff is read once when the page opens, whatever the tab, and again after a move only while the Diff tab is open, once more when it opens", async () => {
  read(CHANGES);
  const moved = ref(0);
  const open = ref(false);
  const { result, unmount } = await mountComposable(() => useCardDiff(() => "42", () => open.value, () => moved.value));
  await tick(0);
  const reads = () => gateway.to("GET /api/cards/42/diff").length;
  assert.equal(reads(), 1);
  moved.value = 1;
  await tick(0);
  assert.equal(reads(), 1, "the tab is shut: a move reads nothing");
  open.value = true;
  await tick(0);
  assert.equal(reads(), 2, "opened after a move: read again");
  open.value = false;
  await tick(0);
  open.value = true;
  await tick(0);
  assert.equal(reads(), 2, "nothing moved: opening reads nothing");
  moved.value = 2;
  await tick(0);
  assert.equal(reads(), 3);
  await result.read();
  assert.equal(reads(), 4, "`read` is the page's to ask");
  await unmount();
});

test("what each repository was read on is kept", async () => {
  read(CHANGES, [{ ...SOURCE, missing: "base" }]);
  const { result, unmount } = await mountComposable(() => useCardDiff(() => "42", () => false, () => 0));
  await tick(0);
  assert.deepEqual(result.sources.value.map((x) => x.missing), ["base"]);
  await unmount();
});

test("the branch read is kept, empty when the card has none", async () => {
  read([]);
  const { result, unmount } = await mountComposable(() => useCardDiff(() => "42", () => true, () => 0));
  await tick(0);
  assert.equal(result.branch.value, "");
  assert.deepEqual(result.files.value, []);
  await unmount();
});

const C1 = { path: "core/tri.py", line: 5, side: "new" as const, text: "un" };
const C2 = { path: "notes.md", line: 1, side: "new" as const, text: "deux" };
const store = new Map<string, string>();
/** This file's own storage, put in place by each test that reads it: other files of the one process put theirs in place too. */
const keep = () => Object.defineProperty(globalThis, "sessionStorage", { configurable: true, value: {
  getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => { store.set(k, v); }, removeItem: (k: string) => { store.delete(k); },
} });
const queued = (card = "42") => JSON.parse(store.get(`debussy:card:${card}:review`) ?? "[]");

test("queuing, rewording and taking back comments asks the gateway for nothing, and sessionStorage keeps them for this card alone", async () => {
  store.clear();
  keep();
  read(CHANGES);
  const { result, unmount } = await mountComposable(() => useCardDiff(() => "42", () => true, () => 0));
  await tick(0);
  result.enqueue(C1);
  result.enqueue(C2);
  result.enqueue({ ...C2, line: 2 });
  result.amend(1, "deux bis");
  result.discard(2);
  await tick(0);
  assert.deepEqual(result.queue.value.map((c) => c.text), ["un", "deux bis"]);
  assert.deepEqual(queued().map((c: { text: string }) => c.text), ["un", "deux bis"]);
  assert.deepEqual(queued("43"), []);
  assert.equal(gateway.calls.filter((c) => c.method !== "GET").length, 0, "nothing before « Envoyer »");
  await unmount();
});

test("a queue kept by a reload is read back, and another card starts with its own", async () => {
  store.clear();
  keep();
  store.set("debussy:card:42:review", JSON.stringify([C1, { nope: 1 }]));
  store.set("debussy:card:43:review", "not json");
  read(CHANGES);
  gateway.on("GET /api/cards/43/diff", { card: 43, branch: "card-43", files: CHANGES, sources: [] });
  const id = ref("42");
  const { result, unmount } = await mountComposable(() => useCardDiff(() => id.value, () => true, () => 0));
  await tick(0);
  assert.deepEqual(result.queue.value, [{ ...C1, pull: 0 }], "a queue kept before card 319 is on the default read");
  id.value = "43";
  await tick(0);
  assert.deepEqual(result.queue.value, []);
  assert.deepEqual(queued("42"), [{ ...C1, pull: 0 }]);
  await unmount();
});

test("sending puts the whole queue in one request, then empties it and the storage, and reads the diff again", async () => {
  store.clear();
  keep();
  read(CHANGES);
  gateway.on("POST /api/cards/42/review", { count: 2, told: "ok", why: "" });
  const { result, unmount } = await mountComposable(() => useCardDiff(() => "42", () => true, () => 0));
  await tick(0);
  result.enqueue(C1);
  result.enqueue(C2);
  assert.equal(await result.send(), true);
  await tick(0);
  assert.deepEqual(gateway.to("POST /api/cards/42/review").map((c) => c.body), [[C1, C2]]);
  assert.deepEqual(result.queue.value, []);
  assert.equal(store.has("debussy:card:42:review"), false);
  assert.equal(gateway.to("GET /api/cards/42/diff").length, 2);
  await unmount();
});

test("a refused batch keeps the queue and its storage and says why; an empty queue sends nothing", async () => {
  store.clear();
  keep();
  read(CHANGES);
  gateway.on("POST /api/cards/42/review", () => { throw gateway.failure(422, "Le fichier n'est pas dans le diff"); });
  const { result, unmount } = await mountComposable(() => useCardDiff(() => "42", () => true, () => 0));
  await tick(0);
  assert.equal(await result.send(), false);
  assert.equal(gateway.to("POST /api/cards/42/review").length, 0);
  result.enqueue(C1);
  assert.equal(await result.send(), false);
  await tick(0);
  assert.match(result.sendFailure.value, /pas dans le diff/);
  assert.deepEqual(result.queue.value, [C1]);
  assert.deepEqual(queued(), [C1]);
  await unmount();
});

test("a queued comment keeps its files in the page and not in the storage; reworded, it keeps them; sent, they go as uploads in one batch", async () => {
  store.clear();
  keep();
  read(CHANGES);
  gateway.on("POST /api/cards/42/review", { count: 2, told: "ok", why: "" });
  const { result, unmount } = await mountComposable(() => useCardDiff(() => "42", () => true, () => 0));
  await tick(0);
  const photo = new File(["bonjour"], "photo.png");
  result.enqueue({ ...C1, files: [photo] });
  result.enqueue(C2);
  result.amend(0, "un bis");
  await tick(0);
  assert.deepEqual(result.queue.value[0]!.files, [photo]);
  assert.deepEqual(queued(), [{ ...C1, text: "un bis" }, C2]);   // the browser keeps no file
  result.amend(1, "deux bis", [photo]);
  assert.deepEqual(result.queue.value[1]!.files, [photo]);
  assert.equal(await result.send(), true);
  const upload = { name: "photo.png", data: "Ym9uam91cg==" };
  assert.deepEqual(gateway.to("POST /api/cards/42/review").at(-1)!.body, [{ ...C1, text: "un bis", files: [upload] }, { ...C2, text: "deux bis", files: [upload] }]);
  await unmount();
});

test("a range in the queue is kept, reloaded and sent as it was, with its end_line; a queue from before ranges still reads", async () => {
  store.clear();
  keep();
  read(CHANGES);
  gateway.on("POST /api/cards/42/review", { count: 2, told: "ok", why: "" });
  const R = { path: "core/tri.py", line: 4, end_line: 6, side: "new" as const, text: "plage" };
  const { result, unmount } = await mountComposable(() => useCardDiff(() => "42", () => true, () => 0));
  await tick(0);
  result.enqueue(R);
  result.enqueue(C1);
  await tick(0);
  assert.deepEqual(queued()[0], R);
  assert.equal("end_line" in queued()[1], false, "a single line keeps no end_line");
  await unmount();
  const again = await mountComposable(() => useCardDiff(() => "42", () => true, () => 0));
  await tick(0);
  assert.deepEqual(again.result.queue.value, [{ ...R, pull: 0 }, { ...C1, pull: 0 }]);
  assert.equal(await again.result.send(), true);
  assert.deepEqual(gateway.to("POST /api/cards/42/review").map((c) => c.body), [[{ ...R, pull: 0 }, { ...C1, pull: 0 }]]);
  await again.unmount();
});

test("a hunk move goes to the next file's first hunk and the diff is told what to bring, at the end it stays", async () => {
  read(CHANGES);
  const { result, unmount } = await mountComposable(() => useCardDiff(() => "42", () => true, () => 0));
  await tick(0);
  const focus = () => result.reading.value.focus;
  assert.equal(focus(), null);
  result.hunk(1);   // one hunk in tri.py: on to notes.md
  assert.equal(result.selected.value?.path, "notes.md");
  assert.deepEqual(focus(), { path: "notes.md", row: 0, seq: 1, flash: null });
  result.hunk(1);   // the last file, the last hunk: nothing moves
  assert.equal(result.selected.value?.path, "notes.md");
  assert.equal(focus()?.seq, 1);
  await unmount();
});

test("a comment move comes back as a toast, « Commentaire k/n » or « Aucun commentaire »", async () => {
  read(CHANGES);
  const { result, unmount } = await mountComposable(() => useCardDiff(() => "42", () => true, () => 0));
  await tick(0);
  result.note(1);
  assert.match(nuxt.toasts.at(-1)?.title ?? "", /Aucun commentaire/);
  result.enqueue({ path: "notes.md", line: 2, side: "new", text: "q" });
  await tick(0);
  result.note(1);
  assert.equal(result.selected.value?.path, "notes.md");
  assert.match(nuxt.toasts.at(-1)?.title ?? "", /Commentaire 1\/1/);
  await unmount();
});

test("the pull request in the address is the one read: ?pull=7 asks for 7, a change of address reads again, a bad value reads the default", async () => {
  read(CHANGES);
  nuxt.route.query = { pull: "7" };
  const { result, unmount } = await mountComposable(() => useCardDiff(() => "42", () => true, () => 0));
  await tick(0);
  assert.equal(gateway.to("GET /api/cards/42/diff").at(-1)!.query?.pull, 7);
  nuxt.route.query = { pull: "9" };
  await tick(0);
  assert.equal(gateway.to("GET /api/cards/42/diff").at(-1)!.query?.pull, 9);
  nuxt.route.query = { pull: "abc" };
  await tick(0);
  assert.equal(gateway.to("GET /api/cards/42/diff").at(-1)!.query?.pull, undefined);
  assert.ok(result.files.value);
  await unmount();
  nuxt.route.query = {};
});

test("the tab's mark is the default read's, even when the page opens on ?pull= (card 319)", async () => {
  gateway.on("GET /api/cards/42/diff", (call: { query?: Record<string, unknown> }) => ({ card: 42, branch: "card-42", files: call.query?.pull === 7 ? [CHANGES[1]!] : CHANGES, sources: [] }));
  nuxt.route.query = { pull: "7" };
  const { result, unmount } = await mountComposable(() => useCardDiff(() => "42", () => true, () => 0));
  await tick(0);
  assert.deepEqual(result.files.value!.map((f) => f.path), ["notes.md"]);
  assert.equal(result.mark.value?.count, CHANGES.length);
  await unmount();
  nuxt.route.query = {};
});

test("a read that came back late does not replace the one asked last", async () => {
  const late = Promise.withResolvers<unknown>();
  gateway.on("GET /api/cards/42/diff", async (call: { query?: Record<string, unknown> }) => (call.query?.pull === 7 ? late.promise : { card: 42, branch: "card-42", files: [CHANGES[1]!], sources: [] }));
  nuxt.route.query = { pull: "7" };
  const { result, unmount } = await mountComposable(() => useCardDiff(() => "42", () => true, () => 0));
  nuxt.route.query = {};
  await tick(0);
  late.resolve({ card: 42, branch: "card-42", files: [CHANGES[0]!], sources: [] });
  await tick(0);
  assert.deepEqual(result.files.value!.map((f) => f.path), ["notes.md"]);
  await unmount();
});

test("a comment queued on a pull request is sent with it, as it was queued: back on the pull 7 after a reload (card 319)", async () => {
  store.clear();
  keep();
  read(CHANGES);
  gateway.on("POST /api/cards/42/review", { count: 2, told: "ok", why: "" });
  const { result, unmount } = await mountComposable(() => useCardDiff(() => "42", () => true, () => 0));
  await tick(0);
  result.enqueue({ ...C1, pull: 7 });
  result.enqueue(C2);
  await tick(0);
  assert.deepEqual(queued().map((c: { pull?: number }) => c.pull), [7, undefined]);
  assert.equal(await result.send(), true);
  assert.deepEqual(gateway.to("POST /api/cards/42/review").map((c) => c.body), [[{ ...C1, pull: 7 }, C2]]);
  await unmount();
});
