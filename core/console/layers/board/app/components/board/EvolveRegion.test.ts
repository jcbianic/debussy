// The region of a board's evolution (card 669, ADR 0104 D3) on the fake gateway, around its « ⋯ » menu: the free request and the board's open ones.
import { test } from "node:test";
import assert from "node:assert/strict";
import { h, nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { gateway, nuxt, settle, startEach, tick } from "../../../../../test/composable.ts";
import { useState } from "../../../../../test/nuxt.ts";
import EvolveRegion from "./EvolveRegion.vue";
import More from "./More.vue";

startEach(import.meta.url);

const request = (id: number, title: string) => ({ id, title, state: "go", state_label: "En attente du Go" });
const listing = (...cards: ReturnType<typeof request>[]) => ({ cards, total: cards.length });

const stats = (delivered = 40, failed = 24) => () => gateway.on("GET /api/cards/board/flux/stats", { board: "flux", delivered, failed });

/** The region around the menu, as a page draws it; the instance has a board of its own unless `own` is null. */
async function page(o: { own?: null; post?: boolean; ended?: number } = {}) {
  stats(o.ended ?? 40, o.ended === 0 ? 0 : 24)();
  useState<string | null>("evolution-board", () => null).value = o.own === null ? null : "Medicis";
  const drawn = await mount(EvolveRegion, { id: "flux", name: "Flux", post: o.post ?? false }, {
    default: ({ evolution, opened, begin }: never & Record<string, never>) => h(More, { configurable: false, to: "/", evolution, onOpened: opened, onEvolve: begin }),
  });
  const press = async (selector: string) => { (drawn.find(selector) as HTMLElement).click(); await settle(); };
  return { ...drawn, press };
}
const write = async (find: (s: string) => Element | null, text: string) => {
  const field = find("[data-test=ask-evolution] textarea") as HTMLTextAreaElement;
  field.value = text;
  field.dispatchEvent(new Event("input"));
  await nextTick();
};
const send = async (find: (s: string) => Element | null) => {
  find("[data-test=ask-evolution-composer]")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", ctrlKey: true, bubbles: true }));
  await settle();
};

test("nothing is read until the menu opens", async () => {
  gateway.on("GET /api/cards", () => listing());
  const { press } = await page();
  await settle();
  await tick(60_000);
  assert.equal(gateway.calls.length, 0);
  await press("[data-test=board-more]");
  assert.deepEqual(gateway.to("GET /api/cards").map((c) => c.query), [{ asked_from: "board:flux", open: true }]);
});

test("669:C2 the request is posted as asked from this board, then leads to the card made", async () => {
  gateway.on("GET /api/cards", () => listing());
  gateway.on("POST /api/cards/requests", { card: { id: 813 }, session: "" });
  const { find, press } = await page();
  await press("[data-test=board-more]");
  await press("[data-test=board-evolve-ask]");
  assert.match(find("[data-test=ask-evolution-to]")!.textContent!, /Medicis[\s\S]*Flux/);
  await write(find, "Une seule question par tour");
  await send(find);
  assert.deepEqual(gateway.to("POST /api/cards/requests")[0]!.body, { text: "Une seule question par tour", files: [], asked_from: "board:flux" });
  assert.deepEqual(nuxt.navigations, ["/cards/813?vue=echange"]);
});

test("669:C6 an open request is listed with its way to its card, and gone once the next answer has it no more", async () => {
  let open = [request(804, "Pas de Preuve")];
  gateway.on("GET /api/cards", () => listing(...open));
  const { find, press } = await page();
  await press("[data-test=board-more]");
  assert.equal(find("[data-test=board-requests] a")!.getAttribute("href"), "/cards/804");
  open = [];
  await tick(60_000);
  assert.equal(find("[data-test=board-requests]"), null);
});

test("the dialog recalls the requests already open, each a way to its card", async () => {
  gateway.on("GET /api/cards", () => listing(request(804, "Pas de Preuve")));
  const { find, press } = await page();
  await press("[data-test=board-more]");
  await press("[data-test=board-evolve-ask]");
  const chip = find("[data-test=board-evolve-open] a")!;
  assert.deepEqual([chip.getAttribute("href"), chip.getAttribute("title"), chip.textContent!.replace(/\s+/g, " ").trim()], ["/cards/804", "Pas de Preuve", "804 En attente du Go"]);
});

test("a refusal keeps the dialog, its text and says why", async () => {
  gateway.on("GET /api/cards", () => listing());
  gateway.on("POST /api/cards/requests", () => { throw gateway.failure(409, "Le board de l'instance n'existe pas."); });
  const { find, press } = await page();
  await press("[data-test=board-more]");
  await press("[data-test=board-evolve-ask]");
  await write(find, "Limite à 3");
  await send(find);
  assert.equal((find("[data-test=ask-evolution] textarea") as HTMLTextAreaElement).value, "Limite à 3");
  assert.match(find("[data-test=ask-evolution]")!.textContent!, /n'existe pas/);
  assert.deepEqual(nuxt.navigations, []);
});

for (const [where, o] of [["a post's board", { post: true }], ["an instance with no board of its own", { own: null }]] as const) {
  test(`${where}: the menu is as it was, and nothing is read`, async () => {
    const { find, press } = await page(o);
    await press("[data-test=board-more]");
    assert.equal(find("[data-test=board-evolve-ask]"), null);
    assert.equal(gateway.calls.length, 0);
  });
}

test("669:C3 the last ten cards are asked with no text, then the Director is led to the card made", async () => {
  gateway.on("GET /api/cards", () => listing());
  gateway.on("POST /api/cards/requests", { card: { id: 814 }, session: "" });
  const { find, press } = await page();
  await press("[data-test=board-more]");
  await press("[data-test=board-evolve-learn]");
  assert.match(find("[data-test=board-learn]")!.textContent!, /Medicis[\s\S]*Flux[\s\S]*sur 64 terminées/);
  find("[data-test=board-learn]")!.closest("form")!.dispatchEvent(new Event("submit"));
  await settle();
  assert.deepEqual(gateway.to("POST /api/cards/requests")[0]!.body, { text: "", files: [], asked_from: "board:flux", last: 10 });
  assert.deepEqual(nuxt.navigations, ["/cards/814?vue=echange"]);
});

test("no ended card: the entry says why, and a press opens nothing", async () => {
  gateway.on("GET /api/cards", () => listing());
  const { find, press } = await page({ ended: 0 });
  await press("[data-test=board-more]");
  const entry = find("[data-test=board-evolve-learn]")!;
  assert.deepEqual([entry.getAttribute("aria-disabled"), entry.textContent!.includes("Aucune carte terminée")], ["true", true]);
  await press("[data-test=board-evolve-learn]");
  assert.ok(find("[data-test=board-more-menu]"), "nothing was asked of the region: the menu stays");
});

test("the menu reads the requests with the cards, and the board's figures on a slow tick: once a minute", async () => {
  gateway.on("GET /api/cards", () => listing());
  const { press } = await page();
  await press("[data-test=board-more]");
  const reads = () => [gateway.to("GET /api/cards").length, gateway.to("GET /api/cards/board/flux/stats").length];
  await tick(10_000);
  assert.deepEqual(reads(), [6, 1]);
  await tick(50_000);
  assert.equal(reads()[1], 2);
});

test("a board whose figures are refused still lists its open requests", async () => {
  gateway.on("GET /api/cards", () => listing(request(804, "Pas de Preuve")));
  const { find, press } = await page();
  gateway.on("GET /api/cards/board/flux/stats", () => { throw gateway.failure(409, "La définition du board ne se lit plus."); });
  await press("[data-test=board-more]");
  assert.ok(find("[data-test=board-requests] a"));
});
