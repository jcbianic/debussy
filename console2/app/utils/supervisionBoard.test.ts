import { test } from "node:test";
import assert from "node:assert/strict";
import { chipsOf, selectionOf, selectionQuery } from "./supervisionBoard.ts";
import { at, fixtureView, T0 } from "./supervisionBoard.fixture.ts";

const paris = (iso: string) => new Date(iso).toLocaleTimeString("fr-FR", { timeZone: "Europe/Paris", hour: "2-digit", minute: "2-digit" });
const line = (c: { lines: string[] }) => c.lines.join(" · ");

test("chipsOf : une puce par task-master vivant, le Board Master, puis les retirés ; la note dit que personne ne juge", () => {
  const b = chipsOf(fixtureView(), new Set(), T0, paris);
  assert.deepEqual(b.chips.map((c) => c.id), ["tm-self-1", "tm-self-2", "boardmaster", "tm-self-3"]);
  assert.equal(b.note, "réveils coupés · personne ne juge");
  const [tm1, tm2, bm, tm3] = b.chips;
  assert.equal(line(tm1!), "3/5 cartes · 1 à juger · réveil 14:30 · 1 message");
  assert.equal(tm1!.tone, "live");
  assert.equal(line(tm2!), "1/5 cartes · 2 réveils ratés · jamais réveillé · échec 14:50");
  assert.deepEqual([tm2!.tone, tm2!.badge], ["down", "en panne"]);
  assert.deepEqual([bm!.tone, bm!.badge, line(bm!)], ["dashed", "pas encore en service", "1 non lu dans sa boîte"]);
  assert.deepEqual([tm3!.tone, line(tm3!)], ["retired", "retiré · post-mortem"]);
});

test("chipsOf : deux escalades en attente font « 2 non lus » ; un Board Master en service n'est ni pointillé ni la note", () => {
  const v = fixtureView();
  v.boardMaster.threads.push({ at: at(9), from: "tm-self-2", text: "deux réveils ratés", state: "pending" });
  assert.equal(line(chipsOf(v, new Set(), T0, paris).chips[2]!), "2 non lus dans sa boîte");
  v.boardMaster.state = "idle";
  v.boardMaster.mode = "on";
  const b = chipsOf(v, new Set(), T0, paris);
  assert.equal(b.chips[2]!.tone, "live");
  assert.equal(b.chips[2]!.badge, undefined);
  assert.equal(b.note, "réveils coupés");
  v.mode = "on";
  assert.equal(chipsOf(v, new Set(), T0, paris).note, null);
});

test("chipsOf : une carte de sa garde qui attend le Directeur se dit « t'attend » ; un retiré de plus de 2 jours n'a plus de puce", () => {
  const v = fixtureView();
  v.instances[2]!.retiredAt = new Date(T0 - 49 * 3600_000).toISOString();
  const b = chipsOf(v, new Set([v.instances[0]!.slots[2]!.card]), T0, paris);
  assert.deepEqual(b.chips.map((c) => c.id), ["tm-self-1", "tm-self-2", "boardmaster"]);
  assert.equal(line(b.chips[0]!), "3/5 cartes · 1 à juger · 1 t'attend · réveil 14:30 · 1 message");
});

test("chipsOf : une instance qui dit sa capacité (SUP-17) compte ses places, sinon 5 ; sans vue, rien", () => {
  const v = fixtureView();
  (v.instances[0] as { capacity?: number }).capacity = 3;
  assert.match(line(chipsOf(v, new Set(), T0, paris).chips[0]!), /^3\/3 cartes/);
  assert.deepEqual(chipsOf(null, new Set(), T0, paris), { chips: [], note: null });
});

test("selectionOf : ?sup, ?tab et ?gray de l'URL, un superviseur ou un onglet inconnus ignorés ; et retour", () => {
  assert.deepEqual(selectionOf({ sup: "tm-self-1", tab: "incidents", gray: "1" }), { sup: "tm-self-1", tab: "incidents", gray: true });
  assert.deepEqual(selectionOf({ sup: "tm-self-1" }), { sup: "tm-self-1", tab: "tickets", gray: false });
  assert.deepEqual(selectionOf({ sup: "boardmaster", tab: "incidents" }), { sup: "boardmaster", tab: "rapport", gray: false });
  assert.deepEqual(selectionOf({ sup: "<script>", tab: "tickets" }), { sup: null, tab: "tickets", gray: false });
  assert.deepEqual(selectionOf({ sup: ["tm-self-1"], tab: "nope" }), { sup: null, tab: "tickets", gray: false });
  assert.deepEqual(selectionQuery({ context: "x", sup: "old" }, { sup: "tm-self-2", tab: "actions", gray: true }), { context: "x", sup: "tm-self-2", tab: "actions", gray: "1" });
  assert.deepEqual(selectionQuery({ context: "x", sup: "tm-self-1", tab: "actions", gray: "1" }, { sup: null, tab: "tickets", gray: false }), { context: "x" });
  assert.deepEqual(selectionQuery({}, { sup: "tm-self-1", tab: "tickets", gray: false }), { sup: "tm-self-1" });
});
