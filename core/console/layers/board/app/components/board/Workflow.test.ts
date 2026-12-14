import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import type { BoardFlow } from "../../utils/boards.ts";
import Workflow from "./Workflow.vue";
import { DEBUSSY_FLOW } from "../../../test/fixtures.ts";
import WorkflowFacts from "./WorkflowFacts.vue";

const st = (id: string, rank: number, more = {}) => ({ id, label: id.toUpperCase(), stage: id, start: false, end: "" as const, rank, line: 3 + rank * 2, anywhere: false, entry: [], types: ["work"], steward: "", recruits: [], produces: [], ...more });
const need = (kind: "artifact" | "decision" | "demanded" | "children", label: string, more = {}) => ({ kind, label, hand: kind === "decision" ? "director" as const : kind === "children" ? "children" as const : "handler" as const, demandable: [], form: "", forms: [], id: "", ids: [] as string[], judges: [] as string[], options: [] as { label: string; green: boolean }[], ...more });
const flow: BoardFlow = {
  states: [st("a", 0, { start: true }), st("b", 1, { entry: [need("artifact", "X")] }), st("c", 2, { types: [] })],
  edges: [{ source: "a", target: "b", types: ["work"], back: false }, { source: "b", target: "c", types: [], back: false }],
  types: [{ id: "work", label: "Travail", states: ["a", "b"], handler: "bach", verdicts: [] }],
  steward: "", watch: null, unplaced: [], agents: [],
  flat: true,
  stages: ["a", "b", "c"].map((id) => ({ id, label: id.toUpperCase(), states: [id] })),
  stage_edges: [{ source: "a", target: "b", types: ["work"], back: false }, { source: "b", target: "c", types: [], back: false }],
};
// The same board, its states grouped in two big steps: a and b, then c.
const grouped: BoardFlow = {
  ...flow,
  states: flow.states.map((s) => ({ ...s, stage: s.id === "c" ? "two" : "one" })),
  flat: false,
  stages: [{ id: "one", label: "Un", states: ["a", "b"] }, { id: "two", label: "Deux", states: ["c"] }],
  stage_edges: [{ source: "one", target: "two", types: [], back: false }],
};
const director = { name: "Jean", face: null };
const props = (more = {}) => ({ flow, problem: "", selected: "", type: "", folded: [], lit: "", director, ...more });

test("a box per state and a link per `from`; clicking a box selects it, clicking it again lets it go", async () => {
  const { find, findAll, emitted, set } = await mount(Workflow, props());
  assert.equal(findAll(".board-flow__node").length, 3);
  assert.equal(findAll(".board-flow__link").length, 2);
  find("[data-test=board-flow-state-b]")!.dispatchEvent(new Event("click"));
  find('[data-test="board-flow-link-a>b"] .board-flow__hit')!.dispatchEvent(new Event("click"));
  assert.deepEqual(emitted.select, [["b"], ["a>b"]]);
  await set({ selected: "b" });
  find("[data-test=board-flow-state-b]")!.dispatchEvent(new Event("click"));
  assert.deepEqual(emitted.select!.at(-1), [""]);
  assert.equal(find("[data-test=board-flow-state-b]")!.getAttribute("aria-pressed"), "true");
});

test("a box says its label and its id alone: neither « de partout » nor a lock spills out of it, what it takes is on its gate", async () => {
  const { find } = await mount(Workflow, props({ flow: { ...flow, states: flow.states.map((s) => (s.id === "a" ? { ...s, anywhere: true } : s)) } }));
  assert.equal(find("[data-test=board-flow-state-a] .board-flow__id")!.textContent, "a");
  assert.equal(find("[data-test=board-flow-state-b] .board-flow__id")!.textContent, "b");
  assert.doesNotMatch(find("[data-test=board-flow-state-b]")!.textContent!, /🔒/);
});

test("a card type lights its path only", async () => {
  const { find } = await mount(Workflow, props({ type: "work" }));
  assert.equal(find("[data-test=board-flow-state-c]")!.hasAttribute("data-lit"), false);
  assert.equal(find("[data-test=board-flow-state-a]")!.hasAttribute("data-lit"), true);
});

test("a draft that does not read says why over the last drawing; with none, there is nothing to draw", async () => {
  const { find } = await mount(Workflow, props({ problem: "board.states : vide" }));
  assert.match(find("[data-test=board-flow-problem]")!.textContent!, /board\.states : vide/);
  assert.ok(find("svg"));
  const none = await mount(Workflow, props({ flow: null }));
  assert.equal(none.find("svg"), null);
  assert.ok(none.find("[data-test=board-flow-none]"));
});

test("the selection says what it takes and leads to its place in the text", async () => {
  const { find, emitted, set } = await mount(WorkflowFacts, { flow, selected: "", type: "", director });
  assert.match(find("[data-test=board-flow-facts]")!.textContent!, /Cliquez un état/);
  await set({ selected: "b" });
  assert.match(find("[data-test=board-flow-facts]")!.textContent!, /On y vient de/);
  find("[data-test=board-flow-reveal]")!.dispatchEvent(new Event("click"));
  assert.deepEqual(emitted.reveal, [[5]]);
});

test("a flat board has no zone to fold; a grouped one is unfolded by default, a zone per big step", async () => {
  assert.equal((await mount(Workflow, props())).findAll(".board-flow__zone").length, 0);
  const { find, findAll } = await mount(Workflow, props({ flow: grouped }));
  assert.deepEqual(findAll(".board-flow__zone").map((z) => [z.getAttribute("data-folded"), z.textContent!.replace(/[▾▸]/, "").trim()]), [[null, "Un"], [null, "Deux"]]);
  assert.equal(findAll(".board-flow__node").length, 3);
  assert.equal(find("[data-test=board-flow-fold-one]")!.getAttribute("aria-expanded"), "true");
  assert.equal(find('[data-test="board-flow-link-stage:one>two"]'), null);
});

test("a zone folds and unfolds with its button; folded, it is a box of its steps with the links aggregated and named", async () => {
  const { find, findAll, emitted, set } = await mount(Workflow, props({ flow: grouped }));
  find("[data-test=board-flow-fold-one]")!.dispatchEvent(new Event("click"));
  assert.deepEqual(emitted.fold, [["one"]]);
  await set({ folded: ["one"] });
  assert.equal(find("[data-test=board-flow-zone-one]")!.getAttribute("data-folded"), "true");
  assert.equal(find("[data-test=board-flow-fold-one]")!.getAttribute("aria-expanded"), "false");
  assert.match(find("[data-test=board-flow-zone-one]")!.textContent!, /2 étapes/);
  assert.deepEqual(findAll(".board-flow__node").map((n) => n.getAttribute("data-test")), ["board-flow-state-c"]);
  assert.ok(find('[data-test="board-flow-link-stage:one>two"]'), "the link out of a folded zone is the aggregated one");
  assert.equal(find('[data-test="board-flow-link-stage:one>two"] .board-flow__hit'), null, "which nothing selects");
  assert.equal(find('[data-test="board-flow-link-stage:one>two"]')!.getAttribute("aria-label"), "Un vers Deux");
  find("[data-test=board-flow-fold-one]")!.dispatchEvent(new Event("click"));
  assert.deepEqual(emitted.fold!.at(-1), ["one"]);
});

// A board that says who stands where: the Director's verdicts open `plan` and, again, `implement`; `plan` may be asked a prototype; a Stage Steward stands on `landing`, recruits on the rest.
const cast: BoardFlow = {
  ...flow,
  states: [
    st("framing", 0, { start: true, recruits: ["chopin", "clara", "vivaldi", "lili"] }),
    st("plan", 1, { entry: [need("decision", "Verdict de cadrage", { id: "framing", judges: ["Le cadrage"], options: [{ label: "Go", green: true }, { label: "Réviser", green: false }, { label: "Abandonner", green: false }] }), need("demanded", "", { demandable: ["Prototype"], forms: ["prototype"], ids: ["prototype"] })], recruits: ["farrenc"] }),
    st("implement", 2, { entry: [need("decision", "Verdict de cadrage", { id: "framing", options: [{ label: "Go", green: true }] }), need("artifact", "Le plan", { form: "file", id: "build-plan" })] }),
    st("landing", 3, { entry: [need("artifact", "La PR", { form: "link" })], steward: "schubert" }),
  ],
  edges: [], stage_edges: [],
  types: [{ id: "work", label: "work", states: ["framing", "plan", "implement", "landing"], handler: "bach", verdicts: [{ state: "plan", decision: "framing", label: "Verdict de cadrage", same_as: "" }, { state: "implement", decision: "framing", label: "Verdict de cadrage", same_as: "plan" }] }],
  steward: "beethoven",
  agents: ["chopin", "clara", "vivaldi", "lili", "farrenc", "schubert", "bach", "beethoven"].map((agent) => ({ agent, agent_name: agent.toUpperCase(), has_face: agent !== "clara", title: "", description: "" })),
};
const cast$ = (more = {}) => props({ flow: cast, type: "work", ...more });

test("without edges each gate stays on its own box: the Director's mark there, dimmed and naming the first on a gate that asks it again; none where there is no verdict", async () => {
  const { find, findAll } = await mount(Workflow, cast$());
  assert.deepEqual(findAll("[data-test^=board-flow-verdict-]").map((g) => [g.getAttribute("data-test"), g.hasAttribute("data-same")]), [["board-flow-verdict-plan", false], ["board-flow-verdict-implement", true]]);
  assert.match(find("[data-test=board-flow-verdict-plan]")!.textContent!, /Verdict de cadrage/);
  assert.match(find("[data-test=board-flow-verdict-implement]")!.textContent!, /Verdict de cadrage/);
  assert.match(find("[data-test=board-flow-verdict-implement] title")!.textContent!, /Même verdict qu'en PLAN : « Verdict de cadrage », il ouvre IMPLEMENT/);
  assert.equal(find("[data-test=board-flow-verdict-framing]"), null);
});

test("with every type, each gate that asks a verdict carries the full mark; the Director's initial stands in for an image he has none of", async () => {
  const { find, findAll } = await mount(Workflow, cast$({ type: "" }));
  assert.equal(findAll("[data-test^=board-flow-verdict-][data-same]").length, 0);
  assert.equal(findAll("[data-test^=board-flow-verdict-]").length, 2);
  assert.equal(find("[data-test=board-flow-verdict-plan] .board-flow__initial")!.textContent, "J");
  const faced = await mount(Workflow, cast$({ director: { name: "Jean", face: "/api/director/avatar" } }));
  assert.equal(faced.find("[data-test=board-flow-verdict-plan] image")!.getAttribute("href"), "/api/director/avatar");
});

test("510:C5 an image of the drawing that fails to load gives way to the initial, the Director's and an agent's", async () => {
  const { find, findAll } = await mount(Workflow, cast$({ director: { name: "Jean", face: "/api/director/avatar" } }));
  const images = findAll("image");
  assert.ok(images.length > 1);
  for (const img of images) img.dispatchEvent(new Event("error"));
  await nextTick();
  assert.equal(findAll("image").length, 0);
  assert.equal(find("[data-test=board-flow-verdict-plan] .board-flow__initial")!.textContent, "J");
  assert.ok(findAll("[data-test^=board-flow-face-] .board-flow__initial").length >= 1);
});

test("each piece of a gate is a disc by its form, the ones the Director may demand dashed and said so, without a click", async () => {
  const { find } = await mount(Workflow, cast$());
  assert.equal(find("[data-test=board-flow-piece-plan-0]")!.getAttribute("data-k"), "demand");
  assert.match(find("[data-test=board-flow-piece-plan-0] title")!.textContent!, /Prototype, exigeable par vous/);
  assert.equal(find("[data-test=board-flow-piece-landing-0]")!.getAttribute("data-k"), "artifact");
  assert.match(find("[data-test=board-flow-piece-landing-0] title")!.textContent!, /La PR, fournie par le handler/);
  assert.match(find("[data-test=board-flow-state-plan]")!.getAttribute("aria-label")!, /Pour y entrer : .*Prototype, exigeable par vous/);
});

test("a Stage Steward is a face with its flag, a recruit a dashed one; three at most, else two and `+N` naming the others", async () => {
  const { find, findAll } = await mount(Workflow, cast$());
  assert.equal(find("[data-test=board-flow-face-landing-schubert]")!.getAttribute("data-kind"), "post");
  assert.ok(find("[data-test=board-flow-face-landing-schubert] .fx__badge"));
  assert.equal(find("[data-test=board-flow-face-plan-farrenc]")!.getAttribute("data-kind"), "recruit");
  assert.equal(find("[data-test=board-flow-face-plan-farrenc] .fx__badge"), null);
  assert.equal(findAll("[data-test^=board-flow-face-framing-]").length, 2);
  assert.equal(find("[data-test=board-flow-more-framing] text")!.textContent!.trim(), "+2");
  assert.match(find("[data-test=board-flow-more-framing] title")!.textContent!, /VIVALDI, LILI/);
  assert.match(find("[data-test=board-flow-state-landing]")!.getAttribute("aria-label")!, /Qui intervient : SCHUBERT \(Stage Steward\)/);
});

test("lighting an agent keeps lit the states it stands on and dims the rest", async () => {
  const { find, set } = await mount(Workflow, cast$({ lit: "farrenc" }));
  assert.equal(find("[data-test=board-flow-state-plan]")!.hasAttribute("data-lit"), true);
  assert.equal(find("[data-test=board-flow-state-landing]")!.hasAttribute("data-lit"), false);
  assert.equal(find("[data-test=board-flow-face-plan-farrenc]")!.hasAttribute("data-lit"), true);
  await set({ lit: "dir" });
  assert.deepEqual(["plan", "implement", "landing"].map((id) => find(`[data-test=board-flow-state-${id}]`)!.hasAttribute("data-lit")), [true, true, false]);
});

test("the selector says each type with its handler's face; a type chosen names its handler and the states it leads through, `Tous` none", async () => {
  const { find, findAll } = await mount(Workflow, cast$({ type: "" }));
  assert.deepEqual(findAll("[data-test=board-flow-type] button").map((b) => b.textContent!.trim()), ["Tous", "work"]);
  assert.match(find("[data-test=board-flow-type] button:nth-child(2)")!.getAttribute("title")!, /BACH/);
  assert.equal(find("[data-test=board-flow-handler]"), null);
  const chosen = await mount(Workflow, cast$({ type: "work", flow: { ...cast, types: [{ ...cast.types[0]!, states: ["framing", "plan"] }] } }));
  assert.match(chosen.find("[data-test=board-flow-handler]")!.textContent!, /BACH/);
  assert.equal(chosen.find("[data-test=board-flow-handler] b")!.textContent, "2");
});

test("the agent lit is named beside the selector, with the number of states it lights, and a cross gives the drawing back", async () => {
  const { find, emitted } = await mount(Workflow, cast$({ lit: "farrenc" }));
  assert.match(find("[data-test=board-flow-lit]")!.textContent!, /FARRENC/);
  find("[data-test=board-flow-lit]")!.dispatchEvent(new Event("click"));
  assert.deepEqual(emitted.light, [[""]]);
  assert.equal((await mount(Workflow, cast$())).find("[data-test=board-flow-lit]"), null);
});

test("the band above the drawing lights through the page, and the legend under it says each mark", async () => {
  const { find, emitted } = await mount(Workflow, cast$());
  find("[data-test=board-who] [data-agent=farrenc]")!.dispatchEvent(new Event("click"));
  assert.deepEqual(emitted.light, [["farrenc"]]);
  assert.equal(find("[data-test=board-flow-legend]")!.getAttribute("aria-hidden"), "true");
});

test("the facts of a state say who steps in, level by level, with a way to each agent's page, and never the bare word « Vous »", async () => {
  const { find, findAll } = await mount(WorkflowFacts, { flow: cast, selected: "plan", type: "work", director: { name: "Jean", face: "/api/director/avatar" } });
  const rows = findAll("[data-test=board-flow-who] li").map((li) => (li.className === "who-list__sep" ? li.textContent!.trim() : [...li.children].map((c) => c.textContent!.trim()).filter(Boolean).join(" ")));
  assert.deepEqual(rows, ["FARRENC recrue", "VousGo · Réviser · Abandonner « Verdict de cadrage »", "par son type", "BACH handler · work", "sur tout le board", "BEETHOVEN Board Steward · veille"]);
  assert.equal(find("[data-test=board-flow-who] a")!.getAttribute("href"), "/agents/farrenc");
  const again = await mount(WorkflowFacts, { flow: cast, selected: "implement", type: "work", director });
  assert.match(again.find("[data-test=board-flow-who] li.who-list__dir")!.textContent!, /même verdict qu'en PLAN/);
});

test("a state nobody is declared on says so, and still shows its type's handler", async () => {
  const { find } = await mount(WorkflowFacts, { flow: { ...cast, states: cast.states.map((s) => ({ ...s, recruits: [], entry: [] })) }, selected: "plan", type: "", director });
  assert.match(find("[data-test=board-flow-who]")!.textContent!, /Personne n'est déclaré sur cet état/);
});

test("the facts of a state write what it takes as a list by hand: the verdict with the option that opens it and what it judges, what may be demanded, with the line of the file that asks each", async () => {
  const { find, findAll } = await mount(WorkflowFacts, { flow: cast, selected: "plan", type: "work", director });
  assert.deepEqual(findAll("[data-test=board-gate-hand]").map((h) => h.textContent!.trim()), ["par vous"]);
  const rows = findAll("[data-test=board-gate-row]");
  assert.deepEqual(rows.map((r) => r.getAttribute("data-k")), ["decision", "demand"]);
  assert.match(rows[0]!.textContent!, /« Verdict de cadrage » verte \(Go\)/);
  assert.match(rows[0]!.textContent!, /votre verdict ouvre PLAN · il juge « Le cadrage »/);
  assert.match(rows[0]!.querySelector("code")!.textContent!, /when : decision = "framing"/);
  assert.match(rows[1]!.textContent!, /exigeable par vous : Prototype/);
  assert.match(rows[1]!.querySelector("code")!.textContent!, /demandable = \["prototype"\]/);
  const again = await mount(WorkflowFacts, { flow: cast, selected: "implement", type: "work", director });
  assert.deepEqual(again.findAll("[data-test=board-gate-hand]").map((h) => h.textContent!.trim()), ["par vous", "par le handler"]);
  assert.match(again.find("[data-test=board-gate-row]")!.textContent!, /même verdict qu'en PLAN/);
  assert.match(find("[data-test=board-gate]")!.textContent!, /par vous/);
});

test("a state with nothing to enter says so; the one a card is born in says it is born there", async () => {
  assert.match((await mount(WorkflowFacts, { flow: cast, selected: "framing", type: "work", director })).find("[data-test=board-gate-none]")!.textContent!, /Une carte y naît : rien n'est exigé/);
  const open = { ...cast, states: cast.states.map((s) => (s.id === "framing" ? { ...s, start: false } : s)) };
  assert.match((await mount(WorkflowFacts, { flow: open, selected: "framing", type: "work", director })).find("[data-test=board-gate-none]")!.textContent!, /Rien n'est exigé pour y entrer/);
});

test("who steps in says the options of the Director's verdict, the one that opens it in evidence", async () => {
  const { find, findAll } = await mount(WorkflowFacts, { flow: cast, selected: "plan", type: "work", director });
  assert.deepEqual(findAll("[data-test=board-flow-who] .who-list__opts").map((o) => o.textContent!.replace(/\s+/g, " ").trim()), ["Go · Réviser · Abandonner"]);
  assert.equal(find("[data-test=board-flow-who] .who-list__opts b")!.textContent, "Go");
});

test("the name of the state chosen is in bold in its facts, and its box is outlined thick in the accent", () => {
  const css = readFileSync(new URL("../../../../../app/assets/css/components/board.css", import.meta.url), "utf8");
  assert.match(css, /\.board-flow-facts h3 \{[^}]*font-weight: 700/);
  assert.match(css, /\.board-flow__node\[data-selected\] \.board-flow__box \{ stroke-width: 3; stroke: var\(--sk-accent\); \}/);
});

// The Debussy board: each gate is drawn on the box where the card produces it, the state before the one it opens.
const debussy = (more = {}) => props({ flow: DEBUSSY_FLOW, type: "work", ...more });
const opens = (els: Element[]) => els.map((e) => e.getAttribute("data-opens"));
const word = (e: Element | null) => [...e!.querySelectorAll("text")].at(-1)!.textContent!.trim();

test("529:C1 « Verdict de cadrage » is on En attente du Go, and on Plan only the dimmed one of Implémentation", async () => {
  const { find, findAll } = await mount(Workflow, debussy());
  assert.equal(find("[data-test=board-flow-verdict-go]")!.getAttribute("data-opens"), "plan");
  assert.equal(word(find("[data-test=board-flow-verdict-go]")), "Verdict de cadrage");
  assert.equal(findAll("[data-test=board-flow-verdict-plan]:not([data-same])").length, 0);
  assert.deepEqual(findAll("[data-test=board-flow-verdict-plan][data-same]").map((e) => e.getAttribute("data-opens")), ["implement"]);
  assert.equal(word(find("[data-test=board-flow-verdict-plan]")), "Verdict de cadrage");
});

test("529:C2 « Validation » is on À valider and nothing of the Director's is on Atterrissage", async () => {
  const { find, findAll } = await mount(Workflow, debussy());
  assert.equal(find("[data-test=board-flow-verdict-validation]")!.getAttribute("data-opens"), "landing");
  assert.equal(word(find("[data-test=board-flow-verdict-validation]")), "Validation");
  assert.equal(findAll("[data-test=board-flow-verdict-landing]").length, 0);
});

test("529:C3 the pieces are on the state where they are given: Le cadrage on Cadrage, La PR on Implémentation and on À valider", async () => {
  const { findAll } = await mount(Workflow, debussy());
  const on = (state: string) => findAll(`[data-test^=board-flow-piece-${state}-]`);
  assert.deepEqual(opens(on("framing")), ["go"]);
  assert.match(on("framing")[0]!.querySelector("title")!.textContent!, /Le cadrage/);
  assert.deepEqual(opens(on("implement")), ["review"]);
  assert.deepEqual(opens(on("validation")), ["landing"]);
  assert.match(on("implement")[0]!.querySelector("title")!.textContent!, /La PR/);
  assert.match(on("validation")[0]!.querySelector("title")!.textContent!, /La PR/);
});

test("529:C4 with quick, « Verdict de cadrage » on En attente du Go opens Implémentation", async () => {
  const { find } = await mount(Workflow, debussy({ type: "quick" }));
  assert.equal(find("[data-test=board-flow-verdict-go]")!.getAttribute("data-opens"), "implement");
  assert.match(find("[data-test=board-flow-verdict-go] title")!.textContent!, /il ouvre Implémentation/);
});

test("529:C5 with every type, each gate has one mark, and Fermée carries none", async () => {
  const { findAll } = await mount(Workflow, debussy({ type: "" }));
  for (const s of DEBUSSY_FLOW.states.filter((x) => x.entry.length)) {
    const hosts = new Set(findAll(`[data-opens=${s.id}]`).map((e) => e.getAttribute("data-test")!.replace(/^board-flow-(verdict|piece)-/, "").replace(/-\d+$/, "")));
    assert.equal(hosts.size, 1, `${s.id} is drawn on one box`);
  }
  assert.equal(findAll("[data-test^=board-flow-verdict-closed], [data-test^=board-flow-piece-closed-]").length, 0);
});

test("529:C7 the legend says what it takes to leave, and a verdict says which state it opens", async () => {
  const { find } = await mount(Workflow, debussy());
  assert.match(find("[data-test=board-flow-legend]")!.textContent!, /Pour sortir :/);
  assert.match(find("[data-test=board-flow-verdict-go] title")!.textContent!, /Verdict de cadrage : vous le rendez ici, il ouvre Plan/);
  assert.match(find("[data-test=board-flow-verdict-plan] title")!.textContent!, /Même verdict qu'en En attente du Go/);
});

test("529:C6 the panel of a state says what it takes to go to the next, and the Director stands where he gives his verdict", async () => {
  const { find, findAll } = await mount(WorkflowFacts, { flow: DEBUSSY_FLOW, selected: "go", type: "work", director });
  assert.match(find("[data-test=board-gate]")!.textContent!, /Le cadrage/);
  const exit = find("[data-test=board-gate-exit][data-opens=plan]")!;
  assert.match(exit.textContent!, /Pour aller en Plan/);
  assert.match(exit.textContent!, /par vous/);
  assert.match(exit.textContent!, /« Verdict de cadrage » verte \(Go\)/);
  assert.match(find("[data-test=board-flow-who]")!.textContent!, /Verdict de cadrage/);
  assert.equal(findAll("[data-test=board-gate-exit]").length, 1);
});

test("the name of a box says what it takes to leave it", async () => {
  const { find } = await mount(Workflow, debussy());
  const label = find("[data-test=board-flow-state-go]")!.getAttribute("aria-label")!;
  assert.match(label, /Pour en sortir vers Plan : /);
  assert.match(label, /Verdict de cadrage/);
});

const at = (e: Element) => (e.getAttribute("transform")!.match(/translate\(([-\d.]+),([-\d.]+)\)/)!.slice(1).map(Number) as [number, number]);

test("529:C8 the tab straddles the bottom edge like the discs, and leaves the id of the state readable", async () => {
  const { find } = await mount(Workflow, debussy());
  const tab = at(find("[data-test=board-flow-verdict-go]")!), disc = at(find("[data-test^=board-flow-piece-framing-]")!);
  assert.equal(tab[1] + 10, disc[1], "the tab is centred on the edge, as the discs are");
  assert.ok(tab[1] >= 38, "it starts under the line of the id (y 37)");
});

test("529:C9 the exit never runs over the faces of who stands on the state, whatever the type", async () => {
  const crowd = { ...DEBUSSY_FLOW, states: DEBUSSY_FLOW.states.map((s) => (s.id === "go" || s.id === "plan" ? { ...s, recruits: ["a", "b", "c"] } : s)) };
  for (const type of ["work", ""]) {
    const { findAll } = await mount(Workflow, props({ flow: crowd, type }));
    for (const id of ["go", "plan"]) {
      const faces = findAll(`[data-test^=board-flow-face-${id}-]`).map((f) => at(f)[0] - 13);
      assert.ok(faces.length > 0);
      const marks = [...findAll(`[data-test=board-flow-verdict-${id}]`).map((e) => at(e)[0] + Number(e.querySelector("rect")?.getAttribute("width") ?? 20)), ...findAll(`[data-test^=board-flow-piece-${id}-]`).map((e) => at(e)[0] + 9.5)];
      assert.ok(marks.length > 0);
      assert.ok(Math.max(...marks) <= Math.min(...faces), `${id}/${type}: exit ends at ${Math.max(...marks)}, faces start at ${Math.min(...faces)}`);
    }
  }
});

const piece = (id: string, label: string, form = "file") => ({ id, label, form });
const made = { ...flow, states: flow.states.map((s) => (s.id === "b" ? { ...s, produces: [piece("plan", "Le plan"), piece("pr", "La PR", "link")] } : s)) };

test("530:C3 a state that produces says its pieces, by the label of the file, with their ids and the note that it is an expectation", async () => {
  const { find, findAll } = await mount(WorkflowFacts, { flow: made, selected: "b", type: "", director });
  assert.ok(find("[data-test=board-flow-made]"));
  const rows = findAll("[data-test=board-made-row]");
  assert.deepEqual(rows.map((r) => [r.querySelector("b")!.textContent, r.querySelector("code")!.textContent]), [["Le plan", "plan"], ["La PR", "pr"]]);
  assert.match(find("[data-test=board-flow-made]")!.textContent!, /Déclaré par le board/);
});

test("530:C3 a state without a piece, on a board that declares some, says so", async () => {
  const { find } = await mount(WorkflowFacts, { flow: made, selected: "a", type: "", director });
  assert.match(find("[data-test=board-made-none]")!.textContent!, /Aucune pièce n'est déclarée pour cet état/);
});

test("530:C5 a board without the key draws no such section", async () => {
  const { find } = await mount(WorkflowFacts, { flow, selected: "b", type: "", director });
  assert.equal(find("[data-test=board-flow-made]"), null);
});
