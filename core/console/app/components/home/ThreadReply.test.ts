import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import type { HomeThread } from "../../utils/home.ts";
import ThreadReply from "./ThreadReply.vue";

const thread = (o: Partial<HomeThread> = {}): HomeThread => ({ key: "assignment:a1", type: "conversation", state: "director", agent: "Ravel", title: "T", place: "", since: "2026-11-27T10:00:00Z", minutes: 5, session: "s1", said: "Tu valides le découpage ?", ...o });
type Mounted = Awaited<ReturnType<typeof mount>>;
const area = (m: Mounted, scope = "") => m.find(`${scope} textarea`) as HTMLTextAreaElement;
const write = async (m: Mounted, el: HTMLTextAreaElement, text: string) => { el.value = text; el.dispatchEvent(new Event("input", { bubbles: true })); await m.set({ draft: text }); };
const submit = async (m: Mounted, el: HTMLTextAreaElement) => { el.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", ctrlKey: true, bubbles: true, cancelable: true })); await m.set({}); };

test("a conversation at the Director's hand shows what the agent last said, then a composer through which the text is written", async () => {
  const m = await mount(ThreadReply, { thread: thread() });
  assert.equal(m.find("[data-test=thread-said]")!.textContent!.trim(), "Tu valides le découpage ?");
  assert.ok(area(m, "[data-surface=reply]"), "BaseComposer, of the surface « reply »");
  await write(m, area(m), "Oui, vas-y.");
  await submit(m, area(m));
  assert.deepEqual(m.emitted.send![0], ["Oui, vas-y."]);
  assert.equal(area(m).value, "Oui, vas-y.", "631:C12 kept until the send is accepted: the parent empties it");
  assert.deepEqual(m.emitted.draft!.at(-1), ["Oui, vas-y."]);
  await m.set({ draft: "" });
  assert.equal(area(m).value, "");
});

test("a thread that said nothing shows no quotation; an empty draft sends nothing", async () => {
  const m = await mount(ThreadReply, { thread: thread({ said: "" }) });
  assert.equal(m.find("[data-test=thread-said]"), null);
  await submit(m, area(m));
  assert.equal(m.emitted.send, undefined);
});

test("the composer says why a send failed", async () => {
  const m = await mount(ThreadReply, { thread: thread(), failure: "mise en pause" });
  assert.match(m.find("[data-surface=reply]")!.textContent!, /mise en pause/);
});

test("a card's thread draws the questions that wait on it, each answered in place, and forwards the answer with its card", async () => {
  const line = { id: 4, actor: "a", actor_name: "Ravel", label: "", text: "Quel nom ?", answerable: [{ id: "answer", label: "" }] };
  const m = await mount(ThreadReply, { thread: thread({ type: "learning", card: 7, door: undefined, said: undefined, waiting: [line as never] }) });
  assert.equal(m.findAll("[data-test=question]").length, 1);
  assert.equal(m.find("[data-surface=reply][data-test=thread-reply]"), null);
  assert.equal(m.find("[data-test=thread-said]"), null, "no free composer on a card: its questions are what it is answered by");
  (m.find("[data-test=question-reply]") as HTMLElement).click();
  await m.set({});
  await write(m, area(m), "Aube");
  await submit(m, area(m));
  assert.deepEqual(m.emitted.answer![0], [7, { kind: "answer", to: 4, text: "Aube" }]);
});

test("« Annuler » closes it without sending", async () => {
  const m = await mount(ThreadReply, { thread: thread() });
  (m.find("[data-test=thread-reply-cancel]") as HTMLElement).click();
  assert.equal(m.emitted.cancel!.length, 1);
});

test("« Annuler » is offered only when the composer was opened by a gesture, not when the thread is simply at the Director's hand", async () => {
  const m = await mount(ThreadReply, { thread: thread(), cancellable: false });
  assert.equal(m.find("[data-test=thread-reply-cancel]"), null);
});

test("563:C5 a question of a card is compact when the reply is", async () => {
  const line = { id: 1, text: "Quel nom ?", actor_name: "Ravel", label: "", agent: "", has_face: false, answerable: [{ id: "answer" }] };
  const on = await mount(ThreadReply, { thread: thread({ card: 3, waiting: [line] as never }), compact: true });
  assert.ok(on.find("[data-test=question][data-compact]"));
  const off = await mount(ThreadReply, { thread: thread({ card: 3, waiting: [line] as never }) });
  assert.equal(off.find("[data-test=question][data-compact]"), null);
});

test("631:C11 a text begun elsewhere is in the field", async () => {
  assert.equal(area(await mount(ThreadReply, { thread: thread(), draft: "Commencé" })).value, "Commencé");
});
