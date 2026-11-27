import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, tick, startEach } from "../../../../test/composable.ts";
import { useBoardEvolution } from "./useBoardEvolution.ts";

startEach(import.meta.url);

type Detail = Parameters<typeof useBoardEvolution>[0];
const detail = () => ref({ board: { id: "prod" } } as never) as Detail;
const card = (id: number) => ({ id, title: `Carte ${id}`, state: "cadrage", asked_from: "board:prod" });
const listing = (...ids: number[]) => ({ cards: ids.map(card), total: ids.length, activity: Object.fromEntries(ids.map((i) => [i, { handler: `s-${i}`, handler_name: "Boulanger" }])), board_name: "", state_label: "" });
const SELF = { boards: [{ id: "sep3ey", name: "Medicis", is_self: true }], total: 1 };

test("the open requests of the board are read while its panel is open, and not before", async () => {
  gateway.on("GET /api/boards", SELF);
  gateway.on("GET /api/cards", listing(212, 209));
  const open = ref(false);
  const { result, unmount } = await mountComposable(() => useBoardEvolution(detail(), open));
  await settle();
  assert.equal(gateway.to("GET /api/cards").length, 0);
  open.value = true;
  await settle();
  assert.deepEqual(gateway.to("GET /api/cards")[0]!.query, { asked_from: "board:prod", open: true });
  assert.deepEqual(result.requests.value.map((c) => c.id), [212, 209]);
  await unmount();
});

test("without a board of its own nothing is offered and nothing is read", async () => {
  gateway.on("GET /api/boards", { boards: [], total: 0 });
  const open = ref(true);
  const { result, unmount } = await mountComposable(() => useBoardEvolution(detail(), open));
  await settle();
  assert.equal(result.available.value, false);
  assert.equal(gateway.to("GET /api/cards").length, 0);
  await unmount();
});

test("asking opens the card, shows its handler's conversation, and reads the requests again", async () => {
  gateway.on("GET /api/boards", SELF);
  gateway.on("GET /api/cards", listing(212));
  gateway.on("POST /api/cards/requests", { card: card(214), session: "s-214" });
  const open = ref(true);
  const { result, unmount } = await mountComposable(() => useBoardEvolution(detail(), open));
  await settle();
  result.begin();
  assert.equal(result.mode.value, "request");
  assert.equal(await result.ask("Une limite à 3", []), true);
  assert.deepEqual(gateway.to("POST /api/cards/requests")[0]!.body, { text: "Une limite à 3", files: [], asked_from: "board:prod" });
  assert.equal(result.mode.value, "card");
  assert.equal(result.shown.value?.card, 214);
  assert.equal(result.session.value, "s-214");
  assert.equal(result.waiting.value, false);
  assert.equal(gateway.to("GET /api/cards").length, 2);
  await unmount();
});

test("a handler that waits for its place is said waiting, and found once it has a session", async () => {
  gateway.on("GET /api/boards", SELF);
  let said = listing(212);
  gateway.on("GET /api/cards", () => said);
  gateway.on("POST /api/cards/requests", { card: card(214), session: "" });
  const open = ref(true);
  const { result, unmount } = await mountComposable(() => useBoardEvolution(detail(), open));
  await settle();
  await result.ask("Une limite", []);
  assert.equal(result.session.value, "");
  assert.equal(result.waiting.value, true);
  said = listing(212, 214);
  await tick(30_000);
  await settle();
  assert.equal(result.session.value, "s-214");
  assert.equal(result.waiting.value, false);
  await unmount();
});

test("a refusal is said and leaves the panel where it was", async () => {
  gateway.on("GET /api/boards", SELF);
  gateway.on("GET /api/cards", listing());
  gateway.on("POST /api/cards/requests", () => { throw gateway.failure(409, "Cette instance n'a pas de board à elle."); });
  const open = ref(true);
  const { result, unmount } = await mountComposable(() => useBoardEvolution(detail(), open));
  await settle();
  result.begin();
  assert.equal(await result.ask("Une limite", []), false);
  assert.match(result.asking.failure.value, /pas de board/);
  assert.equal(result.mode.value, "request");
  await unmount();
});

test("picking a request shows its conversation; leaving goes back to the steward's", async () => {
  gateway.on("GET /api/boards", SELF);
  gateway.on("GET /api/cards", listing(212, 209));
  const open = ref(true);
  const { result, unmount } = await mountComposable(() => useBoardEvolution(detail(), open));
  await settle();
  result.pick(result.requests.value[1]!);
  assert.equal(result.mode.value, "card");
  assert.equal(result.session.value, "s-209");
  result.leave();
  assert.equal(result.mode.value, "talk");
  assert.equal(result.session.value, "");
  await unmount();
});

test("what is said to a request's handler goes through its card, with the files", async () => {
  gateway.on("GET /api/boards", SELF);
  gateway.on("GET /api/cards", listing(212));
  gateway.on("POST /api/cards/212/handler", { outcome: "queued" });
  const open = ref(true);
  const { result, unmount } = await mountComposable(() => useBoardEvolution(detail(), open));
  await settle();
  result.pick(result.requests.value[0]!);
  assert.equal(await result.say("Et pour la colonne Test ?", []), true);
  assert.deepEqual(gateway.to("POST /api/cards/212/handler")[0]!.body, { text: "Et pour la colonne Test ?", files: [] });
  assert.equal(gateway.to("POST /api/sessions/s-212/messages").length, 0);
  await unmount();
});

test("after a relief the panel reads the handler's session the activity gives now", async () => {
  gateway.on("GET /api/boards", SELF);
  let said = listing(212);
  gateway.on("GET /api/cards", () => said);
  const open = ref(true);
  const { result, unmount } = await mountComposable(() => useBoardEvolution(detail(), open));
  await settle();
  result.pick(result.requests.value[0]!);
  assert.equal(result.session.value, "s-212");
  said = { ...listing(212), activity: { 212: { handler: "s-new", handler_name: "Boulanger" } } };
  await tick(30_000);
  await settle();
  assert.equal(result.session.value, "s-new");
  await unmount();
});
