// The region of a lot's cards (card 598, ADR 0104 D3) on the fake gateway: the board's own read of its cards under `?lot=`, shown by column then by state, no second kanban.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach, tick } from "../../../../../test/composable.ts";
import LotCardsRegion from "./LotCardsRegion.vue";

startEach(import.meta.url);

const placed = (id: number, title: string, extra: Record<string, unknown> = {}) => ({ card: { id, board: "flux", title, state: "doing", lot: "1.9.0" }, awaited: [], outcome: "", out: [], held: [], waiting: [], answered: [], title_provisional: false, activity: {}, ...extra });
const at = (state: string, label: string, cards: ReturnType<typeof placed>[], extra: Record<string, unknown> = {}) => ({ state, label, cards, end: "", fold: false, grouped: 0, start: false, total: cards.length, ...extra });
const read = () => ({
  board: "flux", open: 5, splits: [], state_lines: {},
  columns: [
    { id: "build", label: "Construire", count: 4, drain: false,
      states: [at("doing", "En cours", [placed(10, "Faire la page", { awaited: [{}] }), placed(11, "Brancher la bande")], { grouped: 1 }), at("review", "En revue", [placed(14, "Relire")])],
      groups: [{ parent: 7, here: 1, cards: [placed(12, "Sous-carte du 7")] }] },
    { id: "ship", label: "Livrer", count: 7, drain: false,
      states: [at("done", "Livrée", [placed(20, "Vieille carte", { outcome: "delivered" })], { end: "delivered", total: 6 })], groups: [] },
  ],
});
const text = (e: Element) => e.textContent!.replace(/\s+/g, " ").trim();

test("598:C2 it reads the board's cards under the same ?lot= as the board's page, and its own key", async () => {
  gateway.on("GET /api/cards/board/flux", read);
  await mount(LotCardsRegion, { board: "flux", lot: "1.9.0" });
  await settle();
  assert.deepEqual(gateway.to("GET /api/cards/board/flux").map((c) => c.query), [{ lot: "1.9.0" }]);
});

test("598:C2 it groups by column then by state, and each card links to its page", async () => {
  gateway.on("GET /api/cards/board/flux", read);
  const { find, findAll } = await mount(LotCardsRegion, { board: "flux", lot: "1.9.0" });
  await settle();
  assert.deepEqual(findAll("[data-test=lot-column]").map((c) => c.getAttribute("data-column")), ["build", "ship"]);
  const build = find("[data-column=build]")!;
  assert.deepEqual([...build.querySelectorAll("[data-test=lot-state]")].map((s) => s.getAttribute("data-state")), ["doing", "review"]);
  const links = [...build.querySelectorAll("a[data-test=lot-card]")].map((a) => [a.getAttribute("href"), text(a)]);
  assert.deepEqual(links.map((l) => l[0]), ["/cards/10", "/cards/11", "/cards/14", "/cards/12"]);
  assert.match(links[0]![1]!, /Faire la page/);
});

test("598:C2 a card that waits for the Director and a delivered one are marked, from what the read says", async () => {
  gateway.on("GET /api/cards/board/flux", read);
  const { find } = await mount(LotCardsRegion, { board: "flux", lot: "1.9.0" });
  await settle();
  assert.match(text(find("a[href='/cards/10']")!), /vous attend/i);
  assert.doesNotMatch(text(find("a[href='/cards/11']")!), /vous attend/i);
  assert.match(text(find("a[href='/cards/20']")!), /livrée/i);
});

test("598:C2 the sub-cards of a group are listed under their parent, and the count of the column counts them", async () => {
  gateway.on("GET /api/cards/board/flux", read);
  const { find } = await mount(LotCardsRegion, { board: "flux", lot: "1.9.0" });
  await settle();
  const group = find("[data-test=lot-group]")!;
  assert.match(text(group), /n° 7/);
  assert.ok(group.querySelector("a[href='/cards/12']"));
  assert.match(text(find("[data-column=build] summary")!), /4/);
});

test("598:C2 an end column gives its first cards, and a link to the board's page of that state under the same lot for the rest", async () => {
  gateway.on("GET /api/cards/board/flux", read);
  const { find } = await mount(LotCardsRegion, { board: "flux", lot: "1.9.0" });
  await settle();
  const more = find("[data-test=lot-more]") as HTMLAnchorElement;
  assert.equal(more.getAttribute("href"), "/boards/flux/cards?state=done&lot=1.9.0");
  assert.match(text(more), /6/);
});

test("598:C2 a lot with no card says so, and offers the board's page", async () => {
  gateway.on("GET /api/cards/board/flux", () => ({ ...read(), columns: [] }));
  const { find } = await mount(LotCardsRegion, { board: "flux", lot: "vide" });
  await settle();
  assert.ok(find("[data-test=lot-cards-none]"));
});

test("598:C2 « Voir sur le board » leads to the board's page filtered by the lot, name encoded once", async () => {
  gateway.on("GET /api/cards/board/flux", read);
  const { find } = await mount(LotCardsRegion, { board: "flux", lot: "Lot été 2" });
  await settle();
  assert.equal(find("[data-test=lot-on-board]")!.getAttribute("href"), "/boards/flux?lot=Lot+%C3%A9t%C3%A9+2");
});

test("635:C11 a card that arrived since the last read is marked, none at the first", async () => {
  let more = false;
  gateway.on("GET /api/cards/board/flux", () => {
    const r = read();
    if (more) r.columns[0]!.states[0]!.cards.push(placed(30, "Neuve"));
    return r;
  });
  const { find, findAll } = await mount(LotCardsRegion, { board: "flux", lot: "1.9.0" });
  await settle();
  assert.equal(findAll("a[data-new]").length, 0);
  more = true;
  await tick(30_000);
  assert.deepEqual(findAll("a[data-new]").map((a) => a.getAttribute("href")), ["/cards/30"]);
  assert.ok(find("a[href='/cards/10']"));
});
