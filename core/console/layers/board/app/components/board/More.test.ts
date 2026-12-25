import { test } from "node:test";
import { nextTick } from "vue";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import More from "./More.vue";

const props = (more = {}) => ({ configurable: true, to: "/instance/boards/debussy", ...more });
const key = (el: Element, k: string) => { el.dispatchEvent(new KeyboardEvent("keydown", { key: k, bubbles: true, cancelable: true })); return nextTick(); };
const trigger = (find: (s: string) => Element | null) => find("[data-test=board-more]") as HTMLButtonElement;
const focused = () => (document.activeElement as HTMLElement | null)?.dataset?.test;

test("the menu is closed until its button is pressed, and says so", async () => {
  const { find } = await mount(More, props());
  assert.equal(find("[data-test=board-more-menu]"), null);
  assert.equal(trigger(find).getAttribute("aria-expanded"), "false");
  trigger(find).click();
  await nextTick();
  assert.equal(trigger(find).getAttribute("aria-expanded"), "true");
  assert.equal(find("[data-test=board-more-menu]")!.getAttribute("role"), "menu");
  assert.deepEqual([...find("[data-test=board-more-menu]")!.querySelectorAll("[role=menuitem]")].map((i) => i.textContent!.trim()), ["Modifier", "Copier l'id", "Configurer"]);
});

test("Configurer leads to the board's configuration, and a post's board has none", async () => {
  const { find, set } = await mount(More, props());
  trigger(find).click();
  await nextTick();
  assert.equal(find("[data-test=board-configure]")!.getAttribute("href"), "/instance/boards/debussy");
  await set({ configurable: false });
  assert.equal(find("[data-test=board-configure]"), null);
  assert.ok(find("[data-test=board-edit-open]"));
});

test("the arrows open it on its first or last item, walk it round, Home and End jump", async () => {
  const { find } = await mount(More, props());
  trigger(find).focus();
  await key(trigger(find), "ArrowDown");
  await nextTick();
  assert.equal(focused(), "board-edit-open");
  await key(document.activeElement!, "ArrowDown");
  assert.equal(focused(), "board-copy-id");
  await key(document.activeElement!, "ArrowDown");
  assert.equal(focused(), "board-configure");
  await key(document.activeElement!, "ArrowDown");
  assert.equal(focused(), "board-edit-open");
  await key(document.activeElement!, "ArrowUp");
  assert.equal(focused(), "board-configure");
  await key(document.activeElement!, "Home");
  assert.equal(focused(), "board-edit-open");
  await key(document.activeElement!, "End");
  assert.equal(focused(), "board-configure");
  await key(document.activeElement!, "Escape");
  trigger(find).focus();
  await key(trigger(find), "ArrowUp");
  await nextTick();
  assert.equal(focused(), "board-configure");
});

test("Escape closes the menu and gives the focus back to its button", async () => {
  const { find } = await mount(More, props());
  trigger(find).click();
  await nextTick();
  await nextTick();
  assert.equal(focused(), "board-edit-open");
  await key(document.activeElement!, "Escape");
  assert.equal(find("[data-test=board-more-menu]"), null);
  assert.equal(focused(), "board-more");
});

test("Modifier asks the page to edit, and closes the menu", async () => {
  const { find, emitted } = await mount(More, props());
  trigger(find).click();
  await nextTick();
  (find("[data-test=board-edit-open]") as HTMLButtonElement).click();
  await nextTick();
  assert.deepEqual(emitted.edit, [[]]);
  assert.equal(find("[data-test=board-more-menu]"), null);
});

test("a press elsewhere closes it", async () => {
  const { find } = await mount(More, props());
  trigger(find).click();
  await nextTick();
  document.body.dispatchEvent(new Event("pointerdown", { bubbles: true }));
  await nextTick();
  assert.equal(find("[data-test=board-more-menu]"), null);
});

test("a board of its own can be deleted from the menu, a post's cannot: Supprimer comes last, set apart as a danger, and asks the page", async () => {
  const { find, emitted, set } = await mount(More, props({ removable: true }));
  trigger(find).click();
  await nextTick();
  const items = [...find("[data-test=board-more-menu]")!.querySelectorAll("[role=menuitem]")];
  assert.deepEqual(items.map((i) => i.textContent!.trim()), ["Modifier", "Copier l'id", "Configurer", "Supprimer"]);
  const remove = find("[data-test=board-remove-open]") as HTMLButtonElement;
  assert.equal(remove.getAttribute("data-danger"), "");
  remove.click();
  await nextTick();
  assert.deepEqual(emitted.remove, [[]]);
  assert.equal(find("[data-test=board-more-menu]"), null);
  await set({ removable: false });
  trigger(find).click();
  await nextTick();
  assert.equal(find("[data-test=board-remove-open]"), null);
});

test("the arrows reach Supprimer, the last item", async () => {
  const { find } = await mount(More, props({ removable: true }));
  trigger(find).focus();
  await key(trigger(find), "ArrowUp");
  await nextTick();
  assert.equal(focused(), "board-remove-open");
});

test("Copier l'id asks the page to copy, and closes the menu", async () => {
  const { find, emitted } = await mount(More, props());
  trigger(find).click();
  await nextTick();
  (find("[data-test=board-copy-id]") as HTMLButtonElement).click();
  await nextTick();
  assert.deepEqual(emitted.copy, [[]]);
  assert.equal(find("[data-test=board-more-menu]"), null);
});

test("where a board cannot be edited, Modifier is not offered", async () => {
  const { find } = await mount(More, props({ editable: false, configurable: false }));
  trigger(find).click();
  await nextTick();
  assert.deepEqual([...find("[data-test=board-more-menu]")!.querySelectorAll("[role=menuitem]")].map((i) => i.textContent!.trim()), ["Copier l'id"]);
});

test("where Modifier is not offered the button is discreet (ghost, small); with it, it keeps its outline", async () => {
  const quiet = await mount(More, props({ editable: false }));
  assert.equal(trigger(quiet.find).getAttribute("variant"), "ghost");
  assert.equal(trigger(quiet.find).getAttribute("size"), "xs");
  const full = await mount(More, props());
  assert.equal(trigger(full.find).getAttribute("variant"), "outline");
});

test("the team and an arming that is not in the column are items of this one menu, each asked of the page", async () => {
  const { find, emitted, set } = await mount(More, props({ withTeam: true, armText: "Armer depuis une PR" }));
  trigger(find).click();
  await nextTick();
  assert.deepEqual([...find("[data-test=board-more-menu]")!.querySelectorAll("[role=menuitem]")].map((i) => i.textContent!.trim()), ["Armer depuis une PR", "L'équipe", "Modifier", "Copier l'id", "Configurer"]);
  (find("[data-test=board-arm-open]") as HTMLElement).click();
  await nextTick();
  trigger(find).click();
  await nextTick();
  (find("[data-test=board-team-open]") as HTMLElement).click();
  await nextTick();
  assert.deepEqual([emitted.arm, emitted.team], [[[]], [[]]]);
  await set({ withTeam: false, armText: "" });
  trigger(find).click();
  await nextTick();
  assert.deepEqual([find("[data-test=board-arm-open]"), find("[data-test=board-team-open]")], [null, null]);
});

const request = (id: number, title: string, state_label = "En cours") => ({ id, title, state: "doing", state_label });
const texts = (els: Element[]) => els.map((i) => i.textContent!.replace(/\s+/g, " ").trim());
const menuOf = (find: (s: string) => Element | null) => find("[data-test=board-more-menu]") as HTMLElement;

test("669:C1 where a board can evolve, the request comes after Configurer and before Supprimer, which stays last", async () => {
  const { find, emitted } = await mount(More, props({ removable: true, evolution: { requests: [], ended: 64 } }));
  trigger(find).click();
  await nextTick();
  assert.deepEqual(texts([...menuOf(find).querySelectorAll("[role=menuitem]")]), ["Modifier", "Copier l'id", "Configurer", "Demander une évolution", "Apprendre de ses cartes", "Supprimer"]);
  assert.equal(find("[data-test=board-requests]"), null);
  (find("[data-test=board-evolve-ask]") as HTMLElement).click();
  await nextTick();
  assert.deepEqual(emitted.evolve, [["ask"]]);
  assert.equal(find("[data-test=board-more-menu]"), null);
});

test("669:C6 the open requests are listed under the entry with their number, each with its state and the way to its card", async () => {
  const { find } = await mount(More, props({ evolution: { ended: 64, requests: [request(804, "Pas de Preuve", "En attente du Go"), request(791, "La Revue renvoie")] } }));
  trigger(find).click();
  await nextTick();
  const list = find("[data-test=board-requests]")!;
  assert.match(list.textContent!.replace(/\s+/g, " "), /Demandes ouvertes 2/);
  const rows = [...list.querySelectorAll("a[role=menuitem]")];
  assert.deepEqual(rows.map((a) => a.getAttribute("href")), ["/cards/804", "/cards/791"]);
  assert.deepEqual(texts(rows), ["804 Pas de Preuve En attente du Go", "791 La Revue renvoie En cours"]);
  (rows[0] as HTMLElement).click();
  await nextTick();
  assert.equal(find("[data-test=board-more-menu]"), null);
});

test("the arrows walk through the groups, and a press on a group's title leaves the menu open", async () => {
  const { find } = await mount(More, props({ removable: true, evolution: { ended: 64, requests: [request(804, "Pas de Preuve")] } }));
  trigger(find).focus();
  await key(trigger(find), "ArrowUp");
  await nextTick();
  await key(document.activeElement!, "ArrowUp");
  assert.equal(document.activeElement!.getAttribute("href"), "/cards/804");
  await key(document.activeElement!, "ArrowUp");
  assert.equal(focused(), "board-evolve-learn");
  await key(document.activeElement!, "ArrowUp");
  assert.equal(focused(), "board-evolve-ask");
  assert.equal(menuOf(find).getAttribute("tabindex"), "-1");   // the title and the list's scrollbar give it the focus, inside
});

test("the menu says when it opens and closes, for its page to read the requests then", async () => {
  const { find, emitted } = await mount(More, props());
  trigger(find).click();
  await nextTick();
  await key(menuOf(find), "Escape");
  await nextTick();
  assert.deepEqual(emitted.opened, [[true], [false]]);
});

test("669:C1 « Apprendre de ses cartes » says why it cannot when no card ended, and is still reached by the keyboard; unread, it is active", async () => {
  const none = await mount(More, props({ evolution: { requests: [], ended: 0 } }));
  trigger(none.find).click();
  await nextTick();
  const off = none.find("[data-test=board-evolve-learn]") as HTMLElement;
  assert.deepEqual([off.getAttribute("aria-disabled"), off.hasAttribute("disabled"), texts([off])[0]], ["true", false, "Apprendre de ses cartes Aucune carte terminée"]);
  off.click();
  await nextTick();
  assert.equal(none.emitted.evolve, undefined);
  const unread = await mount(More, props({ evolution: { requests: [], ended: undefined } }));
  trigger(unread.find).click();
  await nextTick();
  const on = unread.find("[data-test=board-evolve-learn]") as HTMLElement;
  assert.equal(on.getAttribute("aria-disabled"), null);
  on.click();
  assert.deepEqual(unread.emitted.evolve, [["learn"]]);
});
