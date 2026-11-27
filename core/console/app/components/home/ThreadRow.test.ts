import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import type { HomeThread } from "../../utils/home.ts";
import ThreadRow from "./ThreadRow.vue";

const thread = (o: Partial<HomeThread> = {}): HomeThread => ({ key: "assignment:a1", type: "conversation", state: "agent", agent: "Ravel", title: "Découper les PR", place: "", said: "", since: "2026-11-27T10:00:00Z", minutes: 125, session: "s1", ...o });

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

test("what the agent said is shown only when the turn is the Director's", async () => {
  const mine = await mount(ThreadRow, { thread: thread({ state: "director", said: "Tu valides ?" }) });
  assert.equal(mine.find("[data-test=thread-said]")!.textContent, "Tu valides ?");
  const other = await mount(ThreadRow, { thread: thread({ state: "agent", said: "Tu valides ?" }) });
  assert.equal(other.find("[data-test=thread-said]"), null);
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
