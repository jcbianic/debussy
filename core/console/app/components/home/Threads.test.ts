import { test } from "node:test";
import assert from "node:assert/strict";
import { idling } from "../../../test/idle.ts";
import { mount } from "../../../test/mount.ts";
import { homeThreadGroups, homeThreads, homeThreadView, THREAD_TYPES, type HomeScope, type HomeThread } from "../../utils/home.ts";
import { inLanguage } from "../../../test/i18n.ts";
import { listsDrawnTo } from "../../utils/fromTop.ts";
import { ROWS_AT_ONCE } from "../../utils/near.ts";
import Threads from "./Threads.vue";

const NOW = Date.parse("2026-11-27T12:00:00Z");
const conv = (key: string, kind: string, who: string, minutes: number, o: Record<string, unknown> = {}) =>
  ({ kind, board: "", board_name: "", about: "", about_name: "", assignment: { key, name: key, title: `Titre ${key}`, label: key, role_name: "Agent", current: { id: `s-${key}` }, hand: { who, since: new Date(NOW - minutes * 60_000).toISOString(), said: "" } }, ...o }) as never;
const waits = (id: number, board: string, minutes = 60) => ({ card: { id, board, board_name: board, title: `Carte ${id}` }, word: id % 2 ? "asks" : "awaits", since: new Date(NOW - minutes * 60_000).toISOString(), late: false, waiting: [] }) as never;
const looks = [{ id: "debussy", name: "Debussy", color: "violet", icon: "rocket" }, { id: "site", name: "Site", color: "blue", icon: "globe" }];
const props = (list: unknown[], o: { scope?: HomeScope; types?: string[]; read?: string; cards?: unknown[]; folded?: string[] } = {}) => {
  const types = (o.types ?? [...THREAD_TYPES]) as never;
  const view = homeThreadView(homeThreads(list as never, NOW), o.scope ?? "", types);
  return { view: { ...view, groups: homeThreadGroups(view.rows, o.scope ?? "", (o.cards ?? []) as never, looks, NOW) }, scope: o.scope ?? "", types, read: o.read ?? "ok", folded: o.folded ?? [], notices: [] };
};
const mixed = [conv("a", "talk", "director", 125), conv("b", "talk", "director", 5), conv("c", "steward", "agent", 5), conv("d", "instance", "failed", 5), conv("e", "talk", "closed", 30 * 60), conv("f", "talk", "idle", 5)];

test("the list draws the rows of its groups, one per thread", async () => {
  const { findAll } = await mount(Threads, props(mixed));
  assert.deepEqual(findAll("li[data-test=thread]").map((l) => l.getAttribute("data-key")), ["a", "b", "d", "c", "f"]);
});

test("each state filter shows its count, « Tout » and « Clos » none, and choosing one emits it", async () => {
  const { find, findAll, emitted } = await mount(Threads, props(mixed));
  const buttons = findAll("[data-test=threads-scope] button");
  assert.deepEqual(buttons.map((b) => b.textContent!.replace(/\s+/g, " ").trim()), ["Tout", "À vous 2", "En cours 1", "En file", "Échoué 1", "Clos"]);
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

test("UX 5: each type's filter says its name beside its icon, in French and in English", async () => {
  const names = async () => (await mount(Threads, props(mixed))).findAll("[data-test=threads-types] button").map((b) => [b.textContent!.trim(), !!b.querySelector("[data-icon]")]);
  assert.deepEqual(await names(), ["Conversation", "Steward du board", "Steward de l'instance", "Apprentissage", "Requête"].map((n) => [n, true]));
  await inLanguage("en", async () => assert.deepEqual(await names(), ["Conversation", "Board steward", "Instance steward", "Learning", "Request"].map((n) => [n, true])));
});

test("each filter has its empty state", async () => {
  const only = [conv("x", "talk", "idle", 5)];
  const says = async (scope: HomeScope) => (await mount(Threads, props(only, { scope }))).find("[data-test=threads-empty]")!.textContent!;
  assert.match(await says("hand"), /Rien ne vous attend\./);
  assert.match(await says("queued"), /La file est vide/);
  assert.match(await says("failed"), /Aucun fil en échec/);
  assert.match(await says("closed"), /Aucun fil clos ces 7 derniers jours/);
  assert.match(await says("agent"), /ne travaille/);
  assert.match((await mount(Threads, props([], { scope: "" }))).find("[data-test=threads-empty]")!.textContent!, /Aucun fil ouvert ni clos depuis 24 h/);
});

test("UX 4: under « À vous », the cards that await are named first, each a link, though threads wait too; a failed one awaits no verdict", async () => {
  const list = ["a", "b", "c"].map((k) => conv(k, "talk", "director", 3000));
  const cards = [waits(36, "debussy"), waits(44, "debussy"), waits(23, "site"), waits(47, "site"), { ...(waits(50, "site") as object), word: "failed" }];
  const { find, findAll } = await mount(Threads, props(list, { scope: "hand", cards }));
  assert.match(find("[data-test=threads-verdicts]")!.textContent!, /^4 cartes attendent votre verdict/);
  assert.deepEqual(findAll("[data-test=threads-verdicts] a").map((a) => [a.getAttribute("href"), a.textContent!.trim()]).sort(), [["/cards/23", "#23 Carte 23"], ["/cards/36", "#36 Carte 36"], ["/cards/44", "#44 Carte 44"], ["/cards/47", "#47 Carte 47"]]);
  assert.ok(find("[data-test=threads-verdicts]")!.compareDocumentPosition(find("[data-test=thread]")!) & 4, "before every thread");
  const alone = await mount(Threads, props([], { scope: "hand", cards }));
  assert.equal(alone.find("[data-test=threads-verdicts]"), null, "cards alone: their groups say them, once");
  assert.equal((await mount(Threads, props(list))).find("[data-test=threads-verdicts]"), null, "« Tout » is the threads'");
  await inLanguage("en", async () => assert.match((await mount(Threads, props(list, { scope: "hand", cards: [waits(1, "site")] }))).find("[data-test=threads-verdicts]")!.textContent!, /^1 card awaits your verdict/));
});

test("631:C2 under every filter the rows are in groups, never a flat list, and the header says no scope", async () => {
  for (const scope of ["", "hand", "agent", "failed", "closed"] as const) {
    const { find, findAll } = await mount(Threads, props(mixed, { scope }));
    assert.ok(findAll("[data-test=hand-group]").length, scope || "all");
    assert.equal(find("[data-test=home-threads] > .threads__list"), null, scope || "all");
    assert.equal(find("[data-test=home-threads] h2")!.textContent!.trim(), "Fils");
  }
});

test("631:C1 under « Tout » the cards that await are rows of their board's group, and the header counts those at the Director's hand", async () => {
  const { find, findAll } = await mount(Threads, props([conv("a", "talk", "director", 125)], { cards: [waits(1, "debussy"), waits(2, "site", 600)] }));
  assert.deepEqual(findAll("[data-test=hand-group]").map((g) => g.getAttribute("data-key")), ["board:site", "off", "board:debussy"]);
  assert.equal(findAll("li[data-test=thread]").length, 3);
  assert.equal(findAll("[data-test=hand-group-hand]").length, 3);
  assert.equal(find("[data-test=threads-empty]"), null);
  const mine = await mount(Threads, props([conv("a", "talk", "director", 125)], { scope: "hand" }));
  assert.equal(mine.find("[data-test=hand-group-hand]"), null, "under « À vous » the count of rows says it");
});

test("563:C9 nothing that waits says « Rien ne vous attend. » with no header, and « Voir tous les fils » goes to « Tout »", async () => {
  const { find, emitted } = await mount(Threads, props([conv("x", "talk", "idle", 5)], { scope: "hand" }));
  assert.match(find("[data-test=threads-empty]")!.textContent!, /Rien ne vous attend\./);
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

test("563:C9 cards not read and nothing at the hand: the notice stands alone, « Rien ne vous attend. » is not said", async () => {
  const m = await mount(Threads, { ...props([conv("x", "talk", "idle", 5)], { scope: "hand" }), notices: ["cards"] });
  assert.ok(m.find("[data-test=threads-failed]"));
  assert.ok(!/Rien ne vous attend/.test(m.find("[data-test=threads-empty]")!.textContent!));
});

test("631:C4 the row of the conversation read is marked, and no other", async () => {
  const { findAll } = await mount(Threads, { ...props(mixed), current: "b" });
  assert.deepEqual(findAll("li[aria-current=true]").map((l) => l.getAttribute("data-key")), ["b"]);
});

test("the first rows of the list are whole at once, all its groups together and the folded ones aside; the others are light until they come near", async (t) => {
  const before = globalThis.IntersectionObserver;
  t.after(() => { globalThis.IntersectionObserver = before; });
  Object.assign(globalThis, { IntersectionObserver: class { observe() { /* nothing comes near */ } unobserve() {} disconnect() {} } });
  const cards = [...Array.from({ length: 5 }, (_, i) => waits(100 + i, "site", 900 - i)), ...Array.from({ length: 5 }, (_, i) => waits(200 + i, "debussy", 600 - i))];
  const list = Array.from({ length: 20 }, (_, i) => conv(`c${i}`, "talk", "idle", 5 + i));
  const whole = async (folded: string[]) => {
    const { findAll } = await mount(Threads, props(list, { cards, folded }));
    const rows = findAll("li[data-test=thread]");
    const drawn = rows.filter((l) => !l.hasAttribute("data-far"));
    assert.deepEqual(drawn, rows.slice(0, drawn.length), "the first ones, no other");
    return [drawn.length, rows.length];
  };
  assert.deepEqual(await whole([]), [ROWS_AT_ONCE, 30]);
  assert.deepEqual(await whole(["board:site"]), [ROWS_AT_ONCE, 25]);
});

test("a long list is drawn from its top, its groups one after the other and the folded ones aside, then whole", async (t) => {
  idling(t);
  const cards = Array.from({ length: 20 }, (_, i) => waits(100 + i, "site", 900 - i)), list = Array.from({ length: 40 }, (_, i) => conv(`c${i}`, "talk", "idle", 5 + i));
  const drawn = async (folded: string[]) => {
    const m = await mount(Threads, props(list, { cards, folded }));
    const rows = () => m.findAll(".hand-group").map((g) => g.querySelectorAll("li[data-test=thread]").length);
    const first = rows();
    await listsDrawnTo();
    const then = rows();
    m.unmount();
    return [first, then];
  };
  assert.deepEqual(await drawn([]), [[20, 10], [20, 40]]);
  assert.deepEqual(await drawn(["board:site"]), [[0, 30], [0, 40]]);
});

test("a group unfolded once the list is whole is whole at once: its rows were counted while it was folded", async (t) => {
  idling(t);
  const cards = Array.from({ length: 35 }, (_, i) => waits(100 + i, "site", 900 - i)), list = Array.from({ length: 40 }, (_, i) => conv(`c${i}`, "talk", "idle", 5 + i));
  const m = await mount(Threads, props(list, { cards, folded: ["board:site"] }));
  await listsDrawnTo();
  await m.set({ folded: [] });
  assert.deepEqual(m.findAll(".hand-group").map((g) => g.querySelectorAll("li[data-test=thread]").length), [35, 40]);
});

test("a view where one row changed draws that row again, and no other", async () => {
  const at = props(mixed);
  const m = await mount(Threads, at);
  m.updates();
  const groups = at.view.groups.map((g) => ({ ...g, rows: g.rows.map((r) => (r.key === "b" ? { ...r, minutes: r.minutes + 1 } : r)) }));
  await m.set({ view: { ...at.view, groups } });
  assert.equal(m.updates().ThreadRow, 1);
});
