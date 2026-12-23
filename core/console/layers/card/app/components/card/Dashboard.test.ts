import { afterEach, test } from "node:test";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { h, nextTick, ref } from "vue";
import { mount as mounting } from "../../../../../test/mount.ts";
import { ADVICE, AWAITED, CAPTURES, COURSE, DAG, DEMO, GROUPS, SHELVES, WAITING, SERVER, detail, PR } from "../../../test/fixtures.ts";
import { CARD_TALK_TAB, type CardDetail, type CardHeldDecision } from "../../utils/cards.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import { relationsFixture } from "../../../../../test/relations.ts";
import Dashboard from "./Dashboard.vue";

// What a test mounts is unmounted after it: the Relations view's animation would go on asking frames in the next test file (the files of a process share their globals).
startEach(import.meta.url);
const mounted: (() => void)[] = [];
const mount = async (...args: Parameters<typeof mounting>) => {
  gateway.on("GET /api/sessions/s1", { session: { id: "s1", name: "card-42", status: "idle", owner: "director" }, runs: [], messages: [] });
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  const m = await mounting(...args);
  await settle();
  mounted.push(m.unmount);
  return m;
};
afterEach(() => { for (const unmount of mounted.splice(0)) unmount(); });

const NOW = Date.parse("2026-11-09T10:17:00Z");
// Every question answered, unless a test says otherwise: the default fixture still has one open, which hides the decisions.
const answered = (more = {}) => detail({ groups: GROUPS.map((g) => ({ ...g, types: g.types.map((t) => ({ ...t, open: 0 })) })), ...more });
// The verdict is a region's (CardVerdictRegion): the page puts it in the `verdict` slot while the band is shown; here, a stand-in.
const verdict = { verdict: () => h("div", { "data-test": "card-decisions" }, "la région") };
const props = (more = {}) => ({ detail: answered(), tab: "demo", clock: () => NOW, reading: { texts: {} }, lines: [], ...more });

test("a card's page draws its rail, its bar of tabs, the open type and, at its foot, what it awaits: the description and the totals are the rail's", async () => {
  const { find } = await mount(Dashboard, props(), verdict);
  assert.ok(!find("[data-test=card-brief]"), "the description is the rail's");
  assert.ok(!find("[data-test=card-totals]"), "the totals are the rail's");
  assert.ok(find("[data-test=card-artifact-bar] [data-test=card-tab-demo]"), "the pieces are the bar's");
  assert.equal(find("[data-test=card-course] [data-test=card-tab-demo]"), null, "not the rail's");
  assert.equal(find("[data-test=card-tabs]"), null, "no tabs by category");
  assert.equal(find("[data-test=card-pieces]"), null, "no chips for the pieces of the verdict");
  assert.ok(find("[data-test=card-versions]"));
  assert.ok(find(".card-foot [data-test=card-decisions]"), "the verdict slot is the foot's, which shows with it");
});

test("without a verdict slot, the foot draws no decision and, with nothing else to say, no foot", async () => {
  const { find } = await mount(Dashboard, props());
  assert.equal(find("[data-test=card-decisions]"), null);
  assert.equal(find(".card-foot"), null);
});

const HELD: CardHeldDecision = { ...AWAITED, reasons: [{ kind: "missing" as const, who: "handler" as const, what: "", type: "demo", label: "La démo", count: 0, line: 0 }, { kind: "question" as const, who: "director" as const, what: "", type: "questions", label: "Les questions", count: 0, line: 0 }] };

test("544:C5 a decision asked and not receivable closes the foot: a lock, its pills and its hand, no option, nothing « sans attendre »", async () => {
  const { find } = await mount(Dashboard, props({ detail: detail({ awaited: [], held: [HELD] }) }));
  assert.ok(find("[data-test=card-held]"));
  assert.equal(find("[data-test=card-decisions]"), null);
  assert.equal(find("[data-test=card-ahead-open]"), null);
  assert.equal(find("[data-test=card-held] [data-test=card-option-validation-ok]"), null);
  assert.equal(find("[data-test=card-held-answer]"), null);
  assert.equal(find("[data-test=card-held]")!.hasAttribute("data-you"), true);
});

test("a file, a prototype and a captures tab have no head of their own; the panel is named by the open tab", async () => {
  const proto = { ...DEMO, form: "prototype" as const };
  const types = { file: DEMO, prototype: proto, captures: CAPTURES };
  for (const [form, type] of Object.entries(types)) {
    const { find } = await mount(Dashboard, props({ tab: type.type, detail: detail({ groups: [{ label: "", types: [type] }] }) }));
    assert.equal(find("[data-test=card-panel] h2"), null, form);
    assert.equal(find("[data-test=card-panel] .card-panel__head"), null, form);
  }
  const { find, set } = await mount(Dashboard, props());
  const panel = find("[role=tabpanel]")!;
  assert.equal(panel.getAttribute("aria-labelledby"), "card-tab-demo");
  await set({ tab: "journal" });
  assert.equal(panel.getAttribute("aria-labelledby"), "card-tab-journal");
  await set({ tab: "echange" });
  assert.equal(panel.hasAttribute("aria-labelledby"), false);
  assert.equal(panel.getAttribute("aria-label"), "Échange");
});

test("while an answer is awaited, the foot says so in one line; once given, the line is gone", async () => {
  const { find, set, emitted } = await mount(Dashboard, props({ detail: detail() }));
  assert.equal(find("[data-test=card-decisions]"), null);
  const line = find("[data-test=card-expected]")!;
  assert.match(line.textContent!, /^\s*Réponse attendue : Questions · 1 question ouverte\s*Répondre\s*$/);
  (find("[data-test=card-expected] button") as HTMLButtonElement).click();
  assert.deepEqual(emitted.tab, [["questions"]]);
  await set({ detail: answered() });
  assert.equal(find("[data-test=card-expected]"), null);
});

const CONTRACT = { type: "framing", criteria: 2, promised: 2, rows: [], tickets: 0, promise: null, commit: "", off: [], outside: [], structure: {}, tally: { verified: 1, unproven: 1 }, judged: true };

test("309:C5 the tally shows as soon as the contract is judged, as the CLI does", async () => {
  const { find, set } = await mount(Dashboard, props({ detail: answered({ contract: CONTRACT }) }));
  assert.ok(find(".card-foot [data-test=card-tally]"), "awaited and judged: shown at the foot");
  assert.match(find("[data-test=card-tally]")!.textContent ?? "", /1 vérifié.*1 sans preuve/s);
  await set({ detail: answered({ contract: { ...CONTRACT, judged: false } }) });
  assert.equal(find("[data-test=card-tally]"), null, "not at the validation: nothing to count yet");
  await set({ detail: answered({ contract: null }) });
  assert.equal(find("[data-test=card-tally]"), null, "no contract, no tally");
  await set({ detail: answered({ contract: CONTRACT, awaited: [] }) });
  assert.ok(find("[data-test=card-tally]"), "judged, nothing awaited: counted all the same");
});

test("a questionnaire's tab draws its questions; the journal's tab, the journal, filtered by no state", async () => {
  const { find, set } = await mount(Dashboard, props({ tab: "questions", detail: detail() }));
  assert.match(find("[data-test=card-panel]")!.textContent!, /Questions\s*1 version · 1 fichier · 1 question ouverte/);
  assert.ok(find("[data-test=card-questionnaire]"));
  await set({ tab: "journal" });
  assert.ok(find("[data-test=journal]"));
  assert.equal(find("[data-test=card-focus]"), null);
});

test("the metrics' tab draws the card's measure, as the rail's fold does; with none, it says « pas encore mesurée »", async () => {
  const rows = [{ metric: "lines", card: [{ name: "source_added", value: 120 }], repo: [{ name: "source", value: 4000 }], files: [], head: 120, reads: "value", why: "" }, { metric: "debts", card: null, repo: null, files: [], head: null, reads: "absent", why: "baseless" }];
  const measure = { at: "2026-11-30T13:06:12Z", commit: "3f2a1c4", dirty: false, suite: "full", reference: null, rows };
  const { find, set } = await mount(Dashboard, props({ tab: "metrics", detail: answered({ measure }) }));
  assert.equal(find("[data-test=card-panel]")!.getAttribute("aria-labelledby"), "card-tab-metrics");
  assert.match(find("[data-test=card-panel] [data-test=measure-module]")!.getAttribute("aria-label")!, /^Lignes nettes : \+120$/);
  assert.match(find("[data-test=card-panel] [data-test=measure-head]")!.textContent!, /suite complète · sans référence/);
  await set({ detail: answered({ measure: null }) });
  assert.equal(find("[data-test=measure-module]"), null);
  assert.match(find("[data-test=card-panel]")!.textContent!, /pas encore mesurée/);
  assert.ok(!/absente/.test(find("[data-test=card-panel]")!.textContent!));
});

test("the contract's tab is a titled panel that holds the contract slot, the dashboard knowing nothing of the contract", async () => {
  const contract = { type: "framing", criteria: 4, promised: 6, tickets: 0, promise: null, rows: [] };
  const { find } = await mount(Dashboard, props({ tab: "contract", detail: answered({ contract }) }), { contract: () => h("p", { "data-test": "slotted" }, "la région") });
  assert.equal(find("[data-test=card-panel]")!.getAttribute("aria-labelledby"), "card-tab-contract");
  assert.equal(find("[data-test=card-panel] h2")!.textContent, "Contrat");
  assert.match(find("[data-test=card-panel] small")!.textContent!, /cadrage promet/);
  assert.equal(find("[data-test=card-panel] [data-test=slotted]")!.textContent, "la région");
});

test("the metrics' tab draws the card's figures in three sections, Coût, Temps and Mesure, with no prop more than before", async () => {
  const { findAll } = await mount(Dashboard, props({ tab: "metrics", detail: answered({ measure: null }) }));
  assert.deepEqual(findAll("[data-test=card-panel] [data-test=figures-section]").map((s) => s.querySelector("h3")!.textContent), ["Coût", "Temps", "Mesure"]);
});

test("an archived card awaits nothing, and a card with no board has no stage to draw: its bar holds what was deposited, the Journal and the Timeline", async () => {
  const { find } = await mount(Dashboard, props({ detail: detail({ card: { ...detail().card, archived_at: "x" }, course: [] }) }));
  assert.equal(find("[data-test=card-decisions]"), null);
  assert.equal(find("[data-row^='stage:']"), null);
  assert.ok(find("[data-test=card-artifact-bar] [data-test=card-tab-demo]"));
  assert.ok(find("[data-test=card-artifact-bar] [data-test=card-tab-journal]"));
});

test("a captures type's tab draws its captures, not its files, and feedback on one is put in the buffer", async () => {
  gateway.on("GET /api/cards/1", detail({ groups: [{ label: "", types: [CAPTURES] }] }));
  const { find, emitted } = await mount(Dashboard, props({ tab: "screens", detail: detail({ groups: [{ label: "", types: [CAPTURES] }] }) }));
  assert.ok(find("[data-test=card-captures]"));
  assert.equal(find("[data-test=card-versions]"), null);
  const note = find("[data-test=card-note]") as HTMLTextAreaElement;
  note.value = "Trop sombre.";
  note.dispatchEvent(new Event("input"));
  await Promise.resolve();
  (find("[data-test=card-buffer-add]") as HTMLButtonElement).click();
  await settle();
  assert.equal(emitted.buffer, undefined, "the captures region puts it in the buffer itself (card 542)");
  assert.match(find("[data-test=card-captures]")!.textContent!, /En attente/);
});

test("a link type's tab draws its links and a button that asks the page to read them again; a file's tab has none", async () => {
  const withPr = detail({ groups: [...detail().groups, { label: "Livraison", types: [PR] }] });
  const { find, emitted, set } = await mount(Dashboard, props({ detail: withPr, tab: "pr", links: { 14: { id: 14, kind: "pull", state: "open", title: "" } } }));
  assert.match(find("[data-test=card-panel]")!.textContent!, /La PR\s*2 liens/);
  await set({ links: { 14: { id: 14, kind: "pull", state: "open", title: "" }, 15: { id: 15, kind: "pull", state: "merged", title: "" } } });
  assert.match(find("[data-test=card-panel]")!.textContent!, /La PR\s*2 PR/);
  await set({ links: { 14: { id: 14, kind: "pull", state: "open", title: "" }, 15: { id: 15, kind: "notion", state: "", title: "" } } });
  assert.match(find("[data-test=card-panel]")!.textContent!, /La PR\s*2 liens/, "a page of Notion among them: links");
  assert.equal(find("[data-test=card-link-14] [data-test=card-link-state]")!.textContent, "Ouverte");
  (find("[data-test=card-links-refresh]") as HTMLButtonElement).click();
  assert.equal(emitted.links?.length, 1);
  await set({ tab: "demo" });
  assert.equal(find("[data-test=card-links-refresh]"), null);
});

test("on the talk the course folds behind « Parcours », shut at first and again once a tab is opened (UX 32)", async () => {
  const { find, set } = await mount(Dashboard, props({ tab: "echange" }));
  const fold = find("[data-test=card-course-fold]") as HTMLButtonElement;
  assert.equal(fold.textContent!.trim(), "Parcours");
  assert.equal(fold.getAttribute("aria-expanded"), "false");
  assert.equal(find("[data-test=card-course]")!.id, fold.getAttribute("aria-controls"));
  assert.equal(find(".card-split")!.hasAttribute("data-course"), false);
  fold.click();
  await nextTick();
  assert.equal(fold.getAttribute("aria-expanded"), "true");
  assert.ok(find(".card-split")!.hasAttribute("data-course"));
  await set({ tab: "journal" });
  await nextTick();
  assert.equal(find(".card-split")!.hasAttribute("data-course"), false);
});

test("a card that touches no code has no Diff among its tools (UX 50)", async () => {
  const { find } = await mount(Dashboard, props({ tab: "demo", detail: detail({ codes: false }) }));
  assert.equal(!!find("[data-test=card-tab-diff]"), false);
  assert.ok(find("[data-test=card-tab-journal]"));
});

test("the diff tab is a titled panel that holds the diff slot, the dashboard knowing nothing of the diff", async () => {
  const { find } = await mount(Dashboard, props({ tab: "diff" }), { diff: () => h("p", { "data-test": "slotted" }, "la région") });
  assert.match(find("[data-test=card-panel]")!.textContent!, /Diff/);
  assert.equal(find("[data-test=card-panel] [data-test=slotted]")!.textContent, "la région");
  assert.equal(!!find("[data-test=card-versions]"), false);
});

test("523:C6 the Diff is among the tools, with its tally, whatever the stage", async () => {
  const { find, findAll, set } = await mount(Dashboard, props({ tab: "demo" }), { "diff-tally": () => h("span", { "data-test": "tally" }, "3/12") });
  assert.equal(find("[data-test=card-tab-diff] [data-test=tally]")!.textContent, "3/12");
  assert.deepEqual(findAll("[data-test=card-bar-tabs] [role=tab]").map((t) => t.id).filter((id) => ["card-tab-diff", "card-tab-metrics"].includes(id)), ["card-tab-diff", "card-tab-metrics"], "the first of the tools");
  (find("[data-test=card-stage-framing]") as HTMLElement).click();
  await nextTick();
  assert.equal(find("[data-test=card-tab-diff] [data-test=tally]")!.textContent, "3/12", "the choice of a stage does not take it away");
  assert.equal(findAll("[data-test=card-bar-tabs] [role=tab]").filter((t) => t.id === "card-tab-diff").length, 1, "once");
  await set({ tab: "diff" });
  assert.equal(find("[data-test=card-tab-diff]")!.getAttribute("aria-selected"), "true");
});

const chosen = (find: (s: string) => Element | null) => (find("[data-test=card-course] [data-stage][aria-pressed=true]")?.getAttribute("data-test") ?? "").replace("card-stage-", "");
const pieces = (findAll: (s: string) => Element[]) => findAll("[data-test=card-bar-tabs] [role=tab]").map((t) => t.id.replace("card-tab-", "")).filter((x) => !["diff", "metrics", "contract", "echange", "journal", "timeline"].includes(x));

test("the timeline's tab draws the journal told as time once it is read, and says it is being read until then", async () => {
  const timeline = {
    card: 1, start: "2026-11-09T10:00:00Z", end: "2026-11-09T11:00:00Z", live: true, total_s: 3600, split: { work_s: 600, job_run_s: 0, job_queued_s: 0, wait_s: 0, system_s: 3000 },
    cost_usd: 0, waiting_s: 0, friction: [], phases: [],
  };
  const { find, set } = await mount(Dashboard, props({ tab: "timeline", timeline: null }));
  assert.match(find("[data-test=card-panel]")!.textContent!, /Chronologie[\s\S]*La chronologie se lit/);
  assert.equal(find("[data-test=card-timeline]"), null);
  await set({ timeline });
  assert.match(find("[data-test=card-timeline-summary]")!.textContent!, /En cours depuis 1 h\./);
  assert.equal(find("[data-test=journal]"), null);
});

test("a question that waits is a line at the foot, with the decisions: no ticket, and « Répondre » opens the conversation", async () => {
  const waits = await mount(Dashboard, props({ tab: "demo", detail: answered({ waiting: [WAITING, ADVICE] }) }), verdict);
  assert.ok(waits.find(".card-foot [data-test=card-waiting]") && waits.find(".card-foot [data-test=card-decisions]"));
  const { find, emitted, set } = await mount(Dashboard, props({ tab: "demo", detail: answered({ waiting: [WAITING, ADVICE] }) }));
  assert.equal(find("[data-test^=card-ticket-]"), null, "no dashed ticket");
  assert.equal(find("[data-test=card-reply-14]"), null, "no field of its own");
  await set({ lecture: "tree" });
  (find("[data-test=card-waiting-open]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.tab?.at(-1), [CARD_TALK_TAB]);
  assert.deepEqual(emitted["update:lecture"]?.at(-1), ["chat"], "the conversation opens on the thread");
  await set({ detail: answered({ awaited: [], waiting: [WAITING] }) });
  assert.ok(find("[data-test=card-waiting]") && !find("[data-test=card-decisions]"));
  await set({ detail: answered({ awaited: [], waiting: [] }) });
  assert.equal(find(".card-foot"), null);
  await set({ detail: answered({ card: { ...answered().card, archived_at: "x" }, waiting: [WAITING] }) });
  assert.equal(find("[data-test=card-waiting]"), null);
});

test("on another Director's card the foot says whose answer the question waits for (UX 98)", async () => {
  const theirs = answered({ awaited: [], waiting: [WAITING], for_reader: false, card: { ...answered().card, director_name: "Théo Marchand" } });
  const { find } = await mount(Dashboard, props({ tab: "demo", detail: theirs }));
  assert.match(find("[data-test=card-waiting]")!.textContent!, /Une question attend Théo Marchand/);
});

test("on the conversation's thread the question is a bubble and the foot does not repeat it; on the conversation's other views, it does", async () => {
  const detailing = answered({ awaited: [], waiting: [WAITING] });
  const { find, set } = await mount(Dashboard, props({ tab: CARD_TALK_TAB, detail: detailing, lecture: "chat" }));
  assert.equal(find("[data-test=card-waiting]"), null);
  assert.equal(find(".card-foot"), null, "nothing else at the foot: no empty band");
  assert.ok(find("[data-test=card-talk-asks] [data-test=card-ask-14]"));
  await set({ lecture: "tree" });
  assert.ok(find("[data-test=card-waiting]"));
  await set({ lecture: "chat", tab: "journal" });
  assert.ok(find("[data-test=card-waiting]"), "another tab");
});

test("the conversation is drawn with and without a handler: the asks and the field are there either way", async () => {
  const waiting = [WAITING];
  const handler = { id: "id-1", name: "card-42", status: "done", archived: false } as never;
  const without = await mount(Dashboard, props({ tab: CARD_TALK_TAB, detail: answered({ waiting }) }));
  assert.ok(without.find("[data-test=card-talk-asks] [data-test=card-ask-14]") && without.find("[data-test=card-tell]"));
  const loading = await mount(Dashboard, props({ tab: CARD_TALK_TAB, detail: answered({ waiting, handler }) }));
  assert.ok(loading.find("[data-test=card-talk-asks] [data-test=card-ask-14]") && loading.find("[data-test=card-tell]"));
});

// The Session layer's own scroll helper, which the conversation draws with: stood in for here (its own tests are the Session layer's).
(globalThis as Record<string, unknown>).useStickyScroll = () => ({ atBottom: ref(true), measure() {}, toBottom() {}, follow() {}, leave() {} });
const CARD_HANDLER = { id: "s1", name: "card-42", status: "idle" } as unknown as CardDetail["handler"];

test("the talk tab draws the handler's conversation, its page and what to tell it; a message goes up", async () => {
  const { find, emitted } = await mount(Dashboard, props({ tab: "echange", detail: detail({ handler: CARD_HANDLER }), message: "Où en es-tu ?" }));
  assert.ok(find("[data-test=card-talk-view]"));
  assert.ok(find("[data-test=thread]"));
  assert.equal(find("[data-test=card-talk-page]")!.getAttribute("href"), "/observability/sessions/s1");
  find("[data-test=card-tell]")!.closest("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.tell, [[]]);
});

test("the talk tab of a card with no handler says the first message starts it; while the conversation is read, it says so", async () => {
  const { find, set } = await mount(Dashboard, props({ tab: "echange" }));
  assert.match(find("[data-test=card-talk-start]")!.textContent!, /le premier message le démarre/);
  assert.equal(find("[data-test=card-talk-page]"), null);
  await set({ detail: detail({ handler: CARD_HANDLER }) });
  assert.match(find("[data-test=card-talk-start]")!.textContent!, /La conversation se lit/);
  assert.ok(find("[data-test=card-tell]"));
});


test("the talk tab switches between the conversation and the tree of the card, drawn from its relations; its tabs stay in their column, as on every tab", async () => {
  const { find, findAll } = await mount(Dashboard, props({ tab: "echange", detail: detail({ handler: CARD_HANDLER }), relations: relationsFixture.card(2) as never }));
  assert.equal(find(".card-split")!.getAttribute("data-talk"), "true", "the talk is the one panel the page does not scroll (card.css)");
  assert.equal(find(".card-dash")!.getAttribute("data-talk"), "true", "the dashboard says it too, for card.css");
  assert.ok(find("[data-test=thread]"));
  assert.equal(find("[data-test=tree]"), null);
  (findAll("[data-test=card-talk-view] button").find((b) => b.textContent === "Arbre") as HTMLButtonElement).click();
  await nextTick();
  assert.ok(find("[data-test=tree]"));
  assert.equal(find("[data-test=tree]")!.getAttribute("data-inline"), "true", "no sheet over the card's page");
  assert.equal(find("[data-test=thread]"), null);
  assert.equal(findAll("[data-test=column]").length, 4, "the Director, card-42 and its two delegations: the relations' parties, not the sessions' tree");
  assert.equal(find("[data-test=tree-empty]"), null);
});

test("a click on a session of the tree asks the page to open that session, by its id", async () => {
  const { find, findAll, emitted } = await mount(Dashboard, props({ tab: "echange", lecture: "tree", detail: detail({ handler: CARD_HANDLER }), relations: relationsFixture.card(2) as never }));
  assert.ok(findAll("[data-test=card-talk-view] button").length > 0);
  find("[data-test=tree]")!.querySelector("[data-session=\"assignment:1\"]")!.dispatchEvent(new Event("click", { bubbles: true }));
  assert.deepEqual(emitted.session, [["s1"]]);
});

test("an handler alone in its tree says so; with no relations read yet, the tree view says it is being read; another tab keeps its columns", async () => {
  const alone = await mount(Dashboard, props({ tab: "echange", lecture: "tree", detail: detail({ handler: CARD_HANDLER }), relations: relationsFixture.card(0) as never }));
  assert.ok(alone.find("[data-test=tree-empty]"));
  const { find } = await mount(Dashboard, props({ tab: "echange", lecture: "tree", detail: detail({ handler: CARD_HANDLER }) }));
  assert.match(find("[data-test=card-panel]")!.textContent!, /L'arbre se lit/);
  const other = await mount(Dashboard, props({ tab: "journal" }));
  assert.equal(other.find(".card-split")!.getAttribute("data-talk"), null);
  assert.equal(other.find(".card-dash")!.getAttribute("data-talk"), null);
});

test("the panel fills the window's height (data-fill) on every tab: the piece has its own frame and its own scroll", async () => {
  // The dashboard carries it too: card.css reads it there rather than through `.card-dash:has(.card-split[data-fill]) > *`, which made Chrome restyle the whole page on every text the console changed.
  const fill = async (more: object) => {
    const { find } = await mount(Dashboard, props(more));
    const split = find(".card-split")!.getAttribute("data-fill");
    assert.equal(find(".card-dash")!.getAttribute("data-fill"), split, "the dashboard says what its panel says");
    return split;
  };
  assert.equal(await fill({ tab: "demo" }), "true", "a file type is shown by the stage");
  const proto = { ...DEMO, form: "prototype" as const };
  assert.equal(await fill({ tab: "demo", detail: answered({ groups: [{ ...GROUPS[0]!, types: [proto] }] }) }), "true");
  assert.equal(await fill({ tab: "echange", detail: detail({ handler: CARD_HANDLER }) }), "true", "the talk keeps it");
  for (const form of ["link", "questionnaire", "captures"] as const) {
    assert.equal(await fill({ tab: "demo", detail: answered({ groups: [{ ...GROUPS[0]!, types: [{ ...DEMO, form }] }] }) }), "true", form);
  }
  for (const tab of ["journal", "diff", "timeline"]) assert.equal(await fill({ tab }), "true", tab);
  const empty = await fill({ tab: "demo", detail: answered({ groups: [{ ...GROUPS[0]!, types: [{ ...DEMO, versions: [], count: 0 }] }] }) });
  assert.equal(empty, "true", "an empty panel keeps its frame: the foot never covers it");
});

test("a prototype's tab draws its frame, what it proposes before anything is written, and why the core refused what was sent", async () => {
  const page = { ...DEMO.versions[0]!.deposits[0]!, name: "variantes.html" };
  const proto: typeof DEMO = { ...DEMO, form: "prototype", count: 1, versions: [{ ...DEMO.versions[0]!, deposits: [page] }] };
  const shown = { ...detail(), groups: [{ label: "Revue", types: [proto] }] };
  const { find, emitted, set } = await mount(Dashboard, props({ detail: shown }));
  assert.ok(find("[data-test=card-prototype]"));
  assert.equal(find("[data-test=card-prototype-proposal]"), null);
  await set({ proposal: { type: "note", text: "Trop dense" }, prototypeFailure: "Réponse refusée : pas de question « tri »" });
  assert.match(find("[data-test=card-prototype-proposal]")!.textContent!, /écrire cette note au journal : « Trop dense »/);
  assert.match(find("[data-test=card-prototype-failure]")!.textContent!, /pas de question « tri »/);
  (find("[data-test=card-prototype-send]") as HTMLButtonElement).click();
  (find("[data-test=card-prototype-ignore]") as HTMLButtonElement).click();
  assert.deepEqual([emitted.sendPrototype?.length, emitted.dropPrototype?.length], [1, 1]);
  assert.equal((await mount(Dashboard, props({ proposal: { type: "note", text: "x" } }))).find("[data-test=card-prototype-proposal]"), null, "another tab shows none");
  assert.deepEqual(emitted.frame?.map(([, on]) => on), [true]);
});

const described = (count: number, description: string) => detail({ groups: [{ label: "", types: [{ ...DEMO, count, versions: count ? DEMO.versions : [], description }] }] });

test("an empty type's tab says, in place of a mute void, what its board says it must hold; with a file, or no description, nothing", async () => {
  const text = "Un GIF de dix secondes.\nSon plan d'action.";
  const { find, set } = await mount(Dashboard, props({ detail: described(0, text) }));
  assert.equal(find("[data-test=card-description]")!.textContent, text);
  await set({ detail: described(0, "") });
  assert.equal(find("[data-test=card-description]"), null);
  await set({ detail: described(2, text) });
  assert.equal(find("[data-test=card-description]"), null);
});

const star = () => {
  const r = relationsFixture.card(2);
  r.messages.push(relationsFixture.message("m7", "assignment:1", "assignment:2", { preamble: "You are d1", text: "do it", at: relationsFixture.T(3) }) as never);
  r.exchanges[1]!.messages.push("m7");
  return r;
};
const relating = (more = {}) => props({ tab: "echange", lecture: "relations", detail: detail({ handler: CARD_HANDLER }), relations: star(), ...more });
const clicked = (el: Element | null) => el!.dispatchEvent(new Event("click", { bubbles: true }));
const bubble = (find: (s: string) => Element | null, key: string) => find(`[data-test=relations-node][data-key="${key}"]`);

test("the talk tab has a third segment, Relations, that the page keeps in the address; it draws the star", async () => {
  const { findAll, emitted } = await mount(Dashboard, props({ tab: "echange", detail: detail({ handler: CARD_HANDLER }) }));
  assert.deepEqual(findAll("[data-test=card-talk-view] button").map((b) => b.textContent), ["Conversation", "Arbre", "Étoile"]);
  assert.match((await mount(Dashboard, props({ tab: "echange", lecture: "relations", detail: detail() }))).find("[data-test=relations-none]")!.textContent!, /l'étoile apparaîtra/);
  assert.match((await mount(Dashboard, props({ tab: "echange", lecture: "relations", detail: detail({ handler: CARD_HANDLER }) }))).find("[data-test=relations-loading]")!.textContent!, /L'étoile se lit/);
  clicked(findAll("[data-test=card-talk-view] button")[2]!);
  assert.deepEqual(emitted["update:lecture"], [["relations"]]);
  const open = await mount(Dashboard, relating());
  assert.equal(open.findAll("[data-test=relations-node]").length, 4);
  assert.ok(open.find("[data-test=relations-hint]"), "nothing is chosen yet");
  assert.equal(open.find("[data-test=thread]"), null);
});

test("a click on a delegation opens its exchange word for word, its brief apart; ◀ ▶ go from exchange to exchange; a click on the centre lets go", async () => {
  const { find, findAll } = await mount(Dashboard, relating());
  clicked(bubble(find, "assignment:2"));
  await nextTick();
  assert.equal(find("[data-test=relations-hint]"), null);
  assert.equal(find("[data-test=link-title]")!.textContent, "card-42 ⇄ d1");
  assert.deepEqual(findAll("[data-test=link-body]").map((e) => e.textContent), ["m1", "do it"]);
  assert.match(find("[data-test=link-brief]")!.textContent!, /brief de naissance.*You are d1/);
  assert.equal(find("[data-test=relations]")!.closest("[data-test=relations-view]")!.getAttribute("data-open"), "true", "a sheet on a narrow screen");
  clicked(find("[data-test=next]"));
  await nextTick();
  assert.equal(find("[data-test=link-title]")!.textContent, "card-42 ⇄ d2");
  clicked(bubble(find, "assignment:1"));
  await nextTick();
  assert.ok(find("[data-test=relations-hint]"));
});

test("a click on a line opens the same exchange; Escape and × close it", async () => {
  const { find } = await mount(Dashboard, relating());
  clicked(find("[data-test=relations-edge][data-key='assignment:3']"));
  await nextTick();
  assert.equal(find("[data-test=link-title]")!.textContent, "card-42 ⇄ d2");
  bubble(find, "assignment:3")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  await nextTick();
  assert.ok(find("[data-test=relations-hint]"));
  clicked(bubble(find, "director"));
  await nextTick();
  assert.equal(find("[data-test=link-title]")!.textContent, "Directeur ⇄ card-42");
  clicked(find("[data-test=close]"));
  await nextTick();
  assert.ok(find("[data-test=relations-hint]"));
  assert.equal(find("[data-test=relations-view]")!.getAttribute("data-open"), null);
});

test("while the relations are read, the view says so; a card with no handler says that", async () => {
  const waiting = await mount(Dashboard, relating({ relations: null }));
  assert.match(waiting.find("[data-test=card-panel]")!.textContent!, /L'étoile se lit/);
  const none = await mount(Dashboard, props({ tab: "echange", lecture: "relations", relations: null }));
  assert.match(none.find("[data-test=card-panel]")!.textContent!, /Pas de handler/);
  assert.equal(none.find("[data-test=card-tell]"), null);
});

const deep = () => {
  const r = star();
  r.parties[3]!.owner = "assignment:2"; r.parties[3]!.depth = 2;
  r.exchanges[2] = relationsFixture.exchange("assignment:2", "assignment:3", ["m2"]) as never;
  return r;
};

test("the centre asked by name is drawn at the centre, with its summary; a name nobody bears is the handler, with no error", async () => {
  const { find } = await mount(Dashboard, relating({ relations: deep(), centre: "d2" }));
  assert.equal(bubble(find, "assignment:3")!.getAttribute("data-center"), "true");
  assert.equal(find("[data-test=relations-summary] b")!.textContent, "d2");
  assert.equal(find("[data-slot=top]")!.getAttribute("data-key"), "assignment:2");
  const unknown = await mount(Dashboard, relating({ centre: "personne" }));
  assert.equal(bubble(unknown.find, "assignment:1")!.getAttribute("data-center"), "true");
});

test("a double-click on a delegation asks for its name in the address, and lets go of the choice; going up asks for its owner, then the handler", async () => {
  const { find, emitted, set } = await mount(Dashboard, relating({ relations: deep() }));
  clicked(bubble(find, "assignment:2"));
  await nextTick();
  assert.ok(find("[data-test=link-title]"));
  bubble(find, "assignment:2")!.dispatchEvent(new Event("dblclick", { bubbles: true }));
  await nextTick();
  assert.deepEqual(emitted["update:centre"], [["d1"]]);
  assert.equal(find("[data-test=link-title]"), null, "the choice is let go");
  await set({ centre: "d1" });
  bubble(find, "assignment:3")!.dispatchEvent(new Event("dblclick", { bubbles: true }));
  assert.deepEqual(emitted["update:centre"]!.at(-1), ["d2"], "a sub-delegation, seen from its owner");
  await set({ centre: "d2" });
  bubble(find, "assignment:3")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Backspace", bubbles: true }));
  assert.deepEqual(emitted["update:centre"]!.at(-1), ["d1"], "one step up, to its owner, by name");
  await set({ centre: "d1" });
  bubble(find, "assignment:2")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Backspace", bubbles: true }));
  assert.deepEqual(emitted["update:centre"]!.at(-1), [""]);
  await set({ centre: "" });
  const before = emitted["update:centre"]!.length;
  bubble(find, "assignment:1")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Backspace", bubbles: true }));
  assert.equal(emitted["update:centre"]!.length, before, "nothing above the handler");
});

test("the panel of an exchange offers « Centrer sur … », for a delegation and not for the Director", async () => {
  const { find, emitted } = await mount(Dashboard, relating());
  clicked(bubble(find, "director"));
  await nextTick();
  assert.equal(find("[data-test=relations-centre-on]"), null);
  clicked(bubble(find, "assignment:2"));
  await nextTick();
  assert.match(find("[data-test=link-actions]")!.textContent!, /Centrer sur d1/);
  clicked(find("[data-test=relations-centre-on]"));
  assert.deepEqual(emitted["update:centre"], [["d1"]]);
});

test("the summary lists the centre's exchanges, and a click on one opens it", async () => {
  const { find } = await mount(Dashboard, relating());
  clicked(find("[data-test=summary-exchange][data-key='assignment:3']"));
  await nextTick();
  assert.equal(find("[data-test=link-title]")!.textContent, "card-42 ⇄ d2");
});

const used = () => ({ "assignment:1": relationsFixture.instruments(), "assignment:2": relationsFixture.instruments({ party: "assignment:2", skills: [] }) });
const ringOf = (find: (s: string) => Element | null, who: string, kind: string) => find(`[data-test=relations-ring][data-who="${who}"][data-kind=${kind}]`);

test("the view asks the page to read the centre, then the delegate chosen too; the agents are drawn before anything comes", async () => {
  const { find, emitted } = await mount(Dashboard, relating({ instruments: {} }));
  assert.deepEqual(emitted.want!.at(-1), [["assignment:1"]]);
  assert.equal(find("[data-test=relations-node][data-key='assignment:2']") !== null, true);
  clicked(bubble(find, "assignment:2"));
  await nextTick();
  assert.deepEqual(emitted.want!.at(-1), [["assignment:1", "assignment:2"]]);
  clicked(bubble(find, "assignment:1"));
  await nextTick();
  assert.deepEqual(emitted.want!.at(-1), [["assignment:1"]]);
});

test("a click on the Tools ring of the centre unfolds its tools in the panel; a second click folds them", async () => {
  const { find, findAll } = await mount(Dashboard, relating({ instruments: used() }));
  clicked(ringOf(find, "assignment:1", "tools"));
  await nextTick();
  assert.equal(find("[data-test=instruments-head]")!.textContent, "Outils de card-42");
  assert.deepEqual(findAll("[data-test=relations-pill]").map((p) => p.getAttribute("data-row")), ["tool:Bash", "cmd:sed", "cmd:grep", "tool:Read"]);
  assert.equal(find("[data-test=relations-view]")!.getAttribute("data-open"), "true");
  clicked(ringOf(find, "assignment:1", "skills"));
  await nextTick();
  assert.equal(find("[data-test=instruments-head]")!.textContent, "Skills de card-42", "one ring at a time");
  assert.equal(findAll("[data-test=relations-pill]").length, 1);
  clicked(ringOf(find, "assignment:1", "skills"));
  await nextTick();
  assert.equal(find("[data-test=instruments-head]"), null);
  assert.ok(find("[data-test=relations-hint]"));
});

test("a pill of a command filters the calls of Bash in the panel; Escape lets go of the pill, then folds the ring", async () => {
  const { find, findAll } = await mount(Dashboard, relating({ instruments: used() }));
  clicked(ringOf(find, "assignment:1", "tools"));
  await nextTick();
  clicked(find("[data-test=relations-pill][data-row='cmd:sed']"));
  await nextTick();
  assert.equal(findAll("[data-test=instruments-tool][data-tool=Bash] [data-test=instruments-call]").length, 3);
  assert.equal(find("[data-test=instruments-command][data-command=sed]")!.getAttribute("aria-pressed"), "true");
  const esc = () => bubble(find, "assignment:1")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  esc();
  await nextTick();
  assert.equal(findAll("[data-test=instruments-tool][data-tool=Bash] [data-test=instruments-call]").length, 5);
  assert.ok(find("[data-test=instruments-head]"), "the ring is still open");
  esc();
  await nextTick();
  assert.equal(find("[data-test=instruments-head]"), null);
});

test("a delegate that is chosen offers « Ce qu'a utilisé » at the head of its exchange; the buttons unfold its rings, and moving to another one folds them", async () => {
  const { find, findAll } = await mount(Dashboard, relating({ instruments: used() }));
  clicked(bubble(find, "assignment:2"));
  await nextTick();
  assert.match(find("[data-test=link-actions]")!.textContent!, /Ce qu'a utilisé d1/);
  assert.deepEqual(findAll("[data-test=relations-used]").map((b) => b.textContent!.trim()), ["MCP · aucun MCP configuré", "Outils · 2 outils · 7 appels", "Skills · aucun"]);
  clicked(find("[data-test=relations-used][data-kind=skills]"));
  await nextTick();
  assert.equal(find("[data-test=instruments-head]")!.textContent, "Skills de d1");
  assert.equal(find("[data-test=instruments-empty]")!.textContent, "aucun skill activé par d1");
  clicked(bubble(find, "assignment:3"));
  await nextTick();
  assert.equal(find("[data-test=instruments-head]"), null, "the ring of the one let go is folded");
  clicked(bubble(find, "director"));
  await nextTick();
  assert.equal(find("[data-test=relations-used]"), null, "the Director used nothing");
});

test("the cursor of the frieze reads the card at that time: only who had come in is drawn, the panel says the rest is hidden; its end is the card as it is", async () => {
  const { find, findAll } = await mount(Dashboard, relating({ relations: relationsFixture.staircase() }));
  assert.equal(findAll("[data-test=relations-node]").length, 5);
  assert.equal(find("[data-test=relations-lecture]"), null);
  const range = find("[data-test=replay-cursor]") as HTMLInputElement;
  range.value = "169"; range.dispatchEvent(new Event("input", { bubbles: true }));
  await nextTick();
  assert.deepEqual(findAll("[data-test=relations-node]").map((n) => n.getAttribute("data-key")).sort(), ["assignment:1", "assignment:2", "director"]);
  assert.match(find("[data-test=relations-lecture]")!.textContent!, /^Lecture à 11:\d\d : ce qui vient après est masqué$/);
  range.value = "1000"; range.dispatchEvent(new Event("input", { bubbles: true }));
  await nextTick();
  assert.equal(findAll("[data-test=relations-node]").length, 5);
  assert.equal(find("[data-test=relations-lecture]"), null);
});

test("« Voir dans l'arbre » opens the Tree on the exchange chosen in the star, and the Tree's choice is still there when the star comes back", async () => {
  const { find, emitted, set } = await mount(Dashboard, relating());
  assert.equal(find("[data-test=relations-in-tree]"), null, "no exchange, nothing to see in the tree");
  clicked(bubble(find, "assignment:2"));
  await nextTick();
  clicked(find("[data-test=relations-in-tree]"));
  await nextTick();
  assert.deepEqual(emitted["update:lecture"]?.at(-1), ["tree"]);
  assert.deepEqual(emitted["update:pair"]?.at(-1), ["assignment:1|assignment:2"]);
  await set({ lecture: "tree", pair: "assignment:1|assignment:2" });
  assert.match(find("[data-test=link-panel]")!.textContent!, /card-42 ⇄ d1.*do it/s, "the tree opens on card-42 ⇄ d1");
  await set({ pair: "assignment:1|assignment:3" });
  assert.match(find("[data-test=link-panel]")!.textContent!, /card-42 ⇄ d2/);
  await set({ lecture: "relations" });
  assert.equal(find("[data-test=link-title]")!.textContent, "card-42 ⇄ d2", "chosen in the tree, still chosen in the star");
});

test("a click on the tree's message tells the page the pair it belongs to; with no pair held, the tree shows its first, as ever", async () => {
  const { find, emitted } = await mount(Dashboard, relating({ lecture: "tree" }));
  assert.match(find("[data-test=link-panel]")!.textContent!, /card-42 ⇄ d1/);
  clicked(find("[data-test=arrow]"));
  await nextTick();
  assert.deepEqual(emitted["update:pair"]?.at(-1), ["assignment:1|director"], "the first message of the card is the Director's");
});

test("moving the centre lets go of the exchange chosen", async () => {
  const { find, emitted } = await mount(Dashboard, relating({ pair: "assignment:1|assignment:2" }));
  assert.equal(find("[data-test=link-title]")!.textContent, "card-42 ⇄ d1");
  clicked(bubble(find, "assignment:1"));
  await nextTick();
  assert.deepEqual(emitted["update:pair"]?.at(-1), [null]);
});

test("the tree draws the Director's column and the engine's, and what a delegation wrote to the Director joins the Director's own exchange", async () => {
  const r = star();
  r.parties.push(relationsFixture.party("engine:sweep", { name: "balayage", kind: "other", depth: 0, runs: [] }) as never);
  r.messages.push(relationsFixture.message("m8", "engine:sweep", "assignment:1", { sender_name: "balayage", text: "réveil", at: relationsFixture.T(8) }) as never);
  r.exchanges.push(relationsFixture.exchange("engine:sweep", "assignment:1", ["m8"]) as never);
  r.messages.push(relationsFixture.message("j9", "assignment:1", "director", { kind: "journal", text: "plan prêt", at: relationsFixture.T(9) }) as never);
  r.exchanges[0]!.messages.push("j9");
  const { find, findAll } = await mount(Dashboard, relating({ lecture: "tree", relations: r, pair: "assignment:1|director" }));
  assert.equal(findAll("[data-test=column]").length, 5, "the Director, card-42, its two delegations, and the engine, outside the tree");
  assert.match(find("[data-test=link-panel]")!.textContent!, /Directeur ⇄ card-42.*↓1 ↑1/s);
  assert.match(find("[data-test=link-panel]")!.textContent!, /plan prêt/);
});

test("the version shown is given to the open type, and the one a chip asks for is told to the page", async () => {
  const framing = answered({ awaited: [] });
  const { find, emitted } = await mount(Dashboard, props({ detail: framing, tab: "framing", shown: 1, reading: { texts: { 3: "# v1", 5: "# v2" } } }));
  assert.equal(find("[data-test=card-version-tab-1]")!.getAttribute("aria-selected"), "true");
  assert.equal(find("[data-test=card-versions] .md h3")!.textContent, "v1");
  (find("[data-test=card-version-tab-2]") as HTMLElement).click();
  assert.deepEqual(emitted.version, [[2]]);
});

test("the fresh versions are given to the open type", async () => {
  const framing = answered({ awaited: [] });
  const { find } = await mount(Dashboard, props({ detail: framing, tab: "framing", shown: 1, fresh: [2], reading: { texts: {} } }));
  assert.match(find("[data-test=card-version-tab-2]")!.textContent!, /nouvelle/);
  assert.ok(find("[data-test=artifact-older]"));
});

const dagProps = (more = {}) => props({ detail: detail({ groups: [{ label: "Cadrage", types: [DAG] }] }), tab: "plan", ...more });

test("with the dag in navigation, the foot holds « Réponse attendue »", async () => {
  assert.ok((await mount(Dashboard, dagProps())).find("[data-test=card-expected]"));
});

test("with a box of a dag open, the foot does not: the box is the answer being given", async () => {
  const { find } = await mount(Dashboard, dagProps({ box: "donnees" }));
  assert.ok(find("[data-test=card-dag-box]"));
  assert.equal(!!find("[data-test=card-expected]"), false);   // a boolean: a failing diff of a DOM element never ends
});

test("with a box open, the decisions stay held back, and the foot is gone when nothing else waits", async () => {
  const { find } = await mount(Dashboard, dagProps({ box: "donnees" }));
  assert.equal(!!find("[data-test=card-decisions]"), false);
  assert.equal(!!find(".card-foot"), false);
});

test("560 with a box open and a verdict that waits (its slot), the foot shows the band alone: the Director comments boxes", async () => {
  const { find } = await mount(Dashboard, dagProps({ box: "donnees" }), verdict);
  assert.ok(find(".card-foot [data-test=card-decisions]"));
  assert.equal(!!find("[data-test=card-expected]"), false, "what the box answers stays held back");
});

test("a pill of the Artefacts ring opens the tab of its type; the ring opens no panel of instruments", async () => {
  const r = relationsFixture.card(2);
  r.messages.push(relationsFixture.deposit("j1", "assignment:1", "spec", 1, 3));
  (r.parties[1] as unknown as { artifacts: unknown[] }).artifacts = [relationsFixture.artifact("spec", 1, ["j1"])];
  const { find, findAll, emitted } = await mount(Dashboard, relating({ relations: r, instruments: used() }));
  clicked(ringOf(find, "assignment:1", "artifacts"));
  await nextTick();
  assert.equal(find("[data-test=relations-instruments]"), null, "it is no instrument");
  clicked(findAll("[data-test=relations-pill]")[0]!);
  assert.deepEqual(emitted.tab, [["spec"]]);
});

test("a contact beyond the handler of a delegation under the centre, clicked in the summary, centres on who wrote it and opens its exchange", async () => {
  const r = relationsFixture.card(2);
  r.parties.push(relationsFixture.party("session:steward", { kind: "other", name: "steward-x", depth: 0, cost_usd: 0, states: [] }) as never);
  r.messages.push(relationsFixture.message("m9", "assignment:2", "session:steward", { lateral: true, to_name: "steward-x" }) as never);
  r.exchanges.push({ ...relationsFixture.exchange("session:steward", "assignment:2", ["m9"], 0, 1), a_name: "steward-x", lateral: 1 } as never);
  const { find, emitted } = await mount(Dashboard, relating({ relations: r }));
  clicked(find("[data-test=summary-offhandler]"));
  await nextTick();
  assert.deepEqual(emitted["update:centre"], [["d1"]]);
});

test("523:C5 « À vous » (the page's slot) heads the rail; none given, no block", async () => {
  const { find } = await mount(Dashboard, props(), { "for-you": () => h("i", { "data-test": "card-foryou" }) } as never);
  const column = find("[data-test=card-course]")!;
  assert.equal(column.children[1]!.querySelector("[data-test=card-foryou]") !== null, true, "in the rail, after « Échange »");
  const none = await mount(Dashboard, props());
  assert.equal(none.find("[data-test=card-foryou]"), null, "no entry, no block");
  assert.equal(none.find(".card-course__head"), null);
});

const withRun = () => { const r = star(); r.parties.find((p) => p.key === "assignment:2")!.runs = [{ session: "s2", n: 1, status: "done", started_at: relationsFixture.T(3), ended_at: relationsFixture.T(4) }] as never; return r; };
const joining = (more = {}) => relating({ relations: withRun(), ...more });
const shifted = (el: Element | null) => el!.dispatchEvent(new MouseEvent("click", { bubbles: true, shiftKey: true }));

test("a shift-click on a delegation joins its conversation: the page learns the party and the pair is its own", async () => {
  const { find, emitted } = await mount(Dashboard, joining());
  shifted(bubble(find, "assignment:2"));
  assert.deepEqual(emitted["update:joined"], [["assignment:2"]]);
  assert.deepEqual(emitted["update:pair"], [["assignment:1|assignment:2"]]);
});

test("with a party joined the panel replaces the exchange's; × lets go of it and gives back the same exchange", async () => {
  const { find, emitted } = await mount(Dashboard, joining({ joined: "assignment:2", pair: "assignment:1|assignment:2" }));
  assert.equal(find("[data-test=join-name]")!.textContent, "d1");
  assert.equal(find("[data-test=link-title]"), null);
  assert.equal(find("[data-test=relations-view]")!.getAttribute("data-open"), "true");
  find("[data-test=join-close]")!.dispatchEvent(new Event("click", { bubbles: true }));
  assert.deepEqual(emitted["update:joined"], [[null]]);
  assert.equal(emitted["update:pair"], undefined, "the exchange stays chosen");
});

test("a shift-click on the Director joins nothing", async () => {
  const { find, emitted } = await mount(Dashboard, joining());
  shifted(bubble(find, "director"));
  assert.equal(emitted["update:joined"], undefined);
});

test("recentring keeps the joined conversation open and its bubble marked", async () => {
  const { find, set } = await mount(Dashboard, joining({ joined: "assignment:2", pair: "assignment:1|assignment:2" }));
  await set({ centre: "d1" });
  assert.ok(find("[data-test=join-name]"));
  assert.equal(bubble(find, "assignment:2")!.getAttribute("data-joined"), "true");
});

test("« Parler à … » heads the exchange's actions and joins the chosen party; the Director and a party with no run have none", async () => {
  const { find, emitted } = await mount(Dashboard, joining());
  clicked(bubble(find, "director"));
  await nextTick();
  assert.equal(find("[data-test=relations-join]"), null);
  clicked(bubble(find, "assignment:3"));
  await nextTick();
  assert.equal(find("[data-test=relations-join]"), null, "no run, no conversation");
  clicked(bubble(find, "assignment:2"));
  await nextTick();
  const first = find("[data-test=link-actions]")!.firstElementChild!;
  assert.equal(first.getAttribute("data-test"), "relations-join");
  assert.match(first.textContent!, /Parler à d1/);
  clicked(first);
  assert.deepEqual(emitted["update:joined"], [["assignment:2"]]);
});

test("an option chosen in the conversation is the one the questionnaire's tab shows, and the other way round: one set of drafts", async () => {
  const unanswered = detail({ groups: GROUPS.map((g) => ({ ...g, types: g.types.map((t) => t.form === "questionnaire" ? { ...t, versions: t.versions.map((v) => ({ ...v, deposits: v.deposits.map((d) => ({ ...d, questions: d.questions.map((q) => ({ ...q, answer: null })) })) })) } : t) })) });
  const { find, emitted, set } = await mount(Dashboard, props({ tab: CARD_TALK_TAB, detail: unanswered, lecture: "chat" }));
  (find("[data-test=card-ask-12] [data-test=card-answer-mobile-keep]") as HTMLElement).click();
  await nextTick();
  const drafts = emitted["update:answerDrafts"]!.at(-1)![0];
  assert.deepEqual(drafts, { "12": { mobile: { option: "keep", other: false, free: "", notes: {} } } });
  await set({ tab: "questions", answerDrafts: drafts });
  const keep = find("[data-test=card-questionnaire] [data-test=card-answer-mobile-keep]")!;
  const drop = find("[data-test=card-questionnaire] [data-test=card-answer-mobile-drop]")!;
  assert.deepEqual([(keep as HTMLInputElement).checked, (drop as HTMLInputElement).checked], [true, false], "the tab draws « keep » as chosen");
  await set({ tab: CARD_TALK_TAB, answerDrafts: { "12": { mobile: { option: "drop", other: false, free: "", notes: {} } } } });
  assert.equal((find("[data-test=card-ask-12] [data-test=card-answer-mobile-drop]") as HTMLInputElement).checked, true);
});

test("the metrics' tab opens on the same signal as the rail, and shows every reading", async () => {
  const row = (metric: string, out: boolean) => ({ metric, card: null, repo: null, files: [], head: 5, reads: "value", why: "", usual: null, out, delta: out ? 2 : 0, side: "high", source: "usual" });
  const measure = { at: "2026-11-30T13:06:12Z", commit: "3f2a1c4", dirty: false, suite: "fast", reference: 1, based: true, report: "none", rows: [row("lines", true), row("coverage", false)] };
  const { find, findAll } = await mount(Dashboard, props({ tab: "metrics", detail: answered({ measure, signal: { out: 1, of: 2, others: 1, outside: true, unranged: 0, n: 0, need: 8 } }) }));
  assert.match(find("[data-test=card-panel] [data-test=figures-signal]")!.textContent!.replace(/\s+/g, " "), /1 hors plage, sur 2 chiffres de la carte/);
  assert.equal(findAll("[data-test=card-panel] [data-test=measure-module]").length, 2);
});

// The sheet owns what the mode does to the card (the shell hands over `data-focus` and nothing else): read as Page.test.ts reads page.css.
const cardCss = readFileSync(new URL("../../../../../app/assets/css/components/card.css", import.meta.url), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const rule = (selector: string) => cardCss.split("}").map((r) => r.trim()).filter((r) => r.startsWith(selector + " {"));
test("459 css: every rule that reads the mode is written .page[data-focus], never [data-focus] alone (the review notes and the source lines carry it)", () => {
  const reads = cardCss.split("}").map((r) => r.split("{")[0]!.trim()).filter((sel) => sel.includes("[data-focus"));
  assert.ok(reads.length > 0);
  for (const sel of reads) for (const part of sel.split(",")) if (part.includes("[data-focus")) assert.match(part.trim(), /^\.page\[data-focus\]/, part);
});

test("462 the bar above the card's panel keeps its rule; only the one in a page's header line goes without", () => {
  assert.match(cardCss, /\.card-artifact-bar \{[^}]*padding-bottom: 8px; border-bottom: 1px solid var\(--sk-line\)/);
  assert.match(cardCss, /\.page-head__main > \.card-artifact-bar \{[^}]*padding-bottom: 0; border-bottom: 0/);
  const media = cardCss.slice(cardCss.indexOf("@media (max-width: 1280px)"), cardCss.indexOf("}\n}", cardCss.indexOf("@media (max-width: 1280px)")));
  const wraps = media.slice(media.indexOf("{") + 1).split("}").map((r) => r.split("{")[0]!.trim()).filter((sel) => sel.includes("page-head"));
  assert.ok(wraps.length >= 3);
  for (const sel of wraps) assert.match(sel, /\.page-head:has\(> \.page-head__main > \.card-artifact-bar\)/, sel);
});

test("523:C1 one rail and one bar above the panel: no « Parcours ▾ », no popover, so Escape has nothing to close and the rail stays", async () => {
  const { find, findAll, emitted } = await mount(Dashboard, props({ tab: "framing" }), { "bar-end": () => h("button", { "data-test": "page-unfold" }, "Déplier") });
  assert.equal(find("[data-test=card-course-toggle]"), null, "no « Parcours ▾ »");
  assert.equal(find(".card-course-col"), null, "no popover wrapper");
  assert.equal(findAll("[data-test=card-course]").length, 1, "one rail");
  const main = find(".card-main")!;
  const bar = find("[data-test=card-artifact-bar]")!;
  assert.ok(main.contains(bar) && main.contains(find("[data-test=card-panel]")), "the bar and the panel are one column");
  assert.ok(bar.compareDocumentPosition(find("[data-test=card-panel]")!) & Node.DOCUMENT_POSITION_FOLLOWING, "above the panel, not in the tabpanel it names");
  assert.ok(!main.contains(find("[data-test=card-course]")), "the rail is beside it");
  assert.ok(bar.contains(find("[data-test=page-unfold]")), "what the page puts in bar-end ends it");
  const before = find("[data-test=card-course]")!.outerHTML;
  document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  await nextTick();
  assert.equal(find("[data-test=card-course]")!.outerHTML, before, "Escape changes nothing: there is no popover");
  assert.equal(emitted.tab?.length ?? 0, 0);
  (find("[data-test=card-tab-demo]") as HTMLElement).click();
  assert.deepEqual(emitted.tab?.at(-1), ["demo"], "a tab of it emits the tab");
});

test("523:C4 a stage with no piece deposited leaves one tab in the tab order (the first tool) and the panel named by its own label, not by an id that is gone", async () => {
  const { find, findAll } = await mount(Dashboard, props({ detail: full(), tab: "demo" }));
  (find("[data-test=card-stage-build]") as HTMLElement).click();
  await nextTick();
  assert.deepEqual(findAll("[data-test=card-bar-tabs] [role=tab]").filter((t) => (t as HTMLButtonElement).tabIndex === 0).map((t) => t.id), ["card-tab-diff"]);
  const panel = find("[data-test=card-panel]")!;
  const by = panel.getAttribute("aria-labelledby");
  assert.ok(by ? !!find(`[id="${by}"]`) : !!panel.getAttribute("aria-label"), "named by a tab that is drawn, or by itself");
  assert.equal(by, null);
  assert.equal(panel.getAttribute("aria-label"), "La démo");
});

test("523:C6 each tool opens its view in one click: Diff, Métriques, Contrat, Échange, Journal, Chronologie; the counts are the tools' own", async () => {
  const contract = { type: "framing", criteria: 4, promised: 6, tickets: 0, promise: null, rows: [] };
  const { find, findAll, emitted } = await mount(Dashboard, props({ detail: answered({ contract, journal: [{ id: 1 }, { id: 2 }] as never }) }));
  const bar = find("[data-test=card-bar-tabs]")!;
  const tabs = findAll("[data-test=card-bar-tabs] [role=tab]").map((t) => t.id);
  assert.ok(tabs.includes("card-tab-diff"), "the Diff, with the result stage's pieces");
  assert.deepEqual(tabs.slice(-4), ["card-tab-metrics", "card-tab-contract", "card-tab-journal", "card-tab-timeline"], "the tools close the one list");
  for (const tab of ["diff", "metrics", "contract", "journal", "timeline"]) {
    (bar.querySelector(`#card-tab-${tab}`) as HTMLElement).click();
    assert.deepEqual(emitted.tab?.at(-1), [tab], tab);
  }
  (find("[data-test=card-bar-talk]") as HTMLElement).click();
  assert.deepEqual(emitted.tab?.at(-1), ["echange"], "the Échange leads the bar, apart from the tabs");
  assert.equal(bar.querySelector("#card-tab-contract .card-line__meta")!.textContent!.trim(), "4");
  assert.equal(bar.querySelector("#card-tab-journal .card-line__meta")!.textContent!.trim(), "2");
  assert.equal(bar.querySelectorAll("[role=tab][tabindex='0']").length, 1, "one stop in the tab order");
  const none = await mount(Dashboard, props());
  assert.equal(none.find("#card-tab-contract"), null, "no grid, no Contrat");
});

test("523:C1 css: the card’s bar of the artifacts is shown in focus and out of it, the artifact page’s in focus only, and it does not stick, « Revue » and « Déplier » are the focus's; the walkthrough's bar keeps its place under the header", () => {
  assert.match(rule(".card-artifact-bar").join(""), /display: none/, "drawn nowhere by default: the artifact's page out of focus has no bar");
  assert.match(rule(".page[data-focus] .card-artifact-bar, .card-main > .card-artifact-bar").join(""), /display: flex/, "the card's own (`.card-main`) in both modes, the artifact's header's in focus");
  assert.match(rule(".card-artifact-bar__end").join(""), /display: none/);
  assert.match(rule(".page[data-focus] .card-artifact-bar__end").join(""), /display: flex/);
  assert.doesNotMatch(cardCss.split("}").filter((r) => /\.card-artifact-bar/.test(r.split("{")[0]!)).join("}"), /sticky/);
  const walk = readFileSync(new URL("../../../../../app/assets/css/components/card-walk.css", import.meta.url), "utf8");
  assert.match(walk, /\.card-walk__bar \{[^}]*top: var\(--sk-walk-top\)/);
});

test("459 css: in focus a note and a questionnaire keep a reading measure of 76 characters, centred; the others take the width", () => {
  const sel = ".page[data-focus] .card-doc--md, .page[data-focus] .card-questionnaire";
  const measure = cardCss.split("}").map((r) => r.trim()).find((r) => r.startsWith(sel));
  assert.ok(measure, "one rule for the two");
  assert.match(measure!, /width: min\(100%, 76ch\)/, "a width: a questionnaire is a container, without one it collapses to a column of 150 px");
  assert.match(measure!, /margin-inline: auto/);
});

test("572:C1 css: the Formatted sheet is 72rem and starts at the page's left edge: no auto margin, the free space goes to the threads' side", () => {
  const rules = cardCss.split("}").map((r) => r.trim()).filter((r) => r.split("{")[0]!.includes(".page[data-focus] .card-sheet"));
  assert.match(rules.join(""), /width: min\(100%, 72rem\)/);
  assert.doesNotMatch(rules.join(""), /margin-inline: auto/, "in no rule, shared or alone");
});

test("523:C1 css: the bar and the panel are one column, the bar as tall as it is and the panel taking the rest; the page scrolls once (the panel), the rail beside it", () => {
  assert.match(rule(".card-main").join(""), /display: flex; flex-direction: column/);
  assert.match(rule(".card-split[data-fill] .card-main").join(""), /min-height: 0/);
  assert.match(rule(".card-split[data-fill] .card-main > .card-panel").join(""), /flex: 1 1 0; min-height: 0; overflow-y: auto/);
  assert.match(rule(".card-main > .card-artifact-bar").join(""), /flex: none/);
});

test("523:C1 css: the rail's column is at most 240 px, and no rule in focus changes the split's columns", () => {
  const columns = /\.card-split \{[^}]*grid-template-columns: (\d+)px minmax\(0, 1fr\)/.exec(cardCss);
  assert.ok(columns && Number(columns[1]) <= 240, "a column of the rail, 240 px at most");
  for (const r of cardCss.split("}")) if (/\[data-focus\][^{]*\.card-split\b/.test(r.split("{")[0]!)) assert.doesNotMatch(r, /grid-template-columns/, r.split("{")[0]);
  for (const gone of [".card-course-col", ".card-course-toggle", "card-course-pop"]) assert.ok(!cardCss.includes(gone), `${gone} is gone`);
});

test("459 css: the artifact page's rail rests on the page's foot padding, so the document does not scroll past the window", () => {
  const artifact = readFileSync(new URL("../../../../../app/assets/css/components/card-artifact.css", import.meta.url), "utf8");
  assert.match(artifact, /\.page\[data-fit="artifact"\] \.page__rail \{ margin-bottom: calc\(-1 \* var\(--sk-fab-clear\)\); \}/);
});

test("459 css: from 700 px tall the artifact page is the window's height and its panel scrolls inside, so the document never scrolls", () => {
  const artifact = readFileSync(new URL("../../../../../app/assets/css/components/card-artifact.css", import.meta.url), "utf8");
  assert.match(artifact, /@media \(min-height: 700px\) \{ \.page\[data-fit="artifact"\] \{ height: calc\(100dvh - var\(--sk-bar-h\)\); \} \.page__main > \.card-artifact \{ overflow-y: auto; \} \}/);
});

test("500:C1 the tab of a server draws the page's slot with its type and label, under the row of versions, without a head that counts files", async () => {
  const withServer = detail({ groups: [{ label: "Livraison", types: [SERVER] }] });
  const seen: unknown[] = [];
  const { find } = await mount(Dashboard, props({ detail: withServer, tab: "app" }), { server: ((p: unknown) => { seen.push(p); return h("p", { "data-test": "srv" }, "le serveur"); }) as never });
  assert.equal(find("[data-test=card-panel] [data-test=srv]")!.textContent, "le serveur");
  assert.deepEqual([(seen[0] as { type: string }).type, (seen[0] as { label: string }).label], ["app", "L'application"]);
  assert.ok(find("[data-test=card-panel] .card-panel__head") === null);
  assert.ok(find("[data-test=card-panel] a.card-link") === null);
  assert.ok(find("[data-test=card-version-open-1]") !== null, "« Ouvrir en pleine page » stays");
});

const full = (more = {}) => detail({ course: COURSE, groups: [{ label: "", types: SHELVES }], ...more });

test("523:C4 at load the open piece's stage is chosen, else the current one; a tool keeps the choice; a piece of another stage moves it", async () => {
  const framing = await mount(Dashboard, props({ detail: full(), tab: "framing" }));
  assert.equal(chosen(framing.find), "framing");
  assert.deepEqual(pieces(framing.findAll), ["questions", "framing"], "the bar holds that stage's pieces");
  const demo = await mount(Dashboard, props({ detail: full(), tab: "demo" }));
  assert.equal(chosen(demo.find), "validation");
  assert.deepEqual(pieces(demo.findAll), ["demo", "pr"]);
  const tool = await mount(Dashboard, props({ detail: full(), tab: "journal" }));
  assert.equal(chosen(tool.find), "validation", "no piece open: the card's current stage");
  await tool.set({ tab: "framing" });
  assert.equal(chosen(tool.find), "framing", "a piece of another stage moves it ([ and ])");
  await tool.set({ tab: "metrics" });
  assert.equal(chosen(tool.find), "framing", "a tool keeps it");
  await tool.set({ tab: "diff" });
  assert.equal(chosen(tool.find), "framing", "so does the Diff");
  await tool.set({ tab: "demo" });
  assert.equal(chosen(tool.find), "validation");
});

test("523:C4 a click on a stage shows its pieces and opens the first; a stage with none keeps the panel and says so", async () => {
  const { find, findAll, emitted, set } = await mount(Dashboard, props({ detail: full(), tab: "demo" }));
  const click = async (stage: string) => { (find(`[data-test=card-stage-${stage}]`) as HTMLElement).click(); await nextTick(); };
  await click("framing");
  assert.equal(chosen(find), "framing");
  assert.deepEqual(pieces(findAll), ["questions", "framing"]);
  assert.deepEqual(emitted.tab!.at(-1), ["questions"], "the first piece deposited");
  await set({ tab: "questions" });
  const before = emitted.tab!.length;
  await click("build");
  assert.equal(chosen(find), "build");
  assert.equal(emitted.tab!.length, before, "nothing to open: the panel stays");
  assert.match(find("[data-test=card-bar-none]")!.textContent!, /Rien de déposé à Construction/);
  assert.ok(find("[data-test=card-panel]"), "the panel is still there");
  await click("validation");
  assert.equal(emitted.tab!.at(-1)![0], "demo", "a piece open that is not the stage's: its first");
});

test("523:C4 a click on the stage of the piece open does not change the piece; a card changed resets the choice", async () => {
  const { find, emitted, set } = await mount(Dashboard, props({ detail: full(), tab: "pr" }));
  (find("[data-test=card-stage-validation]") as HTMLElement).click();
  await nextTick();
  assert.equal(emitted.tab?.length ?? 0, 0, "the open piece is the stage's");
  (find("[data-test=card-stage-framing]") as HTMLElement).click();
  await nextTick();
  assert.equal(chosen(find), "framing");
  await set({ detail: full({ card: { ...detail().card, id: 99 } }), tab: "journal" });
  assert.equal(chosen(find), "validation", "another card: the current stage again");
});

// The dashboard notes where the clicked `[data-tab]` was, and once the tab has changed brings the window by the gap to the element of that tab that is drawn.
test("532 a click on a tab notes its place; once the tab changed the window is scrolled by the gap, so the tab stays under the pointer", async () => {
  const scrolled: number[] = [];
  const old = window.scrollBy;
  window.scrollBy = ((_: number, y: number) => { scrolled.push(y); }) as typeof window.scrollBy;
  try {
    const { find, set } = await mount(Dashboard, props({ tab: "demo" }));
    await set({ tab: "framing" });
    await settle();
    assert.deepEqual(scrolled, [], "a change with no click moves nothing");
    const tab = find("[data-test=card-artifact-bar] [data-tab=questions]")!;
    (tab as HTMLElement).getBoundingClientRect = () => ({ top: 300 }) as DOMRect;
    tab.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    (tab as HTMLElement).getBoundingClientRect = () => ({ top: 340 }) as DOMRect;
    (tab as HTMLElement).getClientRects = () => [{}] as unknown as DOMRectList;
    await set({ tab: "questions" });
    await settle();
    assert.deepEqual(scrolled, [40]);
  } finally { window.scrollBy = old; }
});

// « À vous » precedes the bar and its entries carry the same `data-tab`: the gap is that of the element clicked, not of the first one drawn.
test("532 a click on a bar tab that « À vous » also lists measures the tab clicked, not the entry", async () => {
  const scrolled: number[] = [];
  const old = window.scrollBy;
  window.scrollBy = ((_: number, y: number) => { scrolled.push(y); }) as typeof window.scrollBy;
  try {
    const { find, set } = await mount(Dashboard, props({ tab: "demo" }), { "for-you": () => h("button", { "data-test": "card-foryou-item", "data-tab": "questions" }) } as never);
    const drawn = () => [{}] as unknown as DOMRectList;
    const entry = find("[data-test=card-foryou-item]") as HTMLElement;
    entry.getBoundingClientRect = () => ({ top: 50 }) as DOMRect;
    entry.getClientRects = drawn;
    const tab = find("[data-test=card-artifact-bar] [data-tab=questions]") as HTMLElement;
    tab.getBoundingClientRect = () => ({ top: 300 }) as DOMRect;
    tab.dispatchEvent(new MouseEvent("click", { bubbles: true }));
    tab.getBoundingClientRect = () => ({ top: 340 }) as DOMRect;
    tab.getClientRects = drawn;
    await set({ tab: "questions" });
    await settle();
    assert.deepEqual(scrolled, [40], "the tab clicked, not the entry of « À vous »");
  } finally { window.scrollBy = old; }
});

test("536 the rail's ask, require and dismiss go up to the page as one gesture, and asking comes down to the rail", async () => {
  const d = full({ demands: [{ type: "plan", type_label: "Le plan", state: "", state_label: "", required: false, deposited: false, missing: true, always: false, description: "" }], ask_steps: [{ state: "validation", label: "À valider", demandable: ["plan"] }] });
  const plan = { ...PR, type: "plan", label: "Le plan", form: "file", count: 0, versions: [], awaited: false };
  const course = d.course.map((g) => (g.stage === "framing" ? { ...g, pieces: [{ type: "plan", role: "free" }, { type: "architecture", role: "free" }] } : g));
  const wish = { ...d, course, groups: [{ label: "", types: [...SHELVES, plan] }], type: { artifacts: [{ id: "architecture", label: "L'architecture", form: "file" }] } };
  const { find, emitted } = await mount(Dashboard, props({ detail: wish, asking: { type: "plan", busy: false, failure: "Refusé." } }));
  (find("[data-test=card-require-plan]") as HTMLElement).click();
  (find("[data-test=card-tray] button") as HTMLElement).click();
  (find("[data-row='refusal:plan'] button") as HTMLElement).click();
  assert.deepEqual(emitted.rail, [[{ require: "plan", step: "validation" }], [{ ask: "architecture" }], [{ dismiss: true }]]);
  assert.match(find("[data-row='refusal:plan']")!.textContent!, /Refusé/);
  assert.equal(find("[data-test=card-bar-offered]"), null, "the bar draws no tray");
});

test("630 the rail's « Échange » opens the talk tab", async () => {
  const { find, emitted } = await mount(Dashboard, props());
  (find("[data-test=card-course] [data-test=card-rail-talk]") as HTMLElement).click();
  assert.deepEqual(emitted.tab, [["echange"]]);
});
