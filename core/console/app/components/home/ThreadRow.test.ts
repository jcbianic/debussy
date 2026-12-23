import { test, type TestContext } from "node:test";
import assert from "node:assert/strict";
import { createSSRApp, h } from "vue";
import { renderToString } from "vue/server-renderer";
import { i18n, inLanguage } from "../../../test/i18n.ts";
import { mount } from "../../../test/mount.ts";
import type { HomeThread } from "../../utils/home.ts";
import { allNear } from "../../utils/near.ts";
import ThreadRow from "./ThreadRow.vue";

const thread = (o: Partial<HomeThread> = {}): HomeThread => ({ key: "assignment:a1", type: "conversation", state: "agent", agent: "Ravel", title: "Découper les PR", place: "", since: "2026-11-27T10:00:00Z", minutes: 125, session: "s1", ...o });

test("a row says its agent, its title and its age, and tells a screen reader its type and its state", async () => {
  const { find } = await mount(ThreadRow, { thread: thread() });
  assert.match(find("[data-test=thread-agent]")!.textContent!, /Ravel/);
  assert.equal(find("[data-test=thread-open]")!.firstChild!.textContent, "Découper les PR");
  assert.match(find("[data-test=thread-age]")!.textContent!, /2\s?h/);
  assert.match(find("[data-test=thread-open] .sr-only")!.textContent!, /Conversation, En cours/);
});

const read = (el: Element) => { const own = el.cloneNode(true) as Element; own.querySelectorAll(".sr-only").forEach((x) => x.remove()); return own.textContent!.replace(/\s+/g, " ").trim(); };

test("UX 7: no row ends on « · », whoever holds the thread", async () => {
  for (const o of [{}, { type: "board", agent: "board-steward", title: "Le board « Boutique » d'Atelier Lumen.", place: "Boutique" }, { agent: "", direct: true }] as Partial<HomeThread>[]) {
    const { find } = await mount(ThreadRow, { thread: thread(o) });
    assert.doesNotMatch(read(find("li")!), /·/);
  }
});

test("UX 7: a board is named once per thread: by its title, else by its place", async () => {
  const titled = await mount(ThreadRow, { thread: thread({ type: "board", title: "Le board « Boutique » d'Atelier Lumen.", place: "Boutique" }) });
  assert.equal(titled.find("[data-test=thread-place]"), null);
  assert.equal(titled.find("li")!.textContent!.split("Boutique").length - 1, 1);
  const placed = await mount(ThreadRow, { thread: thread({ type: "board", title: "Ajoute une colonne", place: "Boutique" }) });
  assert.equal(placed.find("[data-test=thread-place]")!.textContent!.trim(), "Boutique");
});

test("UX 7: the age says what it is, « depuis 21 j », in French and in English", async () => {
  const old = { thread: thread({ minutes: 21 * 24 * 60 }) };
  assert.equal((await mount(ThreadRow, old)).find("[data-test=thread-age]")!.textContent!.replace(/\s/g, " "), "depuis 21 j");
  await inLanguage("en", async () => assert.match((await mount(ThreadRow, old)).find("[data-test=thread-age]")!.textContent!, /^for 21\s?d/));
});

test("UX 7: a direct session says it is the Director's own; no other thread does", async () => {
  const mine = await mount(ThreadRow, { thread: thread({ agent: "", title: "demo-vendredi", direct: true }) });
  assert.equal(mine.find("[data-test=thread-direct]")!.textContent, "votre session directe");
  assert.equal((await mount(ThreadRow, { thread: thread() })).find("[data-test=thread-direct]"), null);
  await inLanguage("en", async () => assert.equal((await mount(ThreadRow, { thread: thread({ direct: true }) })).find("[data-test=thread-direct]")!.textContent, "your direct session"));
});

test("the state is the border and the icon: yours, failed, working, in line, at rest, closed", async () => {
  for (const [state, label] of [["director", "À vous"], ["failed", "Échoué"], ["agent", "En cours"], ["queued", "En file"], ["idle", "Au repos"], ["closed", "Clos"]] as const) {
    const { find } = await mount(ThreadRow, { thread: thread({ state }) });
    assert.equal(find("li")!.getAttribute("data-state"), state);
    assert.equal(find("[data-test=thread-state]")!.getAttribute("title"), label);
  }
});

test("the type is told by an icon and its title, and the place only when there is one", async () => {
  const board = await mount(ThreadRow, { thread: thread({ type: "board", place: "Debussy" }) });
  assert.equal(board.find("[data-test=thread-type]")!.getAttribute("title"), "Steward du board");
  assert.equal(board.find("[data-test=thread-place]")!.textContent!.trim(), "Debussy");
  const instance = await mount(ThreadRow, { thread: thread({ type: "instance" }) });
  assert.equal(instance.find("[data-test=thread-type]")!.getAttribute("title"), "Steward de l'instance");
  assert.equal(instance.find("[data-test=thread-place]"), null);
});

test("a click opens the thread; a click with ⌘ or Ctrl asks for its page instead", async () => {
  const { find, emitted } = await mount(ThreadRow, { thread: thread() });
  const open = find("[data-test=thread-open]") as HTMLElement;
  open.dispatchEvent(new MouseEvent("click", { bubbles: true }));
  open.dispatchEvent(new MouseEvent("click", { bubbles: true, metaKey: true }));
  open.dispatchEvent(new MouseEvent("click", { bubbles: true, ctrlKey: true }));
  assert.equal(emitted.open!.length, 1);
  assert.equal(emitted.page!.length, 2);
  assert.equal((emitted.open![0]![0] as HomeThread).key, "assignment:a1");
});

test("a thread with no session yet has no page to ask for", async () => {
  const { find, emitted } = await mount(ThreadRow, { thread: thread({ session: "" }) });
  (find("[data-test=thread-open]") as HTMLElement).dispatchEvent(new MouseEvent("click", { bubbles: true, metaKey: true }));
  assert.equal(emitted.page, undefined);
});

test("a card's thread draws its stage as dots, the stage's name, and says « étape n sur N » to a screen reader", async () => {
  const { find, findAll } = await mount(ThreadRow, { thread: thread({ type: "learning", session: "", card: 7, step: { at: 1, of: 4, label: "Diff proposé" } }) });
  const dots = findAll("[data-test=thread-step] .steps i");
  assert.equal(dots.length, 4);
  assert.deepEqual(dots.map((d) => [d.hasAttribute("data-done"), d.hasAttribute("data-now")]), [[true, false], [false, true], [false, false], [false, false]]);
  assert.match(find("[data-test=thread-step]")!.textContent!, /Diff proposé/);
  assert.match(find("[data-test=thread-step] .sr-only")!.textContent!, /Étape 2 sur 4 : Diff proposé/);
  assert.equal(find("[data-test=thread-type]")!.getAttribute("title"), "Apprentissage");
});

test("a closed card's dots are all done and its outcome is told; one abandoned has none, only its outcome", async () => {
  const done = await mount(ThreadRow, { thread: thread({ type: "request", state: "closed", session: "", card: 9, outcome: "success", step: { at: 1, of: 2, label: "Faite" } }) });
  assert.equal(done.findAll("[data-test=thread-step] .steps i[data-done]").length, 2);
  assert.equal(done.findAll("[data-test=thread-step] .steps i[data-now]").length, 0);
  assert.match(done.find("[data-test=thread-open] .sr-only")!.textContent!, /Requête, Clos, abouti/);
  const dropped = await mount(ThreadRow, { thread: thread({ type: "learning", state: "closed", session: "", card: 9, outcome: "failure", step: null }) });
  assert.equal(dropped.find("[data-test=thread-step]"), null);
  assert.match(dropped.find("[data-test=thread-open] .sr-only")!.textContent!, /Apprentissage, Clos, abandonné/);
});

test("a closed conversation says « Clos, fait » or « Clos, abandonné » in its state's title and to a screen reader, with ✓ or ✕ and its short word", async () => {
  const cases = [["done", "Clos, fait", "fait", "i-lucide-check"], ["dropped", "Clos, abandonné", "abandonné", "i-lucide-x"]] as const;
  for (const [outcome, told, word, icon] of cases) {
    const { find } = await mount(ThreadRow, { thread: thread({ state: "closed", outcome, place: "Debussy" }) });
    assert.equal(find("li")!.getAttribute("data-outcome"), outcome);
    assert.equal(find("[data-test=thread-state]")!.getAttribute("title"), told);
    assert.equal(find("[data-test=thread-state] *")!.getAttribute("data-icon"), icon);
    assert.match(find("[data-test=thread-open] .sr-only")!.textContent!, new RegExp(`Conversation, ${told}`));
    assert.equal(find("[data-test=thread-outcome]")!.textContent!.trim(), word);
    assert.equal(find("[data-test=thread-outcome]")!.getAttribute("aria-hidden"), "true");
    assert.equal(find("[data-test=thread-outcome]")!.nextElementSibling, find("[data-test=thread-place]"), "the word comes before the place");
  }
  const bare = await mount(ThreadRow, { thread: thread({ state: "closed" }) });
  assert.equal(bare.find("[data-test=thread-outcome]"), null);
  assert.equal(bare.find("li")!.getAttribute("data-outcome"), null);
});

test("a closed card is told the same: failure is ✕ and « Clos, abandonné », success ✓ and « Clos, abouti »", async () => {
  for (const [outcome, told, icon] of [["failure", "Clos, abandonné", "i-lucide-x"], ["success", "Clos, abouti", "i-lucide-check"]] as const) {
    const { find } = await mount(ThreadRow, { thread: thread({ type: "request", state: "closed", session: "", card: 9, outcome }) });
    assert.equal(find("[data-test=thread-state]")!.getAttribute("title"), told);
    assert.equal(find("[data-test=thread-state] *")!.getAttribute("data-icon"), icon);
  }
});

test("a thread with no agent says no empty « · », and a card's thread has no page of a session to ask for", async () => {
  const { find, emitted } = await mount(ThreadRow, { thread: thread({ type: "request", agent: "", session: "", card: 9 }) });
  assert.equal(find("[data-test=thread-agent]"), null);
  (find("[data-test=thread-open]") as HTMLElement).dispatchEvent(new MouseEvent("click", { bubbles: true, metaKey: true }));
  assert.equal(emitted.page!.length, 1, "its card's page");
});

const DOOR = { kind: "talk" as const, agent: "a", board: "", name: "n", about: "" };
const click = (el: Element | null) => (el as HTMLElement).dispatchEvent(new MouseEvent("click", { bubbles: true }));

test("a conversation at the Director's hand that can be replied to opens its reply under its row", async () => {
  const m = await mount(ThreadRow, { thread: thread({ state: "director", said: "Tu valides ?", door: DOOR }) });
  assert.equal(m.find("[data-test=thread-said]")!.textContent!.trim(), "Tu valides ?");
  const idle = await mount(ThreadRow, { thread: thread({ state: "director" }) });
  assert.equal(idle.find("[data-test=thread-said]"), null, "no door: nothing to reply by");
  const agent = await mount(ThreadRow, { thread: thread({ state: "agent", said: "x" }) });
  assert.equal(agent.find("[data-test=thread-said]"), null, "not at the Director's hand: no reply open");
});

test("a thread whose composer was asked (« Relancer ») shows it whatever its state, and cancelling says so", async () => {
  const th = thread({ state: "failed", door: DOOR });
  const m = await mount(ThreadRow, { thread: th, composing: true });
  assert.ok(m.find("[data-surface=reply]"));
  click(m.find("[data-test=thread-reply-cancel]"));
  assert.deepEqual(m.emitted.act![0], [{ act: "cancel", thread: th }]);
});

test("the menu's gestures leave the row as one `act` carrying the thread", async () => {
  const th = thread({ state: "failed" });
  const m = await mount(ThreadRow, { thread: th });
  click(m.find("[data-test=thread-menu]"));
  await m.set({});
  click(m.find("[data-act=relaunch]"));
  assert.deepEqual(m.emitted.act!.map((a) => a[0]), [{ act: "opened", thread: th }, { act: "relaunch", thread: th }]);
});

test("the menu's open and page are the row's own events, so that a click and the menu do the same", async () => {
  const m = await mount(ThreadRow, { thread: thread() });
  click(m.find("[data-test=thread-menu]"));
  await m.set({});
  click(m.find("[data-act=open]"));
  click(m.find("[data-test=thread-menu]"));
  await m.set({});
  click(m.find("[data-act=page]"));
  assert.equal(m.emitted.open!.length, 1);
  assert.equal(m.emitted.page!.length, 1);
});

test("a reply sent from the row leaves as `act` send, with the thread and the text", async () => {
  const th = thread({ state: "director", door: DOOR });
  const m = await mount(ThreadRow, { thread: th });
  const area = m.find("[data-surface=reply] textarea") as HTMLTextAreaElement;
  area.value = "Oui";
  area.dispatchEvent(new Event("input", { bubbles: true }));
  await m.set({ draft: "Oui" });
  assert.deepEqual(m.emitted.act!.at(-1), [{ act: "draft", thread: th, text: "Oui" }]);
  area.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", ctrlKey: true, bubbles: true, cancelable: true }));
  await m.set({});
  assert.deepEqual(m.emitted.act!.at(-1), [{ act: "send", thread: th, text: "Oui" }]);
});

test("a thread just made is marked, once, for the list to show it", async () => {
  assert.equal((await mount(ThreadRow, { thread: thread(), fresh: true })).find("li")!.hasAttribute("data-fresh"), true);
  assert.equal((await mount(ThreadRow, { thread: thread() })).find("li")!.hasAttribute("data-fresh"), false);
});

test("563 a late row carries the alarm clock before its age, and a row on time none", async () => {
  const late = await mount(ThreadRow, { thread: thread({ type: "card", state: "director", card: 4, late: true }) });
  assert.ok(late.find("[data-test=thread-late]"));
  assert.equal(late.find("[data-test=thread-late]")!.getAttribute("title"), "En retard");
  assert.equal((await mount(ThreadRow, { thread: thread({ type: "card", state: "director", card: 4 }) })).find("[data-test=thread-late]"), null);
});

const carded = (o: Partial<HomeThread> = {}) => mount(ThreadRow, { thread: thread({ type: "card", state: "director", agent: "", session: "", card: 5, word: "awaits", ...o }) });

test("631:C1 a card that awaits draws its gesture's icon: hand, hammer, alert", async () => {
  const cases = [["asks", "i-lucide-hand"], ["awaits", "i-lucide-gavel"], ["failed", "i-lucide-circle-alert"]] as const;
  for (const [word, icon] of cases) {
    const m = await carded({ word, waiting: word === "asks" ? [{ id: 1, text: "?", answerable: [], actor_name: "", label: "" }] as never : undefined });
    assert.equal(m.find("[data-test=thread-state] *")!.getAttribute("data-icon"), icon);
  }
  const talk = await mount(ThreadRow, { thread: thread({ state: "director" }) });
  assert.equal(talk.find("[data-test=thread-state] *")!.getAttribute("data-icon"), "i-lucide-hand", "a conversation draws its state");
  assert.equal(talk.find("[data-test=thread-state]")!.getAttribute("title"), "À vous");
  const closed = await carded({ type: "request", state: "closed", outcome: "success", word: undefined });
  assert.equal(closed.find("[data-test=thread-state] *")!.getAttribute("data-icon"), "i-lucide-check", "a card that awaits nothing draws its state");
});

test("563:C5 a card that leads to its page says the gesture's word, and « Trancher → » asks for the page", async () => {
  const m = await carded();
  const go = m.find("[data-test=thread-go]") as HTMLElement;
  assert.equal(go.textContent!.trim(), "Trancher →");
  go.dispatchEvent(new MouseEvent("click", { bubbles: true }));
  assert.equal(m.emitted.page!.length, 1);
  assert.equal((await carded({ word: "failed" })).find("[data-test=thread-go]")!.textContent!.trim(), "Voir pourquoi →");
});

test("563:C5 a card with a question has no button: it is answered in place; a conversation has none either", async () => {
  assert.equal((await carded({ word: "asks", waiting: [{ id: 1, text: "?", answerable: [], actor_name: "", label: "" }] as never })).find("[data-test=thread-go]"), null);
  assert.equal((await mount(ThreadRow, { thread: thread({ state: "director" }) })).find("[data-test=thread-go]"), null);
});

test("563:C5 the reason of a stop is read on the row", async () => {
  assert.equal((await carded({ word: "failed", why: "outil manquant" })).find("[data-test=thread-why]")!.textContent!.trim(), "outil manquant");
});

test("631:C1 a row under its board does not say the board's name again; off the boards it keeps its place", async () => {
  assert.equal((await mount(ThreadRow, { thread: thread({ type: "board", board: "debussy", place: "Debussy" }) })).find("[data-test=thread-place]"), null);
  assert.ok((await mount(ThreadRow, { thread: thread({ type: "request", session: "", card: 9, place: "Équipe RH" }) })).find("[data-test=thread-place]"));
});

test("563:C5 a learning or a request that awaits a verdict or failed says « Trancher → » or « Voir pourquoi → », with its gesture's icon", async () => {
  for (const [word, go, icon] of [["awaits", "Trancher →", "i-lucide-gavel"], ["failed", "Voir pourquoi →", "i-lucide-circle-alert"]] as const) {
    for (const type of ["learning", "request"] as const) {
      const m = await carded({ type, word });
      assert.equal(m.find("[data-test=thread-go]")!.textContent!.trim(), go);
      assert.equal(m.find("[data-test=thread-state] *")!.getAttribute("data-icon"), icon);
    }
  }
});

test("641:C9 a verdict's row says the cards it frees, each a link, one that waits for another too marked", async () => {
  const unblocks = [{ id: 610, still: [] }, { id: 621, still: [610] }];
  const { find, findAll } = await mount(ThreadRow, { thread: thread({ type: "card", state: "director", card: 609, unblocks }) });
  const line = find("[data-test=thread-frees]")!;
  assert.match(line.textContent!, /Débloque/);
  assert.deepEqual(findAll("[data-test=thread-frees] a").map((a) => [a.getAttribute("href"), a.textContent!.trim(), a.hasAttribute("data-partial")]), [["/cards/610", "610", false], ["/cards/621", "621", true]]);
  assert.match(line.getAttribute("title")!, /610/);
  const none = await mount(ThreadRow, { thread: thread({ type: "card", state: "director", card: 1, unblocks: [] }) });
  assert.equal(none.find("[data-test=thread-frees]"), null);
});

test("631:C6 a row that can be closed carries ✓ and ✕, which close and open nothing", async () => {
  const th = thread({ state: "director", title: "Découper" });
  const m = await mount(ThreadRow, { thread: th });
  assert.equal(m.find("[data-act=close-done]")!.getAttribute("aria-label"), "Terminer « Découper »");
  click(m.find("[data-act=close-dropped]"));
  assert.deepEqual(m.emitted.act, [[{ act: "close", thread: th, outcome: "dropped" }]]);
  assert.equal(m.emitted.open, undefined);
});

test("631:C9 no button while the agent works or the line holds it; a delegation at work draws ▷ in their place", async () => {
  for (const state of ["agent", "queued", "closed"] as const) assert.equal((await mount(ThreadRow, { thread: thread({ state }) })).find("[data-act=close-done]"), null, state);
  const busy = await mount(ThreadRow, { thread: thread({ state: "failed", working: true }) });
  assert.equal(busy.find("[data-act=close-done]"), null);
  assert.equal(busy.find("[data-test=thread-working]")!.getAttribute("title"), "Une délégation travaille encore");
  assert.equal((await mount(ThreadRow, { thread: thread({ state: "failed" }) })).find("[data-test=thread-working]"), null);
});

test("631:C6 a row held is marked, and one replied to says « répondu »", async () => {
  const said = await mount(ThreadRow, { thread: thread({ state: "agent", trace: "said" }) });
  assert.ok(said.find("li")!.hasAttribute("data-trace"));
  assert.equal(said.find("[data-test=thread-outcome]")!.textContent!.trim(), "répondu");
  const closed = await mount(ThreadRow, { thread: thread({ state: "closed", outcome: "done", trace: "closed" }) });
  assert.equal(closed.find("[data-test=thread-outcome]")!.textContent!.trim(), "fait");
});

test("631:C10 631:C12 a refusal is written under the row it concerns: the closing's under it, the send's above the field", async () => {
  const closing = await mount(ThreadRow, { thread: thread(), failed: { key: "assignment:a1", act: "close", why: "Ravel travaille" } });
  assert.equal(closing.find("[role=alert]")!.textContent!.trim(), "Clôture refusée : Ravel travaille");
  const sending = await mount(ThreadRow, { thread: thread({ state: "director", door: DOOR }), failed: { key: "assignment:a1", act: "send", why: "mise en pause" } });
  assert.match(sending.find("[data-surface=reply]")!.textContent!, /mise en pause/);
  assert.equal(sending.find("[data-test=thread-refused]"), null);
  const answering = await mount(ThreadRow, { thread: thread({ key: "card:3", card: 3, state: "director" }), failed: { key: "card:3", act: "send", why: "non" } });
  assert.match(answering.find("[data-test=thread-refused]")!.textContent!, /Réponse refusée : non/);
  assert.equal((await mount(ThreadRow, { thread: thread(), failed: { key: "assignment:other", act: "close", why: "x" } })).find("[role=alert]"), null);
});

// A row far from the screen: what comes near is said by the test. Installed by each test, not by a hook, which would run for every file of the process.
let observed: Element[] = [], cb: (seen: { isIntersecting: boolean; target: Element }[]) => void = () => {};
function watching(t: TestContext) {
  observed = [];
  const before = globalThis.IntersectionObserver;
  t.after(() => { globalThis.IntersectionObserver = before; });
  Object.assign(globalThis, { IntersectionObserver: class {
    constructor(f: typeof cb) { cb = f; }
    observe(el: Element) { observed.push(el); }
    unobserve(el: Element) { observed = observed.filter((x) => x !== el); }
    disconnect() { observed = []; }
  } });
}
const near = (seen = true) => cb([{ isIntersecting: seen, target: observed[0]! }]);
const words = (el: Element | null) => el!.textContent!.replace(/\s+/g, " ").trim();
const talk = thread({ state: "director", door: DOOR, said: "Tu valides ?", place: "Équipe RH", late: true });
const awaited = thread({ type: "request", state: "director", session: "", card: 9, place: "Requêtes", word: "failed", why: "outil manquant", step: { at: 1, of: 4, label: "Diff proposé" } });

test("a row far from the screen says all that it says whole, and draws of what is pressed on it its words alone, until it comes near; then it is whole for good", async (t) => {
  watching(t);
  for (const [th, light] of [[talk, ["thread-open"]], [awaited, ["thread-open", "thread-go"]]] as const) {
    const drawn = (of: Awaited<ReturnType<typeof mount>>) => ({
      far: of.find("li")!.hasAttribute("data-far"), said: words(of.find("li")), titles: of.findAll("[data-test=thread-state], [data-test=thread-type]").map((el) => el.getAttribute("title")),
      pressed: of.findAll("button, textarea").map((el) => el.getAttribute("data-test") ?? el.getAttribute("data-act") ?? el.tagName),
    });
    const near1 = await mount(ThreadRow, { thread: th });
    const whole = drawn(near1);
    assert.deepEqual([whole.far, observed.length], [false, 0], "one near waits for nothing");
    const m = await mount(ThreadRow, { thread: th, far: true });
    const far = drawn(m);
    assert.deepEqual([far.far, far.titles, far.pressed], [true, whole.titles, light]);
    for (const word of [th.agent, th.title, th.said, th.why, th.step?.label, th.place]) if (word) assert.ok(far.said.includes(word), word);
    near(false);
    await m.set({});
    assert.deepEqual(drawn(m), far, "still far");
    near();
    await m.set({});
    assert.deepEqual([drawn(m), observed.length], [whole, 0]);
  }
});

test("far or near, a click on its title opens it, and the keyboard's focus stays there when it is drawn whole", async (t) => {
  watching(t);
  const m = await mount(ThreadRow, { thread: talk, far: true });
  const title = m.find("[data-test=thread-open]") as HTMLElement;
  title.focus();
  title.click();
  assert.equal(m.emitted.open!.length, 1);
  near();
  await m.set({});
  assert.equal(m.find("li")!.hasAttribute("data-far"), false);
  assert.equal(document.activeElement, m.find("[data-test=thread-open]"));
});

test("the place of what a far row does not draw is kept, and gone it waits for nothing", async (t) => {
  watching(t);
  const m = await mount(ThreadRow, { thread: talk, far: true });
  assert.deepEqual([".thread__close", ".thread__menu", ".thread__reply .composer"].map((s) => m.find(s)!.matches(":empty")), [true, true, true]);
  m.unmount();
  assert.equal(observed.length, 0);
  const idle = await mount(ThreadRow, { thread: thread({ state: "agent" }), far: true });
  assert.deepEqual([idle.find(".thread__close"), idle.find(".composer")], [null, null], "none for what it will not draw");
});

test("the browser takes the light row the server drew, and draws it whole after: its HTML is never at odds", async (t) => {
  watching(t);
  const page = () => { const app = createSSRApp({ render: () => h(ThreadRow, { thread: talk, far: true }) }); app.use(i18n); return app; };
  const el = document.createElement("div");
  el.innerHTML = await renderToString(page());
  const said: unknown[] = [], warn = console.warn, error = console.error;
  console.warn = console.error = (...a: unknown[]) => { said.push(a[0]); };
  const app = page();
  try { app.mount(el); assert.ok(el.querySelector("[data-far]")); await allNear(); } finally { console.warn = warn; console.error = error; }
  assert.deepEqual(said.filter((x) => String(x).includes("ydration")), []);
  assert.ok(el.querySelector("[data-test=thread-menu]"));
  app.unmount();
});
