import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import { inLanguage } from "../../../test/i18n.ts";
import type { FollowedCard } from "../../utils/tile.ts";
import { TILE_FOLLOW } from "../../utils/tile.ts";
import CardFollow from "./CardFollow.vue";

const card = (id: number, more: Partial<FollowedCard> = {}): FollowedCard => ({ id, title: `Carte ${id}`, state: "Revue", board_name: "", lost: "", ...more });
const PROVIDED = [[TILE_FOLLOW, { to: (c: { id: number }) => `/cards/${c.id}` }]] as never;
const draw = (follows: FollowedCard[], folded = false) => mount(CardFollow, { follows, folded }, undefined, PROVIDED);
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
  assert.equal(link.getAttribute("aria-label"), "Suit 697 « Carte 697 » · Fermée");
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
