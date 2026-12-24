import { afterEach, test } from "node:test";
import { ref } from "vue";
import assert from "node:assert/strict";
import { mount as mounting } from "../../../../../test/mount.ts";
import { useState } from "../../../../../test/nuxt.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import { ADVICE, GROUPS, QUESTIONS, WAITING, detail as card, journalLine } from "../../../test/fixtures.ts";
import TalkAsks from "./TalkAsks.vue";

startEach(import.meta.url);

// The Session layer's own scroll helper, which the thread draws with: stood in for here.
// Set before each test, not once when the file is read: the files of a process share their globals, and the last one read to stand in for this helper would be the one every test draws with.
let follows = 0;
const stickyScroll = () => ({ atBottom: ref(true), measure() {}, toBottom() {}, follow() { follows += 1; }, leave() {} });

const NOW = Date.parse("2026-11-09T10:17:00Z");
const mounted: (() => void)[] = [];
const IDLE = { session: { id: "id-1", name: "card-42", status: "idle", owner: "director" }, runs: [], messages: [] };
let session: unknown = IDLE;
const serve = () => { gateway.on("GET /api/sessions/id-1", () => session); gateway.on("GET /api/sessions/id-1/trace", { runs: [] }); };
// Installed at each mount, not when the file loads: the files of a process share their globals, and the root hooks of other files (Outline, ChangeDiff) delete theirs after every test.
// It never deletes `useStickyScroll` outright: other files stand it in once, when they load (Dashboard, RelationsJoin, Steward, ThreadPane), and this root hook runs after every test of the process.
let found: { had: boolean; value: unknown } | undefined;
const mount = async (...args: Parameters<typeof mounting>) => { const g = globalThis as Record<string, unknown>; found ??= { had: "useStickyScroll" in g, value: g.useStickyScroll }; Object.assign(globalThis, { IntersectionObserver: Observer, useStickyScroll: stickyScroll }); serve(); const m = await mounting(...args); await settle(); mounted.push(m.unmount); return m; };

const observed: { cb: (e: unknown[]) => void; els: Element[]; gone: boolean }[] = [];
class Observer {
  els: Element[] = []; gone = false; cb: (e: unknown[]) => void;
  constructor(cb: (e: unknown[]) => void) { this.cb = cb; observed.push(this); }
  observe(el: Element) { this.gone = false; this.els.push(el); }
  unobserve() {}
  disconnect() { this.gone = true; this.els = []; }
}
const see = (visible: boolean) => { for (const o of observed.filter((x) => !x.gone)) o.cb(o.els.map((target) => ({ target, isIntersecting: visible }))); };
afterEach(() => { session = IDLE; delete (globalThis as Record<string, unknown>).IntersectionObserver; if (found) { if (found.had) (globalThis as Record<string, unknown>).useStickyScroll = found.value; else delete (globalThis as Record<string, unknown>).useStickyScroll; found = undefined; } for (const unmount of mounted.splice(0)) unmount(); observed.length = 0; useState("nav-narrow", () => false).value = false; });

const detail = (more: Parameters<typeof card>[0] = {}) => card({ groups: [], ...more });
const handler = { id: "id-1", name: "card-42", status: "idle", runs: 0, pending: 0 } as never;
const props = (more = {}) => ({ detail: detail({ waiting: [WAITING], handler }), clock: () => NOW, telling: false, told: "", replying: false, replyFailure: "", message: "", files: [], ...more });
const send = (find: (s: string) => Element | null) => find("[data-test=card-tell]")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", metaKey: true, bubbles: true, cancelable: true }));

test("without a conversation, the asks and the field are there (no handler)", async () => {
  const { find } = await mount(TalkAsks, props({ detail: detail({ waiting: [WAITING], handler: null }) }));
  assert.ok(find("[data-test=card-ask-14]"), "the ask is a bubble");
  assert.ok(find("[data-test=card-tell]"), "the field is there");
  assert.ok(find("[data-test=card-talk-start]"));
  assert.equal(find("[data-test=thread]"), null);
  assert.deepEqual(gateway.calls.filter((c) => c.path.startsWith("/api/sessions")), [], "no handler, nothing read");
});

test("while the handler's thread is read, the asks and the field are there already", async () => {
  session = new Promise(() => {});
  const { find } = await mount(TalkAsks, props());
  assert.ok(find("[data-test=card-talk-start] [data-test=card-ask-14]"));
  assert.ok(find("[data-test=card-tell]"));
  assert.equal(find("[data-test=thread]"), null);
});

test("the handler's thread is read by its id", async () => {
  await mount(TalkAsks, props());
  assert.equal(gateway.to("GET /api/sessions/id-1").length, 1);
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
  await settle();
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
  await settle();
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
  await settle();
  assert.equal(find("[data-test=card-talk-badge]"), null, "wide screen");
  useState("nav-narrow", () => false).value = true;
  await settle();
  assert.ok(find("[data-test=card-talk-badge]"), "narrow screen and out of sight");
  see(true);
  await settle();
  assert.equal(find("[data-test=card-talk-badge]"), null, "one is on screen");
  see(false);
  await settle();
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
  await settle();
  const before = follows;
  await set({ clock: () => NOW + 60_000 });
  await settle();
  assert.equal(follows, before, "the clock moving is not a new ask");
  await set({ detail: detail({ waiting: [WAITING, { ...WAITING, id: 20 }], handler }) });
  await settle();
  assert.ok(follows > before, "a new ask");
});

const OPEN = { ...QUESTIONS, versions: [{ ...QUESTIONS.versions[0]!, deposits: [{ ...QUESTIONS.versions[0]!.deposits[0]!, questions: QUESTIONS.versions[0]!.deposits[0]!.questions.map((q) => ({ ...q, answer: null })) }] }] };
const withForm = (more = {}) => props({ detail: detail({ handler, groups: [{ ...GROUPS[0]!, types: [OPEN] }] }), ...more });
const click = async (el: Element | null) => { (el as HTMLElement).click(); await settle(); };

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
  await settle();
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

test("a new detail whose handler has a message more pending reads the thread again; the same detail does not", async () => {
  const { set } = await mount(TalkAsks, props());
  const reads = () => gateway.to("GET /api/sessions/id-1").length;
  const first = reads();
  await set({ detail: detail({ waiting: [WAITING], handler }), clock: () => NOW + 1000 });
  await settle();
  assert.equal(reads(), first, "the same marks, no read");
  await set({ detail: detail({ waiting: [WAITING], handler: { ...(handler as object), pending: 1 } as never }) });
  await settle();
  assert.equal(reads(), first + 1);
});

test("a longer journal (a reply was written) reads the thread again", async () => {
  const { set } = await mount(TalkAsks, props());
  const first = gateway.to("GET /api/sessions/id-1").length;
  await set({ detail: detail({ waiting: [], journal: [journalLine(17, { kind: "answer", to: 14 })], handler }) });
  await settle();
  assert.equal(gateway.to("GET /api/sessions/id-1").length, first + 1);
});

test("an answered ask stays in the tail until a run of the thread has begun after the answer", async () => {
  const answered = detail({ journal: [journalLine(14, { kind: "question", label: "Question au Directeur", text: "Une page ou deux ?", at: "2026-11-09T10:05:00Z" }), journalLine(17, { kind: "answer", label: "Réponse du Directeur", actor: "director", actor_name: "Directeur", text: "Une seule.", to: 14, at: "2026-11-09T10:09:00Z" })], handler });
  const run = (start: string) => ({ ...IDLE, runs: [{ id: 1, started_at: start, ended_at: start, result: "ok", cost_usd: 0.1, models: [], input_tokens: 1, output_tokens: 1 }] });
  session = run("2026-11-09T10:07:00Z");
  const before = await mount(TalkAsks, props({ detail: answered }));
  assert.ok(before.find("[data-test=thread] [data-test=card-ask-14]"));
  before.unmount();
  session = run("2026-11-09T10:12:00Z");
  assert.equal((await mount(TalkAsks, props({ detail: answered }))).find("[data-test=card-ask-14]"), null);
});

const DELEGATION = { key: "assignment:2", name: "po · pour card-handler", agent: "po", persona: "Clara Schumann", title: "Product Owner", has_face: false, depth: 1, by: "assignment:1", by_name: "Bach", session: "id-2", run: 1, state: "running", since: "2026-11-09T10:15:00Z", ended_at: null, cost_usd: 0, ask: "Cadre la carte.", said: "", failure: "" };
const delegating = (delegations: unknown[]) => { gateway.on("GET /api/cards/1", detail({ waiting: [WAITING], handler })); gateway.on("GET /api/cards/1/delegations", { card: 42, delegations }); };

test("453:C1 the delegations at work end the thread, before the asks that wait", async () => {
  serve();
  delegating([DELEGATION]);
  const { find, findAll } = await mount(TalkAsks, props());
  await settle();
  const block = find("[data-test=thread] [data-test=card-delegations]");
  assert.ok(block, "the block is in the tail of the thread");
  assert.ok(block!.compareDocumentPosition(find("[data-test=card-ask-14]")!) & Node.DOCUMENT_POSITION_FOLLOWING, "and comes before the ask");
  assert.equal(findAll("[data-test=card-delegation]").length, 1);
});

test("453:C1 the block is there with no ask at all", async () => {
  serve();
  delegating([DELEGATION]);
  const { find } = await mount(TalkAsks, props({ detail: detail({ waiting: [], handler }) }));
  await settle();
  assert.ok(find("[data-test=card-delegations]"));
});

test("453:C7 with no delegation shown, the thread is as it was: nothing of the block in the DOM", async () => {
  serve();
  delegating([]);
  const { find } = await mount(TalkAsks, props());
  await settle();
  assert.equal(find("[data-test=card-delegations]"), null);
  assert.equal(find("[data-test=card-delegations-status]"), null);
});

const mark = (more = {}) => ({ kind: "deposit", where: "during", run: 1, message: 0, type: "framing", label: "Cadrage", form: "file", version: 1, latest: 1, state: "current", at: "2026-11-09T10:05:00Z", actor: "id-1", actor_name: "card-42", files: [{ id: 41, name: "cadrage.md", pruned: false }], ...more });
const RUN = { id: "r1", n: 1, status: "done", started_at: "2026-11-09T10:00:00Z", ended_at: "2026-11-09T10:10:00Z", result: "Fait.", cost_usd: 0.1, models: [] };
const MARKS = [mark(), mark({ where: "reply", run: 1, type: "plan", label: "Plan", files: [{ id: 50, name: "plan.md", pruned: false }] }), mark({ where: "lead", run: 0, type: "note", label: "Note", files: [{ id: 30, name: "note.md", pruned: false }] })];

test("555:C1 each mark of the card is drawn at its anchor of the thread: the lead at its head, a deposit of a run before its answer, one made after it under it", async () => {
  session = { ...IDLE, runs: [RUN] };
  const { findAll } = await mount(TalkAsks, props({ detail: detail({ waiting: [], handler, marks: MARKS as never }) }));
  const order = findAll("[data-test=chat] [data-test=card-mark], [data-test=chat] [data-test=bubble]").map((e) => e.getAttribute("data-type") ?? e.textContent?.trim());
  assert.deepEqual(order, ["note", "framing", "Fait.", "plan"]);
});

test("555:C6 with no handler, the lead marks stand in the empty state before the asks", async () => {
  const { findAll } = await mount(TalkAsks, props({ detail: detail({ waiting: [WAITING], handler: null, marks: [MARKS[2]] as never }) }));
  const order = findAll("[data-test=card-talk-start] [data-test=card-mark], [data-test=card-talk-start] [data-test=card-ask-14]").map((e) => e.getAttribute("data-type") ?? "ask");
  assert.deepEqual(order, ["note", "ask"]);
});

test("555:C3 a mark that arrives with a new detail is drawn with no other act", async () => {
  session = { ...IDLE, runs: [RUN] };
  const { find, set } = await mount(TalkAsks, props({ detail: detail({ waiting: [], handler }) }));
  assert.equal(find("[data-test=card-mark]"), null);
  await set({ detail: detail({ waiting: [], handler, marks: [mark()] as never }) });
  assert.ok(find("[data-test=chat] [data-test=card-mark]"));
});

test("555:C4 a citation is drawn under the message that cites, and under the answer of its run", async () => {
  const message = { id: 7, at: "2026-11-09T10:01:00Z", sender: "director", sender_name: "Directeur", body: "Relis le cadrage", text: "Relis le cadrage", state: "read", run: "r1", files: [] };
  session = { ...IDLE, runs: [RUN], messages: [message] };
  const cites = [mark({ kind: "cite", where: "message", message: 7, files: [], actor: "", actor_name: "" }), mark({ kind: "cite", where: "reply", type: "plan", label: "Plan", files: [] })];
  const { findAll } = await mount(TalkAsks, props({ detail: detail({ waiting: [], handler, marks: cites as never }) }));
  const order = findAll("[data-test=chat] [data-test=card-mark], [data-test=chat] [data-test=bubble]").map((e) => e.getAttribute("data-type") ?? e.textContent?.trim());
  assert.deepEqual(order, ["Relis le cadrage", "framing", "Fait.", "plan"]);
});

test("631:C13 a handler's thread that cannot be read keeps the asks and the field, and does not say there is no handler", async () => {
  session = Promise.reject(gateway.failure(500, "boum"));
  (session as Promise<unknown>).catch(() => {});
  const { find } = await mount(TalkAsks, props());
  const start = find("[data-test=card-talk-start]")!;
  assert.ok(start.querySelector("[data-test=thread-failed]"));
  assert.ok(start.querySelector("[data-test=card-ask-14]"));
  assert.doesNotMatch(start.textContent!, /Pas de handler|La conversation se lit/);
});

test("on another Director's card, the asks of the thread say whose answer they wait for (UX 98)", async () => {
  const theirs = detail({ waiting: [WAITING], for_reader: false });
  theirs.card = { ...theirs.card, director_name: "Théo Marchand" };
  const { find } = await mount(TalkAsks, props({ detail: theirs }));
  assert.match(find("[data-test=card-ask-state]")!.textContent!, /Attend la réponse de Théo Marchand/);
});
