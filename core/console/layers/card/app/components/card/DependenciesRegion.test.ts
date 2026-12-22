import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import { detail } from "../../../test/fixtures.ts";
import DependenciesRegion from "./DependenciesRegion.vue";

startEach(import.meta.url);

type Linked = ReturnType<typeof detail>["blocked_by"][number];
const linked = (id: number, more: Partial<Linked> = {}): Linked => ({ id, title: `Carte ${id}`, state: "validation", label: "À valider", archived: false, tone: "director", still: [], waited: true, by_director: false, ...more });
const links = () => detail({
  blocked_by: [linked(609), linked(605, { tone: "arrived", label: "Intégrée" })],
  blocks: [linked(621, { tone: "blocked", label: "Cadrage", still: [610] })],
});
const texts = (all: (s: string) => Element[], s: string) => all(s).map((e) => e.textContent!.replace(/\s+/g, " ").trim());
const click = (find: (s: string) => Element | null, s: string) => (find(s) as HTMLButtonElement).click();

test("641:C9 the card's page says what it waits for, how many arrived, and what it frees with what else that waits for", async () => {
  gateway.on("GET /api/cards/1", links);
  const { find, findAll } = await mount(DependenciesRegion, { card: "1" });
  await settle();
  assert.deepEqual(texts(findAll, ".rail-deps__head"), ["Attend 1/2", "Débloque 1"]);
  assert.deepEqual(texts(findAll, "[data-test=card-dep]"), ["609À validerCarte 609", "605IntégréeCarte 605", "621Cadrageattend aussi 610Carte 621"]);
  assert.deepEqual(findAll(".dep").map((e) => e.getAttribute("data-tone")), ["director", "arrived", "blocked"]);
  assert.equal(find(".dep")!.getAttribute("href"), "/cards/609");
});

test("641:C9 a closed card is said closed, an archived one archived", async () => {
  gateway.on("GET /api/cards/1", () => detail({ blocked_by: [linked(609, { tone: "failed", label: "Fermée" }), linked(610, { tone: "failed", archived: true })] }));
  const { findAll } = await mount(DependenciesRegion, { card: "1" });
  await settle();
  assert.deepEqual(texts(findAll, ".dep"), ["609Fermée", "610Archivée"]);
});

test("641:C9 a cross takes a link off, from the card that waits, and reads the page again", async () => {
  let now = links();
  gateway.on("GET /api/cards/1", () => now);
  gateway.on("POST /api/cards/1/block", () => { now = detail(); return {}; });
  gateway.on("POST /api/cards/621/block", () => ({}));
  const { find, findAll } = await mount(DependenciesRegion, { card: "1" });
  await settle();
  click(find, "[aria-label='Retirer le lien avec la carte 621']");
  await settle();
  assert.deepEqual(gateway.to("POST /api/cards/621/block").map((c) => c.body), [{ by: 1, on: false }]);
  click(find, "[aria-label='Retirer le lien avec la carte 609']");
  await settle();
  assert.deepEqual(gateway.to("POST /api/cards/1/block").map((c) => c.body), [{ by: 609, on: false }]);
  assert.equal(findAll("[data-test=card-dep]").length, 0);
});

test("641:C9 a refusal is said, and the link stays", async () => {
  gateway.on("GET /api/cards/1", links);
  gateway.on("POST /api/cards/1/block", () => { throw gateway.failure(409, "le Directeur a posé le lien, lui seul le retire"); });
  const { find, findAll } = await mount(DependenciesRegion, { card: "1" });
  await settle();
  click(find, "[aria-label='Retirer le lien avec la carte 609']");
  await settle();
  assert.match(find("[role=alert]")!.textContent!, /lui seul/);
  assert.equal(findAll("[data-test=card-dep]").length, 3);
});
