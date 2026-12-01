import { afterEach, test } from "node:test";
import { ref } from "vue";
import assert from "node:assert/strict";
import { mount as mounting } from "../../../../../test/mount.ts";
import { useState } from "../../../../../test/nuxt.ts";
import { ADVICE, GROUPS, QUESTIONS, WAITING, detail as card } from "../../../test/fixtures.ts";
import TalkAsks from "./TalkAsks.vue";

// The Session layer's own scroll helper, which the thread draws with: stood in for here (its tests are the Session layer's).
// Set before each test, not once when the file is read: the files of a process share their globals, and the last one read to stand in
// for this helper would otherwise be the one every test draws with, whatever its file.
let follows = 0;   // how many times the thread was asked to stay stuck to its bottom
const stickyScroll = () => ({ atBottom: ref(true), measure() {}, toBottom() {}, follow() { follows += 1; }, leave() {} });

const NOW = Date.parse("2026-11-09T10:17:00Z");
const mounted: (() => void)[] = [];
// The stand-in is installed at each mount, not when the file loads: the files of a process share their globals, and the root hooks of other files
// (Outline, ChangeDiff) delete theirs after every test; `afterEach` gives back what it found. It never deletes `useStickyScroll` outright: other
// files stand it in once, when they load (Dashboard, RelationsJoin, Steward, ThreadPane), and this root hook runs after every test of the process.
let found: { had: boolean; value: unknown } | undefined;
const mount = async (...args: Parameters<typeof mounting>) => { const g = globalThis as Record<string, unknown>; found ??= { had: "useStickyScroll" in g, value: g.useStickyScroll }; Object.assign(globalThis, { IntersectionObserver: Observer, useStickyScroll: stickyScroll }); const m = await mounting(...args); mounted.push(m.unmount); return m; };

/** An IntersectionObserver that the test drives: it says what each element observed does (`see`). */
const observed: { cb: (e: unknown[]) => void; els: Element[]; gone: boolean }[] = [];
class Observer {
  els: Element[] = []; gone = false; cb: (e: unknown[]) => void;
  constructor(cb: (e: unknown[]) => void) { this.cb = cb; observed.push(this); }
  observe(el: Element) { this.gone = false; this.els.push(el); }
  unobserve() {}
  disconnect() { this.gone = true; this.els = []; }
}
const see = (visible: boolean) => { for (const o of observed.filter((x) => !x.gone)) o.cb(o.els.map((target) => ({ target, isIntersecting: visible }))); };
afterEach(() => { delete (globalThis as Record<string, unknown>).IntersectionObserver; if (found) { if (found.had) (globalThis as Record<string, unknown>).useStickyScroll = found.value; else delete (globalThis as Record<string, unknown>).useStickyScroll; found = undefined; } for (const unmount of mounted.splice(0)) unmount(); observed.length = 0; useState("nav-narrow", () => false).value = false; });

// The fixture card carries an open questionnaire in its groups: these tests have none unless they say so.
const detail = (more: Parameters<typeof card>[0] = {}) => card({ groups: [], ...more });
const handler = { id: "id-1", name: "card-42" } as never;
const CHAT = { runs: [], queue: [], last: null, waiting: false } as never;   // a thread with nothing in it yet
const props = (more = {}) => ({ detail: detail({ waiting: [WAITING], handler }), chat: CHAT, now: NOW, telling: false, told: "", replying: false, replyFailure: "", message: "", files: [], ...more });
const send = (find: (s: string) => Element | null) => find("[data-test=card-tell]")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", metaKey: true, bubbles: true, cancelable: true }));

test("without a conversation, the asks and the field are there (no handler, or the thread still loading)", async () => {
  for (const more of [{ chat: null }, { chat: null, detail: detail({ waiting: [WAITING], handler: null }) }]) {
    const { find, unmount } = await mount(TalkAsks, props(more));
    assert.ok(find("[data-test=card-ask-14]"), "the ask is a bubble");
    assert.ok(find("[data-test=card-tell]"), "the field is there");
    assert.equal(find("[data-test=thread]"), null);
    unmount();
  }
});

test("with a conversation, the asks end its thread and the field is its footer", async () => {
  const { find } = await mount(TalkAsks, props());
  assert.ok(find("[data-test=thread] [data-test=chat] [data-test=card-ask-14]"));
  assert.ok(find("[data-test=thread] .chat__footer [data-test=card-tell]"));
});

test("the field answers the last ask that waits: a chip says so, and sending emits a reply bound to the line, not a tell", async () => {
  const { find, emitted, set } = await mount(TalkAsks, props({ message: "Une seule." }));
  assert.match(find("[data-test=card-talk-chip]")!.textContent!, /En réponse à\s*:\s*Une page ou deux \?/);
  assert.equal(find("[data-test=composer]")!.getAttribute("data-surface"), "reply");
  assert.notEqual(find("[data-test=card-ask-14]")!.getAttribute("data-target"), null);
  send(find);
  assert.deepEqual(emitted.reply, [[{ kind: "answer", to: 14 }]]);
  assert.equal(emitted.tell, undefined);
  await set({ detail: detail({ waiting: [WAITING, { ...WAITING, id: 20, text: "Et le tri ?" }], handler }) });
  assert.match(find("[data-test=card-talk-chip]")!.textContent!, /Et le tri \?/, "a new ask becomes the target");
});

test("✕ answers nothing: the message goes to the agent as a tell and the draft is untouched", async () => {
  const { find, emitted } = await mount(TalkAsks, props({ message: "Brouillon." }));
  (find("[data-test=card-talk-chip-drop]") as HTMLButtonElement).click();
  await Promise.resolve();
  assert.equal(find("[data-test=card-talk-chip]"), null);
  assert.equal(find("[data-test=composer]")!.getAttribute("data-surface"), "card-handler");
  assert.equal((find("[data-test=card-tell]") as HTMLTextAreaElement).value, "Brouillon.");
  send(find);
  assert.equal(emitted.reply, undefined);
  assert.equal(emitted.tell?.length, 1);
  assert.equal(emitted["update:message"], undefined, "the draft was not rewritten");
});

test("« Répondre à celle-ci » moves the chip to that ask", async () => {
  const waiting = [WAITING, { ...WAITING, id: 20, text: "Et le tri ?" }];
  const { find, emitted } = await mount(TalkAsks, props({ detail: detail({ waiting, handler }), message: "Oui." }));
  (find("[data-test=card-ask-14] [data-test=card-ask-pick]") as HTMLButtonElement).click();
  await Promise.resolve();
  assert.match(find("[data-test=card-talk-chip]")!.textContent!, /Une page ou deux/);
  assert.equal(find("[data-test=card-ask-20] [data-test=card-ask-pick]") !== null, true);
  send(find);
  assert.deepEqual(emitted.reply, [[{ kind: "answer", to: 14 }]]);
});

test("a line that takes several kinds of answer: the first is the field's, the others are quiet buttons by the chip", async () => {
  const line = { ...WAITING, answerable: [...WAITING.answerable, { id: "drop", label: "Écarter la question", by: "", answers: "question" }] };
  const { find, emitted } = await mount(TalkAsks, props({ detail: detail({ waiting: [line], handler }), message: "Sans objet." }));
  (find("[data-test=card-talk-kind-drop]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.reply, [[{ kind: "drop", to: 14 }]]);
  assert.equal(find("[data-test=card-talk-kind-answer]"), null, "the first kind is the field's own button");
});

test("a line a session answers is never the target", async () => {
  const { find } = await mount(TalkAsks, props({ detail: detail({ waiting: [ADVICE], handler }) }));
  assert.equal(find("[data-test=card-talk-chip]"), null);
  assert.equal(find("[data-test=composer]")!.getAttribute("data-surface"), "card-handler");
});

test("a field with no ask to answer tells the agent", async () => {
  const { find, emitted } = await mount(TalkAsks, props({ detail: detail({ handler }), message: "Salut." }));
  send(find);
  assert.equal(emitted.tell?.length, 1);
  assert.equal(emitted.reply, undefined);
});

test("« En attente » badge: not on a wide screen; on a narrow one only when no ask that waits is on screen, and a click scrolls to the first", async () => {
  const waiting = [WAITING, { ...WAITING, id: 20 }];
  const { find } = await mount(TalkAsks, props({ detail: detail({ waiting, handler }) }));
  see(false);
  await Promise.resolve();
  assert.equal(find("[data-test=card-talk-badge]"), null, "wide screen");
  useState("nav-narrow", () => false).value = true;
  await Promise.resolve();
  assert.ok(find("[data-test=card-talk-badge]"), "narrow screen and out of sight");
  see(true);
  await Promise.resolve();
  assert.equal(find("[data-test=card-talk-badge]"), null, "one is on screen");
  see(false);
  await Promise.resolve();
  const scrolled: string[] = [];
  for (const el of document.querySelectorAll("[data-ask]")) (el as HTMLElement).scrollIntoView = () => { scrolled.push((el as HTMLElement).dataset.ask!); };
  (find("[data-test=card-talk-badge]") as HTMLButtonElement).click();
  assert.deepEqual(scrolled, ["14"]);
});

test("the observer is let go when the asks leave", async () => {
  const { unmount } = await mount(TalkAsks, props());
  unmount();
  assert.ok(observed.length > 0 && observed.every((o) => o.gone));
});

test("a refusal and the busy state are the reply's while there is a target, the tell's otherwise", async () => {
  const { find, set } = await mount(TalkAsks, props({ replyFailure: "la ligne 14 a déjà sa réponse", told: "pas de session" }));
  assert.match(find("[data-test=composer]")!.textContent!, /déjà sa réponse/);
  assert.doesNotMatch(find("[data-test=composer]")!.textContent!, /pas de session/);
  await set({ detail: detail({ handler }) });
  assert.match(find("[data-test=composer]")!.textContent!, /pas de session/);
});

test("the thread follows its tail: a new ask, or one answered, asks it to stay at the bottom; nothing else does", async () => {
  const { set } = await mount(TalkAsks, props());
  await Promise.resolve();
  const before = follows;
  await set({ now: NOW + 60_000 });
  await Promise.resolve();
  assert.equal(follows, before, "the clock moving is not a new ask");
  await set({ detail: detail({ waiting: [WAITING, { ...WAITING, id: 20 }], handler }) });
  await Promise.resolve();
  assert.ok(follows > before, "a new ask");
});

// A questionnaire still open: its two questions, none answered yet (deposit 12).
const OPEN = { ...QUESTIONS, versions: [{ ...QUESTIONS.versions[0]!, deposits: [{ ...QUESTIONS.versions[0]!.deposits[0]!, questions: QUESTIONS.versions[0]!.deposits[0]!.questions.map((q) => ({ ...q, answer: null })) }] }] };
const withForm = (more = {}) => props({ detail: detail({ handler, groups: [{ ...GROUPS[0]!, types: [OPEN] }] }), ...more });
const click = async (el: Element | null) => { (el as HTMLElement).click(); await new Promise((r) => setTimeout(r, 0)); };

test("an open questionnaire is a bubble of the thread, filled there, its drafts the page's", async () => {
  const { find, emitted } = await mount(TalkAsks, withForm());
  assert.ok(find("[data-test=card-ask-12] [data-test=card-question-mobile]"));
  assert.equal(find("[data-test=card-ask-12] [data-test=composer]"), null, "no field of its own in the bubble");
  await click(find("[data-test=card-answer-mobile-keep]"));
  assert.deepEqual(emitted["update:answerDrafts"]?.at(-1), [{ "12": { mobile: { option: "keep", other: false, free: "", notes: {} } } }]);
});

test("« Autre… » aims the field at the question; sending writes the draft (no tell, no reply) and empties the field", async () => {
  const { find, emitted } = await mount(TalkAsks, withForm({ message: "Ni l'un ni l'autre." }));
  assert.equal(find("[data-test=card-talk-chip]"), null, "a questionnaire is no target of itself");
  await click(find("[data-test=card-answer-other-mobile]"));
  assert.match(find("[data-test=card-talk-chip]")!.textContent!, /Garder la colonne \?.*Autre/);
  send(find);
  await new Promise((r) => setTimeout(r, 0));
  assert.deepEqual(emitted["update:answerDrafts"]?.at(-1), [{ "12": { mobile: { option: "", other: true, free: "Ni l'un ni l'autre.", notes: {} } } }]);
  assert.equal(emitted.tell, undefined);
  assert.equal(emitted.reply, undefined);
  assert.deepEqual(emitted["update:message"]?.at(-1), [""]);
  assert.equal(find("[data-test=card-talk-chip]"), null, "the field is free again");
});

test("« Envoyer les réponses » emits the answers with the deposit as their artifact", async () => {
  const { find, emitted } = await mount(TalkAsks, withForm());
  await click(find("[data-test=card-answer-mobile-keep]"));
  await click(find("[data-test=card-answer-tri-a]"));
  await click(find("[data-test=card-send]"));
  assert.deepEqual(emitted.answer, [[{ answers: [{ artifact: 12, question: "mobile", option: "keep", note: "" }, { artifact: 12, question: "tri", option: "a", note: "" }] }]]);
});
