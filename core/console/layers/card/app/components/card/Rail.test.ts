import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardDetail } from "../../utils/cards.ts";
import { detail as fixture } from "../../../test/fixtures.ts";
import Rail from "./Rail.vue";
import Dashboard from "./Dashboard.vue";
const RAIL_NAMES = [["askFailure", "asking", "busy", "clock", "cost", "detail", "evolve", "failure", "line", "links", "metrics", "pending", "talkFailure", "talked", "talking", "timeline", "unread", "writing", "wrote"], ["archive", "decide", "demand", "evolve", "open", "talk", "type", "unarchive", "update:line", "update:metrics", "write"]];
const DASHBOARD_NAMES = [["answerDrafts", "answerFailure", "answering", "box", "boxDrafts", "centre", "clock", "contexts", "cost", "dagFresh", "dagLast", "detail", "feedbackWho", "files", "fresh", "instruments", "joined", "journalBusy", "journalDigest", "journalFailure", "lecture", "lines", "links", "linksBusy", "message", "more", "pair", "proposal", "prototypeFailure", "prototyping", "reading", "recap", "relations", "replyFailure", "replying", "review", "shown", "tab", "telling", "timeline", "told", "view", "who"], ["amendFeedback", "answer", "buffer", "discardFeedback", "dropPrototype", "frame", "links", "older", "reply", "sendPrototype", "session", "tab", "tell", "update:answerDrafts", "update:box", "update:boxDrafts", "update:centre", "update:contexts", "update:dagLast", "update:files", "update:joined", "update:lecture", "update:message", "update:pair", "update:view", "update:who", "version", "want"]];


const detail = (archived_at: string | null, board = ""): CardDetail => ({
  card: { tuning: null, pull: "", pull_url: "", id: 1, title: "T", brief: "", brief_files: [], learns: "", theme: "", lot: "", learns_name: "", asked_from: "", asked_from_name: "", state: "todo", state_at: "", board, board_name: board, requester: "director", director_name: "", state_label: "", type_label: "", director: "", requester_name: "director", created_at: "", updated_at: "", archived_at, type: "", issue: "", issue_url: "", routine: "", picked_by: 0, parent: 0 },
  follows: [], followed_by: [], blocked_by: [], blocks: [], parent_by_director: false,
  board_name: "",
  board_icon: "",
  activity: { word: "manual", since: "", late: false, late_by: null, stalled: false, handler: "", handler_name: "", handler_agent: "", active: 0, at_work: [], participants: [], cost_usd: 0, deposited: [], progress: "", progress_at: "", turn: 0, paused: false, paused_since: "", paused_reason: "", waits_for: "", waits_on: [], waits_at: "", kept_by: "", failure: "", quota_cut_at: "", missed: [], jobs: [] },
  title_provisional: false, codes: true, for_reader: true, picked: null, lot: null, lots: [], artifacts_first: [], tuned: null, seen: 0, gate: 0, walked: [], marks: [], journal: [], sessions: [], moves: [], gates: [], handler: null, type: null, outcome: "", stray: false, retypes: [], writable: [], artifacts: [], decisions: [], awaited: [], held: [], waiting: [], course: [], since: "", groups: [], waited: 0, demands: [], ask_steps: [], agents: [], recapped_at: "", split: null, measure: null, contract: null, targets: [], signal: { out: 0, of: 0, others: 0, outside: false, within: false, unranged: 0, n: 0, need: 8 },
});
const button = (find: (s: string) => Element | null, test: string) => find(`[data-test=${test}]`) as HTMLButtonElement | null;

test("a card is archived in two steps, and an archived card is unarchived in one", async () => {
  const { find, set, emitted, unfold } = await mount(Rail, { detail: detail(null), busy: false, failure: "" });
  await unfold();
  assert.equal(button(find, "card-unarchive"), null);
  button(find, "archive")!.click();
  await set({});
  find("form.archive")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.archive, [[""]], "667:C4 nothing written, nothing said");

  await set({ detail: detail("2026-11-09T10:00:00Z") });
  assert.equal(button(find, "archive"), null);
  assert.equal(button(find, "archive-confirm"), null);
  assert.equal(find("[data-test=card-next-state]"), null);
  button(find, "card-unarchive")!.click();
  assert.deepEqual(emitted.unarchive, [[]]);
});

test("667:C2 667:C7 the rail passes the reason on, and shows a refusal with the field still there", async () => {
  const { find, set, emitted, unfold } = await mount(Rail, { detail: detail(null), busy: false, failure: "" });
  await unfold();
  button(find, "archive")!.click();
  await set({});
  const why = find("[data-test=archive-reason]") as HTMLInputElement;
  why.value = "en double";
  why.dispatchEvent(new Event("input"));
  await set({});
  find("form.archive")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.archive, [["en double"]]);
  await set({ failure: "la carte est au travail" });
  assert.match(find("[role=alert]")!.textContent!, /au travail/);
  assert.equal((find("[data-test=archive-reason]") as HTMLInputElement).value, "en double");
});

test("the rail answers « where is it? » first: its head, its conversations, its figures, then what the Director asked and its settings (its sessions are under its agents)", async () => {
  const { findAll } = await mount(Rail, { detail: { ...detail(null, "flux"), demands: [], ask_steps: [] }, busy: false, failure: "" });
  const titles = findAll(".fold__title").map((t) => t.textContent);
  assert.deepEqual(titles, ["En cours", "Revue", "Conversations", "Métriques", "Réglages"]);
  const open = (title: string) => findAll(".fold").find((f) => f.querySelector(".fold__title")!.textContent === title)!.getAttribute("data-open");
  assert.deepEqual(["En cours", "Conversations"].map(open), ["true", "true"]);
  assert.deepEqual(["Métriques", "Réglages"].map(open), [null, null]);
  assert.equal(findAll(".fold__title").some((t) => /Carte|Handler|Où elle peut aller/.test(t.textContent!)), false);
});

test("a card off a board has no conversations section; the metrics are read when their section opens", async () => {
  const { findAll, find, emitted } = await mount(Rail, { detail: detail(null), busy: false, failure: "" });
  assert.equal(findAll(".fold__title").some((t) => t.textContent === "Conversations"), false);
  const head = findAll(".fold__head").find((h) => h.textContent!.includes("Métriques")) as HTMLButtonElement;
  head.click();
  await new Promise((r) => setTimeout(r));
  assert.ok(find("[data-test=rail-metrics-wait]"));
  assert.ok(emitted["update:metrics"]);
});

test("what the sections ask is passed on: a tab to open, a conversation to begin", async () => {
  const d = { ...detail(null, "flux"), agents: [{ id: "reviewer", name: "Revue", has_face: false, session: "s2", status: "done", interventions: 1, sessions: [] }] } as unknown as CardDetail;
  const { find, set, emitted, unfold } = await mount(Rail, { detail: d, busy: false, failure: "", cost: { card: 1, total_usd: 2, parts: [{ part: "handler", agent: "o", count: 1, cost_usd: 2 }], models: [], families: [], phases: [] } });
  await unfold();
  (find("[data-test=figures-open]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.open, [["metrics"]]);
  (find("[data-test=rail-agent-reviewer]") as HTMLButtonElement).click();
  await set({});
  const text = find("[data-test=rail-talk-text]") as HTMLTextAreaElement;
  text.value = "Alors ?";
  text.dispatchEvent(new Event("input"));
  await set({});
  find("[data-test=rail-talk] [data-test=composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.talk, [[{ agent: "reviewer", text: "Alors ?" }]]);
});

test("the kinds the Director may write are offered, and a line is written from the rail", async () => {
  const kinds = [{ id: "note", label: "Réponse", by: "director", answers: "" }, { id: "phase", label: "Phase", by: "", answers: "" }];
  const lines: unknown[] = [];
  const { find, set, emitted, unfold } = await mount(Rail, { detail: detail(null, "flux"), busy: false, failure: "", line: { kind: "", text: "" }, "onUpdate:line": (l: unknown) => lines.push(l) });
  await unfold();
  assert.equal(find("[data-test=card-line]"), null);
  await set({ detail: { ...detail(null, "flux"), writable: kinds } });
  const select = find("[data-test=card-line-kind]") as HTMLSelectElement;
  assert.deepEqual([...select.options].map((o) => o.textContent), ["Réponse", "Phase"]);
  select.value = "phase";
  select.dispatchEvent(new Event("change"));
  assert.deepEqual(lines.at(-1), { kind: "phase", text: "" });
  await set({ line: { kind: "phase", text: "Une seule page." } });
  find("[data-test=card-line]")!.closest("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.write, [[]]);
  await set({ detail: { ...detail(null, "flux"), writable: [kinds[0]!] } });
  assert.equal(find("[data-test=card-line-kind]"), null);
  assert.equal(find(".card-line, [data-test=card-line]")!.closest("form")!.querySelector("button[type=submit]")!.getAttribute("aria-label"), "Écrire : Réponse");
});

test("on a board, the rail says the card's type and where it stands, and offers the types its board admits", async () => {
  const d: CardDetail = {
    ...detail(null, "flux"),
    outcome: "success",
    retypes: [{ type: "vite", label: "Vite", refused: "" }, { type: "analyse", label: "Analyse", refused: "une carte « Analyse » ne passe pas par todo" }],
  };
  const { find, emitted, unfold } = await mount(Rail, { detail: d, busy: false, failure: "" });
  await unfold();
  assert.match(find("[data-test=card-facts]")!.textContent!, /Type\s*aucun/);
  assert.match(find("[data-test=card-facts]")!.textContent!, /finie, réussie/);
  const pick = find("[data-test=card-retype]") as HTMLSelectElement;
  assert.deepEqual([...pick.options].map((o) => [o.value, o.disabled]), [["", false], ["vite", false], ["analyse", true]]);
  assert.match(pick.options[2]!.textContent!, /ne passe pas par todo/);
  pick.value = "vite";
  pick.dispatchEvent(new Event("change"));
  await new Promise((r) => setTimeout(r));
  find("[data-test=card-retype-submit]")!.closest("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.type, [["vite"]]);
  assert.equal(find("[data-test=card-stray]"), null);
});

test("a stray says so, and a card on no board has no type to change", async () => {
  const { find, set, unfold } = await mount(Rail, { detail: { ...detail(null, "flux"), stray: true }, busy: false, failure: "" });
  await unfold();
  assert.match(find("[data-test=card-stray]")!.textContent!, /hors du chemin de son type/);
  await set({ detail: detail(null) });
  assert.equal(find("[data-test=card-retype]"), null);
  assert.doesNotMatch(find("[data-test=card-facts]")!.textContent!, /Type/);
});

test("the Director moves no card, on a board or on none: its handler does (ADR 0065)", async () => {
  const moves = [{ state: "doing", label: "En cours", refused: "" }];
  const { find, set } = await mount(Rail, { detail: { ...detail(null, "flux"), moves }, busy: false, failure: "" });
  assert.equal(find("[data-test=card-move]"), null);
  await set({ detail: detail(null) });
  assert.equal(find("[data-test=card-next-state]"), null);
});

const pressed = (find: (s: string) => Element | null, type: string) => find(`[data-test=ask-${type}]`)!.getAttribute("data-how");
const ofType = { id: "work", label: "Carte", states: ["todo", "validation"], artifacts: [{ id: "shots", label: "Les captures" }, { id: "proto", label: "Le prototype" }] };
const asking = (more: Partial<CardDetail> = {}): CardDetail => ({ ...detail(null, "flux"), type: ofType as never, ask_steps: [{ state: "validation", label: "À valider", demandable: ["shots", "proto"] }], ...more });

test("the demands of a card are listed, each with how it is asked, whether it is deposited, and its step", async () => {
  const demands = [
    { state: "validation", state_label: "À valider", type: "shots", type_label: "Les captures", required: true, deposited: false, missing: true, always: false, description: "" },
    { state: "validation", state_label: "À valider", type: "proto", type_label: "Le prototype", required: false, deposited: true, missing: false, always: false, description: "" },
  ];
  const { find, findAll, set, unfold } = await mount(Rail, { detail: asking(), busy: false, failure: "" });
  await unfold();
  assert.equal(find("[data-test=card-demands]"), null);
  await set({ detail: asking({ demands }) });
  assert.deepEqual(findAll("[data-test=card-demands] li").map((li) => li.textContent), ["Les captures · obligatoire · manquant · pour À valider", "Le prototype · facultatif · déposé · pour À valider"]);
  assert.equal(findAll("[data-test=card-demands] li")[0]!.getAttribute("data-missing"), "true");
});

test("a demand is made from the rail at any time: types, a step, then « Demander »; nothing picked, nothing to send", async () => {
  const { find, emitted, set, unfold } = await mount(Rail, { detail: asking(), busy: false, failure: "" });
  await unfold();
  const send = () => find("[data-test=card-demand-submit]") as HTMLButtonElement;
  assert.ok(send().disabled);
  (find("[data-test=ask-toggle]") as HTMLButtonElement).click();
  await set({});
  (find("[data-test=ask-shots] input") as HTMLInputElement).click();
  await set({});
  const step = find("[data-test=ask-step]") as HTMLSelectElement;
  assert.deepEqual([...step.options].map((o) => o.value), ["validation"]);
  step.value = "validation";
  step.dispatchEvent(new Event("change"));
  await set({});
  send().click();
  assert.deepEqual(emitted.demand, [[{ to: "validation", required: ["shots"], optional: [] }]]);
  assert.equal(pressed(find, "shots"), "required");
  await set({ asking: true });
  assert.ok(send().disabled);
  await set({ asking: false });
  assert.equal(pressed(find, "shots"), "");
});

test("a demand the board refuses stays in the form, with its reason", async () => {
  const { find, set, unfold } = await mount(Rail, { detail: asking(), busy: false, failure: "" });
  await unfold();
  (find("[data-test=ask-toggle]") as HTMLButtonElement).click();
  await set({});
  (find("[data-test=ask-shots] input") as HTMLInputElement).click();
  await set({});
  await set({ asking: true });
  await set({ asking: false, askFailure: "une demande vise une étape à venir" });
  assert.equal(pressed(find, "shots"), "required");
  assert.match(find("[data-test=card-demand-failure]")!.textContent!, /étape à venir/);
});

test("nothing picked, nothing is sent even from the keyboard; another act of the rail does not hold the demand", async () => {
  const { find, emitted, set, unfold } = await mount(Rail, { detail: asking(), busy: true, failure: "" });
  await unfold();
  find("[data-test=card-demand-submit]")!.closest("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.equal(emitted.demand, undefined);
  (find("[data-test=ask-toggle]") as HTMLButtonElement).click();
  await set({});
  (find("[data-test=ask-shots]")!.querySelectorAll("button")[0] as HTMLButtonElement).click();
  await set({});
  assert.equal((find("[data-test=card-demand-submit]") as HTMLButtonElement).disabled, false);
});

test("no demand from the rail for a card off a board, an archived one, or a type that declares no artifact", async () => {
  const { find, set } = await mount(Rail, { detail: { ...asking(), card: { ...asking().card, board: "" } }, busy: false, failure: "" });
  assert.equal(find("[data-test=card-demand-submit]"), null);
  await set({ detail: asking({ card: { ...asking().card, archived_at: "2026-11-09T10:00:00Z" } }) });
  assert.equal(find("[data-test=card-demand-submit]"), null);
  await set({ detail: asking({ type: { ...ofType, artifacts: [] } as never }) });
  assert.equal(find("[data-test=card-demand-submit]"), null);
});

const metrics = { at: "2026-11-30T13:06:12Z", commit: "3f2a1c4", dirty: false, suite: "fast", reference: 238, based: true, report: "none", rows: ["lines", "concentration", "hotspots", "coverage", "tests", "complexity", "debts", "structure"].map((metric) => ({ metric, card: null, repo: null, files: [], head: 3, reads: "value", why: "", usual: { low: 1, high: 28, n: 9 }, out: false, delta: 0, side: "high", source: "usual", state: "in" })) };
const outOf = (...which: string[]) => ({ ...metrics, rows: metrics.rows.map((r) => (which.includes(r.metric) ? { ...r, head: 40, out: true, delta: 12, state: "out" } : r)) });
const gapOf = (g: object) => ({ measure: "cost", state: "", state_label: "", value: 1, target: 2, over: false, delta: -1, kind: "target", status: "within", low: null, high: 2, n: 0, side: "high", out: false, source: "target", ...g });
const figured = (d: object, over: Record<string, unknown> = {}) => ({ detail: { ...detail(null, "flux"), ...d } as unknown as CardDetail, busy: false, failure: "", cost: { card: 1, total_usd: 10, parts: [{ part: "handler", agent: "o", count: 1, cost_usd: 10 }], models: [], families: [], phases: [] }, timeline: { lead: { work_s: 3600, job_run_s: 0, job_queued_s: 0, jobs_s: 0, wait_s: 0, system_s: 0, total_s: 3600 }, runs: 1, sessions: 1, interventions: 0 }, ...over }) as never;
const inRange = { measure: metrics, signal: { out: 0, of: 10, others: 10, outside: false, within: true, unranged: 0, n: 0, need: 8 }, targets: [gapOf({}), gapOf({ measure: "lead", value: 600, target: 900, delta: -300 })] };
const outRange = { measure: outOf("lines", "debts"), signal: { out: 3, of: 10, others: 7, outside: true, within: false, unranged: 0, n: 0, need: 8 }, targets: [gapOf({}), gapOf({ measure: "lead", value: 7200, target: 3600, over: true, delta: 3600 })] };

test("the rail has one fold for the figures, « Métriques »: no « Coût », « Cibles » or « Qualité » of their own", async () => {
  const { findAll } = await mount(Rail, figured(outRange));
  const titles = findAll(".fold__title").map((t) => t.textContent);
  assert.ok(titles.includes("Métriques"));
  assert.equal(titles.some((t) => ["Coût", "Cibles", "Qualité"].includes(t!)), false);
});

test("a card in its range: the fold is folded, its head says none is out, and its body keeps the two summary values and « Toutes dans la plage »", async () => {
  const { find, findAll, unfold } = await mount(Rail, figured(inRange));
  const fold = find("[data-test=card-rail-metrics]")!;
  assert.equal(fold.getAttribute("data-open"), null);
  const head = fold.querySelector(".fold__head b")!;
  assert.equal(head.textContent, "0");
  assert.equal(head.getAttribute("data-tone"), null);
  assert.match(head.getAttribute("title")!, /Aucun hors plage, sur 10 chiffres de la carte/);
  await unfold();
  assert.equal(fold.querySelector("[data-test=rail-cost-total]")!.textContent, "10,00\u00a0$US");
  assert.equal(fold.querySelector("[data-test=time-total]")!.textContent, "1 h");
  assert.match(fold.textContent!, /Toutes dans la plage/);
  assert.equal(findAll("[data-state=out]").length, 0);
});

test("a card with 3 figures out: the fold opens by itself, its head carries the signal, and its body shows those 3 and only them", async () => {
  const { find, findAll } = await mount(Rail, figured(outRange));
  const fold = find("[data-test=card-rail-metrics]")!;
  assert.equal(fold.getAttribute("data-open"), "true");
  const head = fold.querySelector(".fold__head b")!;
  assert.deepEqual([head.textContent, head.getAttribute("data-tone"), head.getAttribute("aria-label")], ["3", "warn", "3 hors plage, sur 10 chiffres de la carte"]);
  const shown = fold.querySelectorAll("[data-test=measure-module]");
  assert.equal(shown.length, 3);
  assert.ok([...shown].every((m) => m.getAttribute("data-state") === "out"));
  assert.equal(findAll("[data-test=time-total]").length, 0, "the time has a figure out: no summary in its place");
  assert.equal(fold.querySelector("[data-test=rail-cost-total]")!.textContent, "10,00\u00a0$US", "the cost has none out: its summary stays");
});

test("the fold the Director closed by hand stays closed while the card stays out of range; a card that goes out opens it", async () => {
  const { find, set } = await mount(Rail, figured(inRange));
  assert.equal(find("[data-test=card-rail-metrics]")!.getAttribute("data-open"), null);
  await set(figured(outRange));
  assert.equal(find("[data-test=card-rail-metrics]")!.getAttribute("data-open"), "true");
  (find("[data-test=card-rail-metrics] .fold__head") as HTMLButtonElement).click();
  await set({});
  assert.equal(find("[data-test=card-rail-metrics]")!.getAttribute("data-open"), null);
});

test("the link of the figures asks the page to open the Metrics tab", async () => {
  const { find, emitted, unfold } = await mount(Rail, figured(inRange));
  await unfold();
  (find("[data-test=figures-open]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.open, [["metrics"]]);
});

test("the rail and the Metrics tab read a figure in the same words and the same state", async () => {
  const d = figured(outRange) as unknown as Record<"detail" | "timeline" | "cost", never>;
  const rail = await mount(Rail, d);
  const tab = await mount(Dashboard, { detail: d.detail, tab: "metrics", clock: () => 0, texts: {}, lines: [], timeline: d.timeline, cost: d.cost });
  const read = (m: Element) => [m.getAttribute("aria-label"), m.getAttribute("data-state"), m.textContent!.replace(/\s+/g, " ").trim()];
  const railed = rail.findAll("[data-test=card-rail-metrics] [data-test=measure-module]").map(read);
  const tabbed = tab.findAll("[data-test=figures-section] [data-test=measure-module]").filter((m) => m.getAttribute("data-state") === "out").map(read);
  assert.equal(railed.length, 3);
  assert.deepEqual(railed, tabbed);
});

// The guard until WIDE (ADR 0104): the names of what Rail and Dashboard take and say are not changed by the figures moving into the rail.
test("Rail and Dashboard keep the names of their props and their events", () => {
  const names = (c: { props?: object; emits?: readonly string[] | object }) => [Object.keys(c.props ?? {}).filter((k) => !k.endsWith("Modifiers")).sort(), (Array.isArray(c.emits) ? [...c.emits] : Object.keys(c.emits ?? {})).sort()];
  assert.deepEqual(names(Rail as never), RAIL_NAMES);
  assert.deepEqual(names(Dashboard as never), DASHBOARD_NAMES);
});
test("a file dropped on the journal line goes up with the line, as its files", async () => {
  const photo = new File(["x"], "photo.png", { type: "image/png" });
  const lines: unknown[] = [];
  const kinds = [{ id: "note", label: "Réponse", by: "director", answers: "" }];
  const { find, unfold } = await mount(Rail, { detail: { ...detail(null, "flux"), writable: kinds }, busy: false, failure: "", line: { kind: "", text: "Voir." }, "onUpdate:line": (l: unknown) => lines.push(l) });
  await unfold();
  const e = new Event("drop", { bubbles: true, cancelable: true });
  Object.defineProperty(e, "dataTransfer", { value: { files: [photo] } });
  find("[data-test=card-line]")!.closest("[data-test=composer]")!.dispatchEvent(e);
  await new Promise((r) => setTimeout(r, 0));
  assert.deepEqual(lines.at(-1), { kind: "", text: "Voir.", files: [photo] });
});

const withHandler = (awaits: boolean): CardDetail => ({
  ...detail(null, "flux"),
  activity: { ...detail(null, "flux").activity, handler_agent: "card-handler" },
  handler: { id: "s1", awaits } as unknown as CardDetail["handler"],
  agents: [
    { id: "card-handler", name: "Ravel", has_face: false, session: "s1", status: "running", interventions: 1, sessions: [] },
    { id: "steward", name: "Bach", has_face: false, session: "s2", status: "done", interventions: 1, sessions: [] },
  ] as unknown as CardDetail["agents"],
});
const flag = (find: (s: string) => Element | null) => find("[data-test=card-rail-agents] .fold__head [data-test=fold-flag]");

test("the conversations' head says what waits, even folded: « 1 attend » when the handler awaits the Director, else « nouveau » when it spoke unread, then the agents' count", async () => {
  const { find, set } = await mount(Rail, { detail: withHandler(true), busy: false, failure: "", unread: true });
  assert.equal(flag(find)!.textContent, "1 attend");
  assert.equal(flag(find)!.getAttribute("data-kind"), "awaits");
  assert.equal(find("[data-test=card-rail-agents] .fold__head .num")!.textContent, "2");
  await set({ detail: withHandler(false) });
  assert.equal(flag(find)!.textContent, "nouveau");
  await set({ unread: false });
  assert.equal(flag(find), null);
  assert.equal(find("[data-test=card-rail-agents] .fold__head .num")!.textContent, "2");
});

test("the handler's row opens the exchange in the reading; the other rows still choose an agent to talk to", async () => {
  const { find, set, emitted } = await mount(Rail, { detail: withHandler(false), busy: false, failure: "" });
  (find("[data-test=rail-agent-card-handler]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.open, [["echange"]]);
  await set({});
  assert.equal(find("[data-test=rail-talk]"), null);
  (find("[data-test=rail-agent-steward]") as HTMLButtonElement).click();
  await set({});
  assert.ok(find("[data-test=rail-talk]"));
});

test("« Décider » is passed on, so that the page unfolds its verdict band", async () => {
  const { find, emitted } = await mount(Rail, { detail: fixture(), busy: false, failure: "" });
  (find("[data-test=rail-action]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.decide, [[]]);
});

test("the buffer's section opens again when a comment joins it, and its count is drawn filled", async () => {
  const { find, set } = await mount(Rail, { detail: detail(null, "b"), busy: false, failure: "", pending: 0 });
  const fold = () => find("[data-test=card-rail-feedback]")!;
  (fold().querySelector(".fold__head") as HTMLButtonElement).click();
  await set({});
  assert.equal(fold().getAttribute("data-open"), null, "folded by hand");
  await set({ pending: 1 });
  assert.equal(fold().getAttribute("data-open"), "true");
  assert.equal(fold().querySelector(".fold__head b")!.getAttribute("data-tone"), "active");
});

test("the folds' icons are distinct two by two, so that the gutter tells them apart", async () => {
  const d = { ...withHandler(false), targets: [{ measure: "cost", state: "", state_label: "", value: 3, target: 2, over: true, delta: 1 }] as unknown as CardDetail["targets"], demands: [{ missing: false }] as unknown as CardDetail["demands"] };
  const { findAll } = await mount(Rail, { detail: { ...d, type: { artifacts: [{}] } as unknown as CardDetail["type"] }, busy: false, failure: "" });
  const icons = findAll(".fold__icon").map((i) => i.getAttribute("data-icon"));
  assert.ok(icons.length >= 6, icons.join(" "));
  assert.equal(new Set(icons).size, icons.length, icons.join(" "));
});

test("« En cours » carries the flag « vous attend » when a decision awaits, and Conversations does not when the handler does not", async () => {
  const { find } = await mount(Rail, { detail: fixture(), busy: false, failure: "" });
  const f = find("[data-test=card-rail-summary] .fold__head [data-test=fold-flag]")!;
  assert.equal(f.textContent, "vous attend");
  assert.equal(f.getAttribute("data-kind"), "awaits");
  assert.equal(find("[data-test=card-rail-agents] .fold__head [data-test=fold-flag]"), null);
});

test("a failure of the rail (retype, archive, unarchive) is shown inside the Settings section, so that the popover shows it too", async () => {
  const { find, unfold } = await mount(Rail, { detail: detail(null), busy: false, failure: "refusé : une session y travaille" });
  await unfold();
  const notice = find("[data-test=card-rail-settings] .notice");
  assert.ok(notice, "inside the section");
  assert.match(notice!.textContent ?? "", /refusé/);
});

test("the description is a fold right after « where is it? », open, its text clamped and its files kept; none without a brief or files", async () => {
  const base = detail(null, "flux");
  const withBrief = { ...base, card: { ...base.card, brief: "Trier par activité.", brief_files: [{ name: "0a1b2c3d4e5f-photo.png", label: "", image: true }, { name: "6f7e8d9c0b1a-notes.txt", label: "", image: false }] }, demands: [], ask_steps: [] };
  const { find, findAll, set } = await mount(Rail, { detail: withBrief, busy: false, failure: "" });
  const titles = () => findAll(".fold__title").map((t) => t.textContent);
  assert.deepEqual(titles().slice(0, 3), ["En cours", "Description", "Revue"]);
  const fold = findAll(".fold").find((f) => f.querySelector(".fold__title")!.textContent === "Description")!;
  assert.equal(fold.getAttribute("data-open"), "true");
  assert.ok(find("[data-test=card-brief].clamp"), "held by the clamp");
  assert.equal(find("[data-test=card-brief]")!.textContent!.includes("Trier par activité."), true);
  const links = findAll("[data-test=card-brief-file]") as HTMLAnchorElement[];
  assert.deepEqual(links.map((a) => a.getAttribute("href")), [`/api/cards/1/files/0a1b2c3d4e5f-photo.png`, `/api/cards/1/files/6f7e8d9c0b1a-notes.txt`]);
  assert.equal(findAll("[data-test=card-brief-file] img").length, 1);
  await set({ detail: { ...withBrief, card: { ...withBrief.card, brief: "" } } });
  assert.ok(titles().includes("Description"), "files alone keep it");
  await set({ detail: { ...withBrief, card: { ...withBrief.card, brief: "", brief_files: [] } } });
  assert.equal(titles().includes("Description"), false);
});

test("the request for an evolution is offered in the card's conversations when the instance can receive it, and asks the page to open it", async () => {
  const props = { detail: { ...detail(null, "flux"), demands: [], ask_steps: [] }, busy: false, failure: "" };
  assert.equal((await mount(Rail, props)).find("[data-test=rail-evolve]"), null);
  const { find, emitted } = await mount(Rail, { ...props, evolve: true });
  assert.match(find("[data-test=rail-evolve]")!.textContent!, /Demander une évolution/);
  (find("[data-test=rail-evolve]") as HTMLButtonElement).click();
  assert.equal(emitted.evolve?.length, 1);
});

test("the Split section is in the rail if and only if the card is in a split", async () => {
  const split = { parent: 1, title: "T", cards: [{ id: 2, title: "Fille", state: "work", column: "", outcome: "", word: "running" as const }], done: 0, total: 1, waiting: 0, columns: [] };
  const { findAll, set } = await mount(Rail, { detail: detail(null, "flux"), busy: false, failure: "" });
  const titles = () => findAll(".fold__title").map((t) => t.textContent);
  assert.equal(titles().includes("Sous-cartes"), false);
  await set({ detail: { ...detail(null, "flux"), split } });
  assert.equal(titles().includes("Sous-cartes"), true);
});

test("the gates ahead of a card are a section of the rail, open when the Director holds one, and absent when there are none", async () => {
  const gates = (who: "handler" | "director") => [{ state: "plan", label: "Plan", open: false, holds: [{ who, what: "dépose un plan", briefs: [] }] }];
  const { find, set } = await mount(Rail, { detail: { ...detail(null, "flux"), gates: gates("handler") }, busy: false, failure: "" });
  const fold = () => find("[data-test=card-rail-gates]");
  assert.equal(fold()!.getAttribute("data-open"), null);
  await set({ detail: { ...detail(null, "flux"), gates: gates("director") } });
  assert.equal(fold()!.getAttribute("data-open"), "true");
  await set({ detail: detail(null, "flux") });
  assert.equal(fold(), null);
});

test("353:C11 the rail shows the card's tuning, read only, after its agents, only on a card of a type that offers it", async () => {
  const { find, findAll, set } = await mount(Rail, { detail: { ...detail(null, "flux"), tuned: { harness: "claude", harness_from: "instance", model: "opus", model_from: "agent", effort: "high", effort_from: "agent", harnesses: [], unheld: [], cleared: [], agent_file: true } }, busy: false, failure: "" });
  const titles = findAll(".fold__title").map((t) => t.textContent);
  assert.ok(titles.indexOf("Réglage") > titles.indexOf("Conversations") && titles.indexOf("Réglage") > -1, titles.join(" | "));
  assert.ok(find("[data-test=card-rail-tuning]"));
  await set({ detail: detail(null, "flux") });
  assert.equal(find("[data-test=card-rail-tuning]"), null);
});

test("a card that waits for another Director carries their name on « En cours », without the reader's call", async () => {
  const base = detail(null, "flux");
  const theirs = { ...base, for_reader: false, card: { ...base.card, director: "theo", director_name: "Théo Marchand" }, activity: { ...base.activity, word: "awaits" as const } };
  const { find } = await mount(Rail, { detail: theirs, busy: false, failure: "" });
  const flag = find("[data-test=card-rail-summary] [data-test=fold-flag]")!;
  assert.deepEqual([flag.textContent, flag.getAttribute("data-kind")], ["attend Théo Marchand", "other"]);
});

const doing = (word: string, more: Partial<CardDetail> = {}) => { const d = withHandler(true); return { ...d, activity: { ...d.activity, word, since: "2026-12-11T10:00:00Z" }, ...more } as CardDetail; };

test("a card delivered says so, with its day, and nothing in its rail calls the Director: no « 1 attend », the relief under « Rouvrir… » (UX 46)", async () => {
  const d = doing("done", { outcome: "success" });
  const { find, set, unmount } = await mount(Rail, { detail: { ...d, card: { ...d.card, state_label: "Livrée" } }, busy: false, failure: "" });
  assert.equal(find("[data-test=card-rail-summary] .fold__title")!.textContent, "Livrée le 11/12");
  assert.equal(find("[data-test=fold-flag]"), null);
  assert.equal(find("[data-test=card-relieve]"), null, "not in front");
  const menu = find("[data-test=card-reopen] button") as HTMLButtonElement;
  assert.equal(menu.textContent!.trim(), "Rouvrir…");
  menu.click(); await set({});
  assert.ok(find("[data-test=card-reopen] [data-test=card-relieve]"));
  unmount();
});

test("a card that stands still or failed is relaunched from its first fold, the relief a link under it; one that works keeps the relief by its conversations (UX 57)", async () => {
  for (const word of ["idle", "failed"]) {
    const d = doing(word);
    const { find, unmount } = await mount(Rail, { detail: d, busy: false, failure: "" });
    const fold = "[data-test=card-rail-summary] ";
    assert.equal(find(`${fold}[data-test=card-relaunch]`)!.textContent!.trim(), "Relancer", word);
    assert.ok(find(`${fold}[data-test=card-relaunch] ~ .cardrelieve [data-test=card-relieve]`), "the relief comes after");
    assert.equal(find("[data-test=card-rail-agents] [data-test=card-relieve]"), null, "once");
    unmount();
  }
  const { find, unmount } = await mount(Rail, { detail: doing("running"), busy: false, failure: "" });
  assert.equal(find("[data-test=card-relaunch]"), null);
  assert.ok(find("[data-test=card-rail-agents] [data-test=card-relieve]"));
  unmount();
});

test("a card none of whose handlers was born is started; a mother that follows its sub-cards, or a card archived, is not relaunched (UX 47, 57)", async () => {
  const shown = async (d: CardDetail) => {
    const { find, unmount } = await mount(Rail, { detail: d, busy: false, failure: "" });
    const text = find("[data-test=card-restart]")?.textContent!.trim();
    unmount();
    return text;
  };
  assert.equal(await shown(doing("unstarted", { handler: null })), "Démarrer", "and none to relieve");
  assert.equal(await shown(doing("idle", { split: { parent: 1, title: "", cards: [], done: 0, total: 2, waiting: 0, columns: [] } })), undefined);
  const d = doing("idle");
  assert.equal(await shown({ ...d, card: { ...d.card, archived_at: "2026-12-11T10:00:00Z" } }), undefined);
});
