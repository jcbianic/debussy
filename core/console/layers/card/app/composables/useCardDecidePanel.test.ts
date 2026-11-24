import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, nuxt, settle, startEach } from "../../../../test/composable.ts";
import { detail, GROUPS } from "../../test/fixtures.ts";
import { useCardDecidePanel } from "./useCardDecidePanel.ts";

startEach(import.meta.url);

/** A card the brick lists as waiting for the Director on a board (`word`: `awaits` a verdict, `asks` an answer). */
const waiting = (id: number, word = "awaits", board = "self", since = `2026-11-09T10:0${id}:00Z`) => ({ card: { id, title: `Carte ${id}`, board }, word, since, late: false });
const lists = (...cards: ReturnType<typeof waiting>[]) => gateway.on("GET /api/cards/awaiting", { cards });
const OK = { decision: "validation", option: "ok", note: "" };

test("the panel is closed until the address asks for a card (?decide=), and reads nothing then", async () => {
  lists(waiting(1));
  const { result, unmount } = await mountComposable(() => useCardDecidePanel());
  assert.equal(result.open.value, false);
  assert.equal(gateway.calls.filter((c) => c.path.startsWith("/api/cards/") && c.path !== "/api/cards/awaiting").length, 0);
  await unmount();
});

test("the card asked for in the address is the one shown, with the verdict it awaits", async () => {
  gateway.on("GET /api/cards/1", detail());
  lists(waiting(1), waiting(2));
  nuxt.route.query = { decide: "1" };
  const { result, unmount } = await mountComposable(() => useCardDecidePanel());
  assert.equal(result.open.value, true);
  assert.equal(result.detail.value?.card.id, 1);
  assert.deepEqual(result.awaited.value.map((x) => x.id), ["validation"]);
  await unmount();
});

test("the next card is the first of the open card's board that awaits a verdict, the longest wait first, the open one left out", async () => {
  gateway.on("GET /api/cards/3", detail({ card: { ...detail().card, id: 3 } }));
  lists(waiting(9, "awaits", "autre"), waiting(5, "asks"), waiting(3), waiting(7), waiting(8));
  nuxt.route.query = { decide: "3" };
  const { result, unmount } = await mountComposable(() => useCardDecidePanel());
  assert.equal(result.next.value?.card.id, 7);   // not 9 (another board), not 5 (an answer is given on the card's page), not 3 (this one)
  assert.equal(result.remaining.value, 2);
  await unmount();
});

/** The card 1 as the gateway tells it: awaiting a verdict until the verdict is posted, then nothing. */
const decidable = (afterwards: Partial<ReturnType<typeof detail>> = { awaited: [] }) => {
  let decided = false;
  gateway.on("GET /api/cards/1", () => (decided ? detail(afterwards) : detail()));
  gateway.on("POST /api/cards/1/decisions", () => { decided = true; return { taken: {}, told: "" }; });
};

test("a verdict accepted on a card that awaits nothing more leads to the next card of the board, read before the address changes", async () => {
  decidable();
  const addressWhenRead: (string | string[] | undefined)[] = [];
  gateway.on("GET /api/cards/2", () => { addressWhenRead.push(nuxt.route.query.decide); return detail({ card: { ...detail().card, id: 2, title: "Carte 2" } }); });
  lists(waiting(1), waiting(2));
  nuxt.route.query = { decide: "1" };
  const { result, unmount } = await mountComposable(() => useCardDecidePanel());
  await settle();
  await result.decide(OK);
  assert.equal(addressWhenRead[0], "1");   // read ahead: the address had not changed yet
  assert.equal(nuxt.route.query.decide, "2");
  assert.equal(result.detail.value?.card.id, 2);   // never the old card under the new number, never « reading »
  assert.deepEqual(nuxt.toasts.map((t) => [t.id, t.title, t.actions?.map((a) => a.to)]), [["card-decide-verdict", "Validé sur #1", ["/cards/1"]]]);
  await unmount();
});

test("the card read again still awaits a decision: the panel stays on it, and the verdict is told", async () => {
  decidable({});   // awaits the same verdict again
  gateway.on("GET /api/cards/2", detail({ card: { ...detail().card, id: 2 } }));
  lists(waiting(1), waiting(2));
  nuxt.route.query = { decide: "1" };
  const { result, unmount } = await mountComposable(() => useCardDecidePanel());
  await result.decide(OK);
  await settle();
  assert.equal(nuxt.route.query.decide, "1");
  assert.deepEqual(nuxt.toasts.map((t) => t.title), ["Validé sur #1"]);
  await unmount();
});

test("the busy flag holds from the verdict to the next card's reading", async () => {
  decidable();
  let release = () => {};
  gateway.on("GET /api/cards/2", () => new Promise((r) => { release = () => r(detail({ card: { ...detail().card, id: 2 } })); }));
  lists(waiting(1), waiting(2));
  nuxt.route.query = { decide: "1" };
  const { result, unmount } = await mountComposable(() => useCardDecidePanel());
  await settle();
  assert.equal(result.busy.value, false);
  const done = result.decide(OK);
  assert.equal(result.busy.value, true);   // sending
  await settle();
  assert.equal(result.busy.value, true);   // reading the next card
  release();
  await done;
  assert.equal(result.busy.value, false);
  await unmount();
});

test("with no card left, the panel closes (the rest of the address kept) and a toast says nothing is left to decide, with the verdict", async () => {
  decidable();
  lists(waiting(1));
  nuxt.route.query = { decide: "1", q: "tri" };
  const { result, unmount } = await mountComposable(() => useCardDecidePanel());
  lists();   // once decided, it no longer awaits
  await result.decide(OK);
  await settle();
  assert.equal(result.open.value, false);
  assert.deepEqual({ ...nuxt.route.query }, { q: "tri" });
  assert.deepEqual(nuxt.toasts.map((t) => [t.title, t.description]), [["Plus rien à trancher sur ce board.", "Validé sur #1"]]);
  await unmount();
});

test("a verdict the core refuses stays on the card, and says why", async () => {
  gateway.on("GET /api/cards/1", detail());
  gateway.on("POST /api/cards/1/decisions", () => { throw gateway.failure(409, "le verdict est déjà pris"); });
  lists(waiting(1), waiting(2));
  nuxt.route.query = { decide: "1" };
  const { result, unmount } = await mountComposable(() => useCardDecidePanel());
  await result.decide(OK);
  await settle();
  assert.equal(result.deciding.failure.value, "le verdict est déjà pris");
  assert.equal(nuxt.route.query.decide, "1");
  assert.deepEqual(nuxt.toasts, []);
  assert.equal(gateway.to("GET /api/cards/2").length, 0);
  await unmount();
});

test("« Carte suivante » shows the next one without deciding; a card opened is not offered again as its own next", async () => {
  gateway.on("GET /api/cards/1", detail());
  gateway.on("GET /api/cards/2", detail({ card: { ...detail().card, id: 2 } }));
  lists(waiting(1), waiting(2));
  nuxt.route.query = { decide: "1" };
  const { result, unmount } = await mountComposable(() => useCardDecidePanel());
  result.skip();
  await settle();
  assert.equal(nuxt.route.query.decide, "2");
  assert.equal(result.next.value?.card.id, 1);
  await unmount();
});

test("closing the panel takes ?decide= off the address and keeps the rest of it", async () => {
  gateway.on("GET /api/cards/1", detail());
  lists(waiting(1));
  nuxt.route.query = { decide: "1", q: "tri" };
  const { result, unmount } = await mountComposable(() => useCardDecidePanel());
  result.open.value = false;
  assert.deepEqual({ ...nuxt.route.query }, { q: "tri" });
  await unmount();
});

test("a pill or a tile opens the panel on a card: show(id) writes it in the address, ", async () => {
  gateway.on("GET /api/cards/4", detail());
  lists(waiting(4));
  const { result, unmount } = await mountComposable(() => useCardDecidePanel());
  result.show(4);
  assert.equal(nuxt.route.query.decide, "4");
  assert.deepEqual(nuxt.toasts, []);
  await unmount();
});

test("the texts read are those of the markdown and text pieces of the whole card, each once; a piece drawn as a link or as images is not read", async () => {
  const filed = (id: number, type: string, name: string) => ({ ...detail().awaited[0]!.deposits[0]!, id, type, name });
  const shelf = (type: string, form: string, deposit: ReturnType<typeof filed>) => ({ ...GROUPS[0]!.types[0]!, type, form, versions: [{ ...GROUPS[0]!.types[0]!.versions[0]!, n: 1, deposits: [deposit] }] });
  const groups = [{ label: "Cadrage", types: [shelf("framing", "file", filed(5, "framing", "cadrage.md")), shelf("plan", "file", filed(6, "plan", "plan.md")), shelf("notes", "file", filed(7, "notes", "notes.txt")), shelf("demo", "captures", filed(8, "demo", "avant.png")), shelf("archi", "file", filed(9, "archi", "archi.png")), shelf("proto", "prototype", filed(10, "proto", "proto.html"))] }];
  gateway.on("GET /api/cards/1", detail({ groups, awaited: [{ ...detail().awaited[0]!, deposits: [filed(5, "framing", "cadrage.md")] }] }));
  gateway.on("GET /api/cards/1/artifacts/5", "# Le cadrage");
  gateway.on("GET /api/cards/1/artifacts/6", "# Le plan");
  gateway.on("GET /api/cards/1/artifacts/7", "Notes");
  lists(waiting(1));
  nuxt.route.query = { decide: "1" };
  const { result, unmount } = await mountComposable(() => useCardDecidePanel());
  await settle();
  assert.deepEqual(result.pieces.value.map((p) => p.deposit.id), [5, 6, 7, 8, 9, 10]);
  assert.deepEqual(result.texts.value, { 5: "# Le cadrage", 6: "# Le plan", 7: "Notes" });
  assert.deepEqual(gateway.calls.map((c) => c.path).filter((p) => p.includes("/artifacts/")).sort(), ["/api/cards/1/artifacts/5", "/api/cards/1/artifacts/6", "/api/cards/1/artifacts/7"]);
  await unmount();
});

test("« Geler » freezes the card, then moves on to the next one, and a toast says it", async () => {
  gateway.on("GET /api/cards/1", detail());
  gateway.on("GET /api/cards/2", detail({ card: { ...detail().card, id: 2 } }));
  gateway.on("POST /api/cards/1/pause", {});
  lists(waiting(1), waiting(2));
  nuxt.route.query = { decide: "1" };
  const { result, unmount } = await mountComposable(() => useCardDecidePanel());
  await settle();
  await result.freeze();
  await settle();
  assert.deepEqual(gateway.to("POST /api/cards/1/pause").map((c) => c.body), [{ reason: "" }]);
  assert.equal(nuxt.route.query.decide, "2");
  assert.deepEqual(nuxt.toasts.map((t) => [t.title, t.actions?.map((a) => a.to)]), [["Carte #1 gelée", ["/cards/1"]]]);
  await unmount();
});

test("« Geler » on the last card to decide closes the panel", async () => {
  gateway.on("GET /api/cards/1", detail());
  gateway.on("POST /api/cards/1/pause", {});
  lists(waiting(1));
  nuxt.route.query = { decide: "1", q: "tri" };
  const { result, unmount } = await mountComposable(() => useCardDecidePanel());
  await settle();
  lists();
  await result.freeze();
  await settle();
  assert.equal(result.open.value, false);
  assert.deepEqual({ ...nuxt.route.query }, { q: "tri" });
  assert.deepEqual(nuxt.toasts.map((t) => t.title), ["Carte #1 gelée"]);
  await unmount();
});

test("a freeze the core refuses stays on the card, says why, and the busy flag falls", async () => {
  gateway.on("GET /api/cards/1", detail());
  gateway.on("POST /api/cards/1/pause", () => { throw gateway.failure(409, "carte 1 archivée"); });
  lists(waiting(1), waiting(2));
  nuxt.route.query = { decide: "1" };
  const { result, unmount } = await mountComposable(() => useCardDecidePanel());
  await settle();
  await result.freeze();
  await settle();
  assert.equal(result.failure.value, "carte 1 archivée");
  assert.equal(result.busy.value, false);
  assert.equal(nuxt.route.query.decide, "1");
  assert.deepEqual(nuxt.toasts, []);
  await unmount();
});
