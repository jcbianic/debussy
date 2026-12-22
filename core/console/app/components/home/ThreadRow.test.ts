import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import type { HomeThread } from "../../utils/home.ts";
import ThreadRow from "./ThreadRow.vue";

const thread = (o: Partial<HomeThread> = {}): HomeThread => ({ key: "assignment:a1", type: "conversation", state: "agent", agent: "Ravel", title: "Découper les PR", place: "", since: "2026-11-27T10:00:00Z", minutes: 125, session: "s1", ...o });

test("a row says its agent, its title and its age, and tells a screen reader its type and its state", async () => {
  const { find } = await mount(ThreadRow, { thread: thread() });
  assert.match(find("[data-test=thread-agent]")!.textContent!, /Ravel/);
  assert.equal(find("[data-test=thread-open]")!.firstChild!.textContent, "Découper les PR");
  assert.match(find("[data-test=thread-age]")!.textContent!, /2\s?h/);
  assert.match(find("[data-test=thread-open] .sr-only")!.textContent!, /Conversation, En cours/);
});

test("the state is the border and the icon: yours, failed, working, in line, at rest, closed", async () => {
  for (const [state, label] of [["director", "À toi"], ["failed", "Échoué"], ["agent", "En cours"], ["queued", "En file"], ["idle", "Au repos"], ["closed", "Clos"]] as const) {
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
  click(m.find("[data-test=thread-menu]"));
  await m.set({});
  click(m.find("[data-act=close-done]"));
  assert.deepEqual(m.emitted.act!.map((a) => a[0]), [{ act: "opened", thread: th }, { act: "relaunch", thread: th }, { act: "opened", thread: th }, { act: "close", thread: th, outcome: "done" }]);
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
  await m.set({});
  area.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", ctrlKey: true, bubbles: true, cancelable: true }));
  await m.set({});
  assert.deepEqual(m.emitted.act![0], [{ act: "send", thread: th, text: "Oui" }]);
});

test("a thread just made is marked, once, for the list to show it", async () => {
  assert.equal((await mount(ThreadRow, { thread: thread(), fresh: true })).find("li")!.hasAttribute("data-fresh"), true);
  assert.equal((await mount(ThreadRow, { thread: thread() })).find("li")!.hasAttribute("data-fresh"), false);
});

test("563 a late row carries the alarm clock before its age, and a row on time none", async () => {
  const late = await mount(ThreadRow, { thread: thread({ type: "card", state: "director", card: 4, late: true }), grouped: true });
  assert.ok(late.find("[data-test=thread-late]"));
  assert.equal(late.find("[data-test=thread-late]")!.getAttribute("title"), "En retard");
  assert.equal((await mount(ThreadRow, { thread: thread({ type: "card", state: "director", card: 4 }) })).find("[data-test=thread-late]"), null);
});

const grouped = (o: Partial<HomeThread> = {}) => mount(ThreadRow, { thread: thread({ type: "card", state: "director", agent: "", session: "", card: 5, word: "awaits", ...o }), grouped: true });

test("563:C5 in a group the first icon is the gesture's: hand, hammer, alert, bubble", async () => {
  const cases = [["asks", "i-lucide-hand"], ["awaits", "i-lucide-gavel"], ["failed", "i-lucide-circle-alert"]] as const;
  for (const [word, icon] of cases) {
    const m = await grouped({ word, waiting: word === "asks" ? [{ id: 1, text: "?", answerable: [], actor_name: "", label: "" }] as never : undefined });
    assert.equal(m.find("[data-test=thread-state] *")!.getAttribute("data-icon"), icon);
    assert.equal(m.find("li")!.getAttribute("data-grouped"), "true");
  }
  const talk = await mount(ThreadRow, { thread: thread({ state: "director" }), grouped: true });
  assert.equal(talk.find("[data-test=thread-state] *")!.getAttribute("data-icon"), "i-lucide-message-circle");
});

test("563:C5 a card that leads to its page says the gesture's word, and « Trancher → » asks for the page", async () => {
  const m = await grouped();
  const go = m.find("[data-test=thread-go]") as HTMLElement;
  assert.equal(go.textContent!.trim(), "Trancher →");
  go.dispatchEvent(new MouseEvent("click", { bubbles: true }));
  assert.equal(m.emitted.page!.length, 1);
  assert.equal((await grouped({ word: "failed" })).find("[data-test=thread-go]")!.textContent!.trim(), "Voir pourquoi →");
});

test("563:C5 a card with a question has no button: it is answered in place; a conversation has none either", async () => {
  assert.equal((await grouped({ word: "asks", waiting: [{ id: 1, text: "?", answerable: [], actor_name: "", label: "" }] as never })).find("[data-test=thread-go]"), null);
  assert.equal((await mount(ThreadRow, { thread: thread({ state: "director" }), grouped: true })).find("[data-test=thread-go]"), null);
});

test("563:C5 the reason of a stop is read on the row; out of a group nothing changes", async () => {
  assert.equal((await grouped({ word: "failed", why: "outil manquant" })).find("[data-test=thread-why]")!.textContent!.trim(), "outil manquant");
  const plain = await mount(ThreadRow, { thread: thread({ type: "card", state: "director", session: "", card: 5, word: "failed", why: "x" }) });
  assert.equal(plain.find("[data-test=thread-go]"), null);
  assert.equal(plain.find("[data-test=thread-why]"), null);
  assert.equal(plain.find("li")!.getAttribute("data-grouped"), null);
  assert.equal(plain.find("[data-test=thread-state] *")!.getAttribute("data-icon"), "i-lucide-hand");
});

test("563:C5 the alarm clock is the group's: out of a group a late row has none", async () => {
  assert.equal((await mount(ThreadRow, { thread: thread({ type: "request", state: "director", session: "", card: 4, late: true }) })).find("[data-test=thread-late]"), null);
});

test("563:C5 a learning or a request that awaits a verdict or failed says « Trancher → » or « Voir pourquoi → », with its gesture's icon", async () => {
  for (const [word, go, icon] of [["awaits", "Trancher →", "i-lucide-gavel"], ["failed", "Voir pourquoi →", "i-lucide-circle-alert"]] as const) {
    for (const type of ["learning", "request"] as const) {
      const m = await grouped({ type, word });
      assert.equal(m.find("[data-test=thread-go]")!.textContent!.trim(), go);
      assert.equal(m.find("[data-test=thread-state] *")!.getAttribute("data-icon"), icon);
    }
  }
});

test("563:C5 a conversation in a group says « Reprendre »: the gesture's icon is titled with it", async () => {
  const m = await mount(ThreadRow, { thread: thread({ state: "director" }), grouped: true });
  assert.equal(m.find("[data-test=thread-state]")!.getAttribute("title"), "Reprendre");
  assert.match(m.find("[data-test=thread-state] .sr-only")!.textContent!, /Reprendre/);
  const card = await grouped({ word: "awaits" });
  assert.equal(card.find("[data-test=thread-state]")!.getAttribute("title"), "Trancher");
  assert.equal((await mount(ThreadRow, { thread: thread({ state: "director" }) })).find("[data-test=thread-state]")!.getAttribute("title"), "À toi", "out of a group, the state");
});

test("641:C9 a verdict's row says the cards it frees, each a link, one that waits for another too marked", async () => {
  const unblocks = [{ id: 610, still: [] }, { id: 621, still: [610] }];
  const { find, findAll } = await mount(ThreadRow, { thread: thread({ type: "card", state: "director", card: 609, unblocks }), grouped: true });
  const line = find("[data-test=thread-frees]")!;
  assert.match(line.textContent!, /Débloque/);
  assert.deepEqual(findAll("[data-test=thread-frees] a").map((a) => [a.getAttribute("href"), a.textContent!.trim(), a.hasAttribute("data-partial")]), [["/cards/610", "610", false], ["/cards/621", "621", true]]);
  assert.match(line.getAttribute("title")!, /610/);
  const none = await mount(ThreadRow, { thread: thread({ type: "card", state: "director", card: 1, unblocks: [] }) });
  assert.equal(none.find("[data-test=thread-frees]"), null);
});
