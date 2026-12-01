import { test } from "node:test";
import assert from "node:assert/strict";
import { deliveredShape, deliveredShapeQuery, deliveredTiles, deliveredFilter, deliveredQuery, passes, counts, deliveredDays, deliveredOptions, narrowDelivered, withReleases, releaseAxis, deliveredAxis, deliveredAxisQuery, deliveredLens, type BoardDelivered, type DeliveredCard } from "./boardDelivered.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const card = (id: number, theme: string) => ({ id, title: `Carte ${id}`, theme, type: "work", type_label: "Travail", state: "done", state_label: "Livrée", delivered_at: `2026-11-${10 + id}T12:00:00Z`, archived: false, parent: 0, asked_from: "" });
const view = (themes: [string, number][], cards: BoardDelivered["cards"] = []): BoardDelivered => ({
  board: "flux", board_name: "Flux", total: themes.reduce((n, [, c]) => n + c, 0), themes: themes.map(([theme, cards]) => ({ theme, cards })), cards, parents: [],
});

test("the tiles come in the order the domain gave, each with its name and its count, the cards with no theme under « Sans thème »", () => {
  const tiles = deliveredTiles(view([["La conversation", 2], ["Le quota", 1], ["", 3]]), FR_TONGUE);
  assert.deepEqual(tiles.map((t) => [t.theme, t.name, t.count]), [["La conversation", "La conversation", 2], ["Le quota", "Le quota", 1], ["", "Sans thème", 3]]);
});

test("each tile holds the cards of its theme, as the domain ordered them", () => {
  const cards = [card(4, "B"), card(3, ""), card(2, "A"), card(1, "B")];
  const tiles = deliveredTiles(view([["B", 2], ["A", 1], ["", 1]], cards), FR_TONGUE);
  assert.deepEqual(tiles.map((t) => t.cards.map((c) => c.id)), [[4, 1], [2], [3]]);
});

test("the eight tints of the skin go to the named themes in order, then the neutral; « Sans thème » is neutral", () => {
  const themes: [string, number][] = Array.from({ length: 10 }, (_, i) => [`T${i}`, 20 - i]);
  const tints = deliveredTiles(view([...themes, ["", 1]]), FR_TONGUE).map((t) => t.tint);
  assert.deepEqual(tints, ["red", "orange", "yellow", "green", "teal", "blue", "violet", "pink", "", "", ""]);
});

test("a board that delivered nothing has no tile", () => {
  assert.deepEqual(deliveredTiles(view([]), FR_TONGUE), []);
});

test("`?shape=` is read: the network by default on a wide screen, the islands on a narrow one, an odd value is the default", () => {
  assert.equal(deliveredShape({}, false), "network");
  assert.equal(deliveredShape({}, true), "islands");
  assert.equal(deliveredShape({ shape: "islands" }, false), "islands");
  assert.equal(deliveredShape({ shape: "network" }, true), "network");
  assert.equal(deliveredShape({ shape: ["islands"] }, false), "islands");
  assert.equal(deliveredShape({ shape: "cube" }, false), "network");
});

test("the shape is written only when it is not the one the screen would give", () => {
  assert.deepEqual(deliveredShapeQuery("network", false), {});
  assert.deepEqual(deliveredShapeQuery("islands", false), { shape: "islands" });
  assert.deepEqual(deliveredShapeQuery("islands", true), {});
  assert.deepEqual(deliveredShapeQuery("network", true), { shape: "network" });
});

// ── Filters: theme, period, type, mother (T2c) ──
const mk = (id: number, o: Partial<DeliveredCard> = {}): DeliveredCard => ({ ...card(id, ""), ...o });
const NONE = deliveredFilter({});
const board = (cards: DeliveredCard[], parents: BoardDelivered["parents"] = []): BoardDelivered => ({ ...view([]), total: cards.length, cards, parents });

test("the filter makes the round trip through the URL, and ignores what it does not know", () => {
  const f = deliveredFilter({ theme: "A,B", from: "2026-11-02", to: "2026-11-09", type: "work,fix", parent: "none,open", shape: "x" });
  assert.deepEqual(f, { themes: ["A", "B"], from: "2026-11-02", to: "2026-11-09", types: ["work", "fix"], parents: ["none", "open"], releases: [] });
  assert.deepEqual(deliveredFilter(deliveredQuery(f)), f);
  assert.deepEqual(deliveredQuery(NONE), {});
  assert.deepEqual(deliveredFilter({ parent: "weird,closed", from: "demain", to: "2026-13-45" }), { ...NONE, parents: ["closed"] });
});

test("choices of one filter are OR, filters among themselves are AND", () => {
  const v = board([mk(1, { theme: "A", type: "work" }), mk(2, { theme: "B", type: "work" }), mk(3, { theme: "A", type: "fix" }), mk(4, { theme: "C", type: "work" })]);
  const f = { ...NONE, themes: ["A", "B"], types: ["work"] };
  assert.deepEqual(v.cards.filter((c) => passes(c, v, f, "UTC")).map((c) => c.id), [1, 2]);
});

test("an option counts the cards that pass the other filters and that option", () => {
  const v = board([mk(1, { theme: "A", type: "work" }), mk(2, { theme: "B", type: "work" }), mk(3, { theme: "A", type: "fix" })]);
  const f = { ...NONE, themes: ["A"], types: ["work"] };
  assert.equal(counts(v, f, "theme", "B", "UTC"), 1);   // B and type work: card 2 (the theme filter itself is set aside)
  assert.equal(counts(v, f, "type", "fix", "UTC"), 1);  // A and fix: card 3
  assert.equal(counts(v, f, "type", "work", "UTC"), 1);
});

test("a range typed backwards is put in order", () => {
  assert.deepEqual(deliveredFilter({ from: "2026-11-09", to: "2026-11-02" }), { ...NONE, from: "2026-11-02", to: "2026-11-09" });
});

test("a delivery near midnight falls in the reader's day, not the string's", () => {
  const c = mk(1, { delivered_at: "2026-11-10T23:30:00Z" });
  const v = board([c]);
  assert.equal(passes(c, v, { ...NONE, from: "2026-11-11", to: "2026-11-11" }, "Europe/Paris"), true);
  assert.equal(passes(c, v, { ...NONE, from: "2026-11-11", to: "2026-11-11" }, "UTC"), false);
  assert.deepEqual(deliveredDays(v, "Europe/Paris"), [["2026-11-11", 1]]);
});

test("the mother's state: none, delivered, open (outcome empty) or closed (failure)", () => {
  const v = board(
    [mk(1), mk(2, { parent: 1 }), mk(3, { parent: 9 }), mk(4, { parent: 8 })],
    [{ id: 9, title: "m", state_label: "En cours", outcome: "" }, { id: 8, title: "m", state_label: "Close", outcome: "failure" }],
  );
  const ids = (parent: string) => v.cards.filter((c) => passes(c, v, { ...NONE, parents: [parent as never] }, "UTC")).map((c) => c.id);
  assert.deepEqual([ids("none"), ids("delivered"), ids("open"), ids("closed")], [[1], [2], [3], [4]]);
});

// ── The release lens (T4) ──
const READ = { board: "flux", tags: ["v1", "v2"], cards: { 1: "v1", 2: "v2", 3: "unreleased", 4: "" }, answered: true, read_at: "2026-11-20T10:00:00Z" };
const four = () => board([mk(1, { theme: "A" }), mk(2, { theme: "A" }), mk(3, { theme: "B" }), mk(4, { theme: "B" })]);

test("`release=` makes the round trip through the URL, the card with none being `none`", () => {
  const f = deliveredFilter({ release: "v1,none,unreleased" });
  assert.deepEqual(f.releases, ["v1", "none", "unreleased"]);
  assert.deepEqual(deliveredFilter(deliveredQuery(f)), f);
  assert.deepEqual(deliveredQuery({ ...NONE, releases: ["v2"] }), { release: "v2" });
});

test("a reading puts its release on each card (an empty one is `none`) and names the tags; a card it does not know has none", () => {
  const v = withReleases(four(), { ...READ, cards: { 1: "v1", 2: "v2", 3: "unreleased", 4: "" } });
  assert.deepEqual(v.cards.map((c) => c.release), ["v1", "v2", "unreleased", "none"]);
  assert.deepEqual(v.release_tags, ["v1", "v2"]);
});

test("a view with no reading, or one that was not answered, stays whole whatever the release filter says", () => {
  const f = { ...NONE, releases: ["v1"] };
  for (const v of [withReleases(four(), null), withReleases(four(), { ...READ, answered: false })]) {
    assert.equal(v.release_tags, undefined);
    assert.equal(narrowDelivered(v, f, "UTC").cards.length, 4);
  }
});

test("the release filter narrows the cards (choices OR), and each option counts the cards it would give", () => {
  const v = withReleases(four(), READ);
  const f = { ...NONE, releases: ["v1", "unreleased"] };
  assert.deepEqual(narrowDelivered(v, f, "UTC").cards.map((c) => c.id), [1, 3]);
  assert.equal(counts(v, f, "release", "v2", "UTC"), 1);
  assert.equal(counts(v, { ...f, themes: ["A"] }, "release", "unreleased", "UTC"), 0);   // the other filters are kept
});

test("the options are the tags oldest first, then « pas encore publiée », then « sans release »; none while nothing was read", () => {
  const v = withReleases(four(), READ);
  assert.deepEqual(deliveredOptions(v, NONE, "UTC", FR_TONGUE).release.map((o) => [o.value, o.label, o.count]), [["v1", "v1", 1], ["v2", "v2", 1], ["unreleased", "Pas encore publiée", 1], ["none", "Sans release", 1]]);
  assert.deepEqual(deliveredOptions(four(), NONE, "UTC", FR_TONGUE).release, []);
});

test("the axis is the tags, then not yet published, then without release, and each card's release", () => {
  const axis = releaseAxis(withReleases(four(), READ));
  assert.deepEqual(axis, { columns: ["v1", "v2", "unreleased", "none"], of: { 1: "v1", 2: "v2", 3: "unreleased", 4: "none" } });
  assert.equal(releaseAxis(four()), undefined);
});

test("`?axis=release` is the axis, written only when it is on, and any other value is none", () => {
  assert.equal(deliveredAxis({ axis: "release" }), true);
  assert.equal(deliveredAxis({ axis: ["release"] }), true);
  assert.equal(deliveredAxis({ axis: "time" }), false);
  assert.equal(deliveredAxis({}), false);
  assert.deepEqual(deliveredAxisQuery(true), { axis: "release" });
  assert.deepEqual(deliveredAxisQuery(false), {});
});

test("the lens is closed until it is wanted, reads while it waits, says when GitHub did not answer, and is ready once it did", () => {
  const read = (more = {}) => ({ ...READ, ...more });
  assert.equal(deliveredLens({ wanted: false, reading: false, failure: "", read: null }), "closed");
  assert.equal(deliveredLens({ wanted: true, reading: true, failure: "", read: null }), "reading");
  assert.equal(deliveredLens({ wanted: true, reading: false, failure: "pas de réseau", read: null }), "unanswered");
  assert.equal(deliveredLens({ wanted: true, reading: false, failure: "", read: read({ answered: false }) }), "unanswered");
  assert.equal(deliveredLens({ wanted: true, reading: false, failure: "", read: read() }), "ready");
});
