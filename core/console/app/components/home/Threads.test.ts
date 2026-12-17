import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import { homeHand, homeThreads, homeThreadView, THREAD_TYPES, type HomeScope, type HomeThread } from "../../utils/home.ts";
import Threads from "./Threads.vue";

const NOW = Date.parse("2026-11-27T12:00:00Z");
const conv = (key: string, kind: string, who: string, minutes: number, o: Record<string, unknown> = {}) =>
  ({ kind, board: "", board_name: "", about: "", about_name: "", assignment: { key, name: key, title: `Titre ${key}`, label: key, role_name: "Agent", current: { id: `s-${key}` }, hand: { who, since: new Date(NOW - minutes * 60_000).toISOString(), said: "" } }, ...o }) as never;
const waits = (id: number, board: string, minutes = 60) => ({ card: { id, board, board_name: board, title: `Carte ${id}` }, word: id % 2 ? "asks" : "awaits", since: new Date(NOW - minutes * 60_000).toISOString(), late: false, waiting: [] }) as never;
const looks = [{ id: "debussy", name: "Debussy", color: "violet", icon: "rocket" }, { id: "site", name: "Site", color: "blue", icon: "globe" }];
const props = (list: unknown[], o: { scope?: HomeScope; types?: string[]; read?: string; cards?: unknown[]; folded?: string[] } = {}) => {
  const types = (o.types ?? [...THREAD_TYPES]) as never;
  const view = homeThreadView(homeThreads(list as never, NOW), o.scope ?? "", types);
  return { view, scope: o.scope ?? "", types, read: o.read ?? "ok", hand: o.scope === "hand" ? homeHand(view.rows, (o.cards ?? []) as never, looks, NOW) : null, folded: o.folded ?? [], notices: [] };
};
const mixed = [conv("a", "talk", "director", 125), conv("b", "talk", "director", 5), conv("c", "steward", "agent", 5), conv("d", "instance", "failed", 5), conv("e", "talk", "closed", 30 * 60), conv("f", "talk", "idle", 5)];

test("the list draws the rows in the order given, one per thread", async () => {
  const { findAll } = await mount(Threads, props(mixed));
  assert.deepEqual(findAll("li[data-test=thread]").map((l) => l.getAttribute("data-key")), ["a", "b", "d", "c", "f"]);
});

test("each state filter shows its count, « Tout » and « Clos » none, and choosing one emits it", async () => {
  const { find, findAll, emitted } = await mount(Threads, props(mixed));
  const buttons = findAll("[data-test=threads-scope] button");
  assert.deepEqual(buttons.map((b) => b.textContent!.replace(/\s+/g, " ").trim()), ["Tout", "À toi 2", "En cours 1", "En file", "Échoué 1", "Clos"]);
  (buttons[4] as HTMLElement).click();
  assert.deepEqual(emitted.scope, [["failed"]]);
  assert.equal(find("[data-test=threads-scope] [aria-pressed=true]")!.textContent!.trim(), "Tout");
});

test("a type is toggled by its button, which says whether it is shown, and « Tous les types sont masqués » offers to show them again", async () => {
  const { find, findAll, emitted } = await mount(Threads, props(mixed, { types: ["board"] }));
  assert.deepEqual(findAll("[data-test=threads-types] button").map((b) => b.getAttribute("aria-pressed")), ["false", "true", "false", "false", "false"]);
  (findAll("[data-test=threads-types] button")[0] as HTMLElement).click();
  assert.deepEqual(emitted.type, [["conversation"]]);
  const none = await mount(Threads, props(mixed, { types: [] }));
  assert.match(none.find("[data-test=threads-empty]")!.textContent!, /Tous les types sont masqués/);
  (none.find("[data-test=threads-all-types]") as HTMLElement).click();
  assert.equal(none.emitted.types!.length, 1);
  assert.ok(find("[data-test=home-threads]"));
});

test("each filter has its empty state", async () => {
  const only = [conv("x", "talk", "idle", 5)];
  const says = async (scope: HomeScope) => (await mount(Threads, props(only, { scope }))).find("[data-test=threads-empty]")!.textContent!;
  assert.match(await says("hand"), /Rien ne t'attend\./);
  assert.match(await says("queued"), /La file est vide/);
  assert.match(await says("failed"), /Aucun fil en échec/);
  assert.match(await says("closed"), /Aucun fil clos ces 7 derniers jours/);
  assert.match(await says("agent"), /ne travaille/);
  assert.match((await mount(Threads, props([], { scope: "" }))).find("[data-test=threads-empty]")!.textContent!, /Aucun fil ouvert ni clos depuis 24 h/);
});

test("563:C1 under « À toi » the groups take the place of the flat list, and the old message to unfold the ✋ is gone", async () => {
  const list = [conv("a", "talk", "director", 125)];
  const { find, findAll } = await mount(Threads, props(list, { scope: "hand", cards: [waits(1, "debussy"), waits(2, "site", 600)] }));
  assert.deepEqual(findAll("[data-test=hand-group]").map((g) => g.getAttribute("data-key")), ["board:site", "off", "board:debussy"]);
  assert.equal(find(":scope > .threads__list, [data-test=home-threads] > .threads__list"), null, "no flat list");
  assert.match(find("[data-test=home-threads] h2 small")!.textContent!, /à toi · boards compris/);
  assert.ok(!/déplie/.test(find("[data-test=home-threads]")!.textContent!));
});

test("563:C9 nothing that waits says « Rien ne t'attend. » with no header, and « Voir tous les fils » goes to « Tout »", async () => {
  const { find, emitted } = await mount(Threads, props([conv("x", "talk", "idle", 5)], { scope: "hand" }));
  assert.match(find("[data-test=threads-empty]")!.textContent!, /Rien ne t'attend\./);
  assert.equal(find("[data-test=hand-group]"), null);
  (find("[data-test=threads-empty] button") as HTMLElement).click();
  assert.deepEqual(emitted.scope, [[""]]);
});

test("563:C9 reading shows the ghosts, and a failed read of the cards shows its notice above the groups", async () => {
  const loading = await mount(Threads, props([], { scope: "hand", read: "loading" }));
  assert.ok(loading.find("[data-test=threads-loading]"));
  assert.equal(loading.find("[data-test=threads-empty]"), null);
  const failed = await mount(Threads, { ...props([conv("a", "talk", "director", 5)], { scope: "hand" }), notices: ["cards"] });
  assert.match(failed.find("[data-test=threads-failed]")!.textContent!, /cartes en attente sur les boards n'ont pas pu être lues/);
  assert.ok(failed.find("[data-test=hand-group]"));
});

test("563:C10 under « Tout » there is no group, and the cards of the boards are not in the list", async () => {
  const { find, findAll } = await mount(Threads, props([conv("a", "talk", "director", 5)], { cards: [waits(1, "debussy")] }));
  assert.equal(find("[data-test=hand-group]"), null);
  assert.equal(findAll("li[data-test=thread]").length, 1);
});

test("a group folded by the Home is folded, the others open", async () => {
  const { findAll } = await mount(Threads, props([], { scope: "hand", cards: [waits(1, "debussy"), waits(2, "site", 600)], folded: ["board:site"] }));
  assert.deepEqual(findAll("[data-test=hand-group-head]").map((h) => h.getAttribute("aria-expanded")), ["false", "true"]);
});

test("the closed threads past 24 hours are counted in the foot, which leads to « Clos »", async () => {
  const { find, emitted } = await mount(Threads, props(mixed));
  assert.match(find("[data-test=threads-foot]")!.textContent!, /1 fil clos depuis plus de 24 h/);
  (find("[data-test=threads-foot] button") as HTMLElement).click();
  assert.deepEqual(emitted.scope, [["closed"]]);
  const plural = await mount(Threads, props([...mixed, conv("g", "talk", "closed", 40 * 60)]));
  assert.match(plural.find("[data-test=threads-foot]")!.textContent!, /2 fils clos depuis plus de 24 h/);
  assert.equal((await mount(Threads, props(mixed, { scope: "closed" }))).find("[data-test=threads-foot]"), null);
});

test("opening a row, or asking for its page, is told to the Home with the thread", async () => {
  const { find, emitted } = await mount(Threads, props(mixed));
  const open = find("li[data-key=a] [data-test=thread-open]") as HTMLElement;
  open.dispatchEvent(new MouseEvent("click", { bubbles: true }));
  open.dispatchEvent(new MouseEvent("click", { bubbles: true, metaKey: true }));
  assert.equal((emitted.open![0]![0] as HomeThread).key, "a");
  assert.equal((emitted.page![0]![0] as HomeThread).key, "a");
});

test("while the threads load the rows are ghosts, and a source that failed says so beside the others, never as an empty list", async () => {
  const loading = await mount(Threads, props([], { read: "loading" }));
  assert.equal(loading.find("[data-test=threads-loading]")!.getAttribute("aria-busy"), "true");
  assert.equal(loading.find("[data-test=threads-empty]"), null);
  const failed = await mount(Threads, { ...props(mixed), notices: ["learnings", "requests"] });
  assert.deepEqual(failed.findAll("[data-test=threads-failed]").map((n) => n.textContent!.trim()), ["Les apprentissages n'ont pas pu être lus : l'absence d'une ligne ne dit rien.", "Les requêtes n'ont pas pu être lues : l'absence d'une ligne ne dit rien."]);
  assert.equal(failed.findAll("li[data-test=thread]").length, 5, "the other sources are shown as usual");
  assert.equal((await mount(Threads, props(mixed))).find("[data-test=threads-failed]"), null);
});

test("a row's gesture goes up as it is, and the composer asked and the pull request read reach the row they are for", async () => {
  const { find, emitted, findAll } = await mount(Threads, { ...props([conv("a", "talk", "failed", 5, { assignment: { key: "a", name: "n", title: "T", label: "a", role: "ag", role_name: "Agent", current: { id: "s" }, hand: { who: "failed", since: new Date(NOW).toISOString(), said: "" } } })]), composing: "a" });
  assert.equal(findAll("[data-test=thread-reply-cancel]").length, 1, "its composer is the one asked");
  (find("[data-test=thread-reply-cancel]") as HTMLElement).click();
  assert.equal((emitted.act![0]![0] as { act: string }).act, "cancel");
});

test("563:C9 cards not read and nothing at the hand: the notice stands alone, « Rien ne t'attend. » is not said", async () => {
  const m = await mount(Threads, { ...props([conv("x", "talk", "idle", 5)], { scope: "hand" }), notices: ["cards"] });
  assert.ok(m.find("[data-test=threads-failed]"));
  assert.ok(!/Rien ne t'attend/.test(m.find("[data-test=threads-empty]")!.textContent!));
});
