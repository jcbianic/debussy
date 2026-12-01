import { test } from "node:test";
import assert from "node:assert/strict";
import type { BoardWaiting } from "./boardWaiting.ts";
import type { BoardView } from "./boards.ts";
import { boardNavItems, boardNextDraft } from "./boards.ts";
import { boardAwaitingText, boardWaitingFold, boardAwaitingLabel, boardWaitSince } from "./boardWaiting.ts";
import { tongueOf } from "../../../../test/i18n.ts";
import { BOARD } from "../../test/fixtures.ts";
const FR_TONGUE = tongueOf("fr");

test("a file read again replaces a draft left as it was read, and keeps a draft being edited", () => {
  assert.deepEqual(boardNextDraft("", null, "FILE"), { draft: "FILE", stale: false });   // the first read
  assert.deepEqual(boardNextDraft("FILE", "FILE", "FILE v2"), { draft: "FILE v2", stale: false });   // not edited: it follows the file, no notice
  assert.deepEqual(boardNextDraft("EDITED", "FILE", "FILE v2"), { draft: "EDITED", stale: true });   // being edited: kept, and the file moved under it
  assert.deepEqual(boardNextDraft("EDITED", "FILE", "EDITED"), { draft: "EDITED", stale: false });   // the file became what the draft says: nothing to warn of
});

test("what waits for the Director on a board is worded from the brick's tally, its total first, a part at zero left out; the sidebar's badge is the same total", () => {
  const tally = { board: "flux", total: 4, asks: 1, awaits: 2, failed: 1, verdict: 3 };
  assert.equal(boardAwaitingText(tally, FR_TONGUE), "À vous : 4 · 2 à trancher · 1 réponse · 1 outil manquant");
  assert.equal(boardAwaitingText({ ...tally, total: 3, asks: 3, awaits: 0, failed: 0 }, FR_TONGUE), "À vous : 3 · 3 réponses");
  assert.equal(boardAwaitingText({ ...tally, total: 0, asks: 0, awaits: 0, failed: 0 }, FR_TONGUE), "");
  assert.equal(boardAwaitingText(null, FR_TONGUE), "");
  assert.equal(boardNavItems([BOARD], { boards: { flux: { todo: 6 } }, awaiting: { flux: 4 } }, FR_TONGUE)[0]!.badge, tally.total);   // both the brick's figure
});

const wc = (card: number, reason: string, since = "") => ({ card, title: `Carte ${card}`, reason, rank: 0, since, late: false }) as BoardWaiting;

const read = (cards: BoardWaiting[], paused = false) => ({ board: "flux", cards, paused });

test("what waits is folded in the order the Director reads it: what waits for him first, then what the machine holds, the brick's order kept in each; a group with none is left out", () => {
  const fold = boardWaitingFold(read([wc(9, "awaits"), wc(8, "asks"), wc(7, "asks"), wc(1, "barrier"), wc(2, "capacity"), wc(3, "start"), wc(4, "capacity"), wc(5, "paused")]), false, FR_TONGUE);
  assert.deepEqual(fold.yours.map((g) => [g.reason, g.label, g.cards.map((c) => c.card)]), [["asks", "Répondre", [8, 7]], ["awaits", "Trancher", [9]]]);
  assert.deepEqual(fold.held.map((g) => [g.reason, g.label, g.cards.map((c) => c.card)]), [
    ["capacity", "Board plein", [2, 4]],
    ["start", "Démarrage à venir", [3]],
    ["paused", "En pause", [5]],
    ["barrier", "Retenue par une barrière", [1]],
  ]);
  assert.deepEqual(fold.yours.map((g) => g.icon), ["i-lucide-message-circle-reply", "i-lucide-gavel"]);
  assert.deepEqual([fold.read, fold.paused, fold.count, fold.heldCount], ["ok", false, 3, 5]);   // the count is what waits for him, never what the machine holds
  assert.deepEqual(boardWaitingFold(read([]), false, FR_TONGUE).yours, []);
  assert.deepEqual(boardWaitingFold(read([wc(1, "barrier")]), false, FR_TONGUE).yours, []);
});

test("a fold says whether it is still read, failed to be, or read, and whether the board is paused (the brick says it)", () => {
  const empty = { yours: [], held: [], count: 0, heldCount: 0, paused: false };
  assert.deepEqual(boardWaitingFold(null, false, FR_TONGUE), { read: "loading", ...empty });
  assert.deepEqual(boardWaitingFold(undefined, true, FR_TONGUE), { read: "failed", ...empty });
  const stale = boardWaitingFold(read([wc(3, "asks")]), true, FR_TONGUE);   // a read that failed after one succeeded keeps the last list, and never says nothing waits
  assert.deepEqual([stale.read, stale.count], ["failed", 1]);
  assert.equal(boardWaitingFold(read([wc(1, "capacity")], true), false, FR_TONGUE).paused, true);
});

test("what waits for the Director is counted in the words of the sidebar's badge, and the badge uses the same", () => {
  assert.equal(boardAwaitingLabel(1, FR_TONGUE), "1 carte vous attend");
  assert.equal(boardAwaitingLabel(3, FR_TONGUE), "3 cartes vous attendent");
  assert.equal(boardNavItems([BOARD], { boards: { flux: { todo: 3 } }, awaiting: { flux: 3 } }, FR_TONGUE)[0]!.badgeLabel, boardAwaitingLabel(3, FR_TONGUE));
});

test("since when a card waits is a duration, as the Accueil says it", () => {
  const at = Date.parse("2026-11-10T12:05:00Z");
  assert.equal(boardWaitSince("2026-11-10T09:00:00Z", at, FR_TONGUE), "depuis 3 h 05");
  assert.equal(boardWaitSince("2026-11-10T12:00:00Z", at, FR_TONGUE), "depuis 5 min");
  assert.equal(boardWaitSince("", at, FR_TONGUE), "");
});

test("a post's board between two groups does not break them: the groups are read among the boards the sidebar shows", () => {
  const at = (id: string, group: string, group_rank: number, post = false): BoardView => ({ ...BOARD, id, name: id, group, group_rank, post });
  const items = boardNavItems([at("a", "G", 0), at("poste-x", "", 1, true), at("b", "G", 0)], undefined, FR_TONGUE);
  assert.deepEqual(items.map((i) => [i.id, i.heading, i.divider]), [["board-a", "G", undefined], ["board-b", undefined, undefined]]);
});

test("the cards that await the Director on every board are the sum of the brick's counts, none while they are not read", async () => {
  const { boardAwaitingTotal } = await import("./boards.ts");
  assert.equal(boardAwaitingTotal({ boards: {}, awaiting: { flux: 2, site: 1 } } as never), 3);
  assert.equal(boardAwaitingTotal({ boards: {}, awaiting: {} } as never), 0);
  assert.equal(boardAwaitingTotal(null), 0);
});
