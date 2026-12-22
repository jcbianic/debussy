import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { mount } from "../../../test/mount.ts";
import { inLanguage } from "../../../test/i18n.ts";
import type { FollowedCard } from "../../utils/tile.ts";
import { TILE_FOLLOW } from "../../utils/tile.ts";
import CardFollow from "./CardFollow.vue";

const card = (id: number, more: Partial<FollowedCard> = {}): FollowedCard => ({ id, title: `Carte ${id}`, state: "Revue", board_name: "", lost: "", ...more });
const spotted: number[] = [];
/** The page stood in: the cards of `away` are not drawn on it, every other is. */
const provided = (away: number[] = []) => [[TILE_FOLLOW, { to: (c: { id: number }) => `/cards/${c.id}`, shown: (id: number) => !away.includes(id), spot: (id: number) => spotted.push(id), lit: ref(0) }]] as never;
const draw = (follows: FollowedCard[], folded = false, away: number[] = []) => mount(CardFollow, { follows, folded }, undefined, provided(away));
/** A click as the browser fires it; true when the link is left to navigate. */
const click = (el: Element, more: MouseEventInit = {}) => el.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, ...more }));
const text = (el: Element | null) => el?.textContent?.replace(/\s+/g, " ").trim();

test("640:C1 the line names the card followed and its state, a link to its page with its title on hover", async () => {
  const { find } = await draw([card(12)]);
  const link = find(".cardtile__follow a")!;
  assert.equal(text(link), "Suit12· Revue");
  assert.equal(link.getAttribute("href"), "/cards/12");
  assert.equal(link.getAttribute("title"), "Suit 12 « Carte 12 » · Revue");
  assert.equal(link.getAttribute("aria-label"), "Suit 12 « Carte 12 » · Revue");
  assert.equal(find("button"), null);
});

test("640:C4 a card of another board is said with its board's name in the texts alone", async () => {
  const { find } = await draw([card(688, { state: "Relecture", board_name: "Marketing" })]);
  assert.equal(text(find(".cardtile__follow a")), "Suit688· Relecture");
  assert.equal(find(".cardtile__follow a")!.getAttribute("aria-label"), "Suit 688 « Carte 688 » · Relecture (Marketing)");
});

test("640:C5 several followed: the first is named, then +2 and the list of them all, each a link", async () => {
  const { find, findAll } = await draw([card(698), card(706, { state: "Plan" }), card(704)]);
  const more = find(".cardtile__more")!;
  assert.equal(text(more), "+2");
  assert.equal(more.getAttribute("aria-label"), "Suit 3 cartes : les voir");
  assert.equal(text(find(".followlist p")), "Suit 3 cartes");
  assert.deepEqual(findAll(".followlist a").map((a) => a.getAttribute("href")), ["/cards/698", "/cards/706", "/cards/704"]);
  assert.equal(find(".cardtile__follow a")!.getAttribute("title"), "Suit 698 « Carte 698 » · Revue\n706 « Carte 706 » · Plan\n704 « Carte 704 » · Revue");
});

test("640:C6 a card closed without success is marked as lost, an archived one says so in place of its state", async () => {
  const closed = await draw([card(697, { state: "Fermée", lost: "failed" })]);
  assert.equal(text(closed.find(".cardtile__follow a")), "Suit697· Fermée");
  assert.ok(closed.find(".cardtile__follow a [data-lost] [data-icon='i-lucide-circle-x']"));
  assert.ok(closed.find(".cardtile__follow-state[data-lost]"));
  const archived = await draw([card(5, { state: "Cadrage", lost: "archived" })]);
  assert.equal(text(archived.find(".cardtile__follow a")), "Suit5· Archivée");
  assert.ok(archived.find("[data-lost]"));
  assert.equal((await draw([card(12)])).find("[data-lost]"), null);
});

test("640:C7 folded, an icon and the number, whose read text cites the card and its state", async () => {
  const { find } = await draw([card(697, { state: "Fermée", lost: "failed" }), card(12)], true);
  assert.equal(find(".cardtile__follow"), null);
  const link = find("a.cardtile__follow-to")!;
  assert.equal(text(link), "697");
  assert.equal(link.getAttribute("aria-label"), "Suit 697 « Carte 697 » · Fermée\n12 « Carte 12 » · Revue");   // « +1 » leaves a narrow tile: it reads all the hover says
  assert.ok(link.querySelector("b[data-lost]"));
  assert.equal(text(find(".cardtile__more")), "+1");
});

test("640: in English the line and its texts read in English", async () => {
  await inLanguage("en", async () => {
    const { find } = await draw([card(5, { state: "Framing", lost: "archived" })]);
    assert.equal(text(find(".cardtile__follow a")), "Follows5· Archived");
    assert.equal(find(".cardtile__follow a")!.getAttribute("aria-label"), "Follows 5 “Carte 5” · Archived");
  });
});

test("640: with no page to lead to, nothing is drawn", async () => {
  const { find } = await mount(CardFollow, { follows: [card(12)], folded: false });
  assert.equal(find("a"), null);
});

test("640:C9 a plain click on a card drawn on the page spots it, the link held back; with a modifier or another button the link is left alone", async () => {
  const { find } = await draw([card(12)]);
  const link = find(".cardtile__follow a")!;
  spotted.length = 0;
  assert.equal(click(link), false);
  assert.deepEqual(spotted, [12]);
  for (const more of [{ metaKey: true }, { ctrlKey: true }, { shiftKey: true }, { altKey: true }, { button: 1 }]) assert.equal(click(link, more), true);
  assert.deepEqual(spotted, [12]);
  assert.equal(find(".cardtile__follow [data-icon='i-lucide-arrow-up-right']"), null);
});

test("640:C10 a card not drawn on the page is announced by an arrow and its text, and its click opens its page", async () => {
  const { find } = await draw([card(688)], false, [688]);
  const link = find(".cardtile__follow a")!;
  spotted.length = 0;
  assert.equal(click(link), true);
  assert.deepEqual(spotted, []);
  assert.ok(link.querySelector("[data-icon='i-lucide-arrow-up-right']"));
  assert.equal(link.getAttribute("aria-label"), "Suit 688 « Carte 688 » · Revue. Ouvrir sa page");
  assert.equal(link.getAttribute("title"), "Suit 688 « Carte 688 » · Revue\nOuvrir sa page");
});

test("640:C9 an entry of the +2 list follows the same rules", async () => {
  const { findAll } = await draw([card(698), card(706), card(704)], false, [704]);
  const [, shown, away] = findAll(".followlist a");
  spotted.length = 0;
  assert.equal(click(shown!), false);
  assert.equal(click(away!), true);
  assert.deepEqual(spotted, [706]);
  assert.ok(away!.querySelector("[data-icon='i-lucide-arrow-up-right']"));
  assert.equal(shown!.querySelector("[data-icon='i-lucide-arrow-up-right']"), null);
});
