import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import TriageRegion from "./TriageRegion.vue";

startEach(import.meta.url);

const idea = (n: number, title: string, brief = "", more: Record<string, unknown> = {}) =>
  ({ key: `intake:${n}`, source: "idea", title, brief, board: "", group: "", type: "", triage: "raw", reason: "", done_by: null, merged_into: "", card: null, horizon: "", created_at: "2026-11-28T10:00:00Z", created_by: "director", created_by_name: "director", ...more });
const CHOSEN = { board: "b1", board_name: "Debussy", type: "feature" };   // an intake whose board and type were decided
const BOARDS = { boards: [{ id: "b1", name: "Debussy", problem: "", post: false, types: [{ id: "feature", label: "feature" }] }] };

function serve(raw: ReturnType<typeof idea>[]) {
  const live = [...raw];
  gateway.on("GET /api/plan", () => ({ cut: {}, columns: [{ key: "", tiles: live.map((intake) => ({ kind: "intake", intake })) }], triage: live }));
  gateway.on("GET /api/boards", BOARDS);
  gateway.on("GET /api/plan/issues", { issues: [], failure: "" });
  gateway.on("POST /api/plan/changes", (call: { body?: unknown }) => { live.splice(live.findIndex((i) => i.key === (call.body as { key: string }).key), 1); return { key: "x", before: { kind: "triaged", triage: "raw" }, after: {} }; });
  return live;
}
const region = async (props: Record<string, unknown> = { capturing: false }) => { const m = await mount(TriageRegion, props); await settle(); return m; };

test("with nothing at all, it welcomes a first use and offers to note an idea", async () => {
  serve([]);
  const { find, emitted } = await region();
  assert.match(find("[data-test=plan-empty-first]")!.textContent ?? "", /Rien n'arrive encore ici/);
  (find("[data-test=plan-empty-capture]") as HTMLButtonElement).click();
  assert.deepEqual(emitted["update:capturing"], [[true]]);
});

test("the intakes to sort are listed, the first in front with its title and its brief", async () => {
  serve([idea(1, "Premier", "Le brief du premier"), idea(2, "Second")]);
  const { find, findAll } = await region();
  assert.equal(findAll("[data-test=plan-intake]").length, 2);
  assert.match(find("[data-test=plan-focus]")!.textContent ?? "", /Premier/);
  assert.match(find("[data-test=plan-focus]")!.textContent ?? "", /Le brief du premier/);
});

test("choosing another row brings it in front", async () => {
  serve([idea(1, "Premier"), idea(2, "Second")]);
  const { find, findAll } = await region();
  (findAll("[data-test=plan-intake]")[1] as HTMLButtonElement).click();
  await settle();
  assert.match(find("[data-test=plan-focus]")!.textContent ?? "", /Second/);
});

test("ranking sends the form as a ready triage, the intake leaves the list, and no card is asked for", async () => {
  serve([idea(1, "Premier", "Un brief", CHOSEN), idea(2, "Second")]);
  const { find, findAll } = await region();
  (find("[data-test=plan-rank]") as HTMLButtonElement).click();
  await settle();
  assert.deepEqual(gateway.to("POST /api/plan/changes")[0]!.body, { key: "intake:1", change: { kind: "triaged", triage: "ready", board: "b1", type: "feature", brief: "Un brief" } });
  assert.equal(findAll("[data-test=plan-intake]").length, 1);
  assert.match(find("[data-test=plan-focus]")!.textContent ?? "", /Second/);
  assert.equal(gateway.calls.some((c) => c.path.startsWith("/api/cards")), false);
});

test("dropping asks for a motive first, then sends it", async () => {
  serve([idea(1, "Premier")]);
  const { find } = await region();
  (find("[data-test=plan-drop]") as HTMLButtonElement).click();
  await settle();
  assert.equal(gateway.to("POST /api/plan/changes").length, 0);
  (find("[data-test=plan-motive-scope]") as HTMLButtonElement).click();
  await settle();
  (find("[data-test=plan-drop-submit]") as HTMLButtonElement).click();
  await settle();
  assert.deepEqual((gateway.to("POST /api/plan/changes")[0]!.body as { change: unknown }).change, { kind: "dropped", reason: "Hors périmètre" });
});

test("once every intake is sorted, it says so and leads to the road", async () => {
  serve([idea(1, "Seule")]);
  const { find } = await region();
  (find("[data-test=plan-clarify]") as HTMLButtonElement).click();
  await settle();
  assert.match(find("[data-test=plan-empty-done]")!.textContent ?? "", /Tout est trié/);
  assert.equal((find("[data-test=plan-empty-road]") as HTMLAnchorElement).getAttribute("href"), "/plan?vue=route");
});

test("a refusal of the plan is told, and the intake stays", async () => {
  serve([idea(1, "Premier", "", CHOSEN)]);
  gateway.on("POST /api/plan/changes", () => { throw gateway.failure(422, "une entrée prête a un board, un type et un brief"); });
  const { find, findAll } = await region();
  (find("[data-test=plan-rank]") as HTMLButtonElement).click();
  await settle();
  assert.match(find("[data-test=plan-failure]")!.textContent ?? "", /un board, un type et un brief/);
  assert.equal(findAll("[data-test=plan-intake]").length, 1);
});

const gh = (n: number, title: string) => ({ source: `acme/produit#${n}`, number: n, title, body: "Un corps", url: "", board: "b1", board_name: "Debussy", group: "backlog", card: null });

test("the issues the groups offer are listed apart from the ideas, and taking one brings it in front as an intake", async () => {
  const live = serve([idea(1, "Une idée")]);
  let offered = [gh(12, "Le tableau")];
  gateway.on("GET /api/plan/issues", () => ({ issues: offered, failure: "" }));
  gateway.on("POST /api/plan/issues", () => { offered = []; live.push({ ...idea(2, "Le tableau"), source: "issue:acme/produit#12" }); return live[1]; });
  const { find, findAll } = await region();
  const row = find("[data-test=plan-issue]")!;
  assert.match(row.textContent ?? "", /Le tableau/);
  assert.match(row.textContent ?? "", /#12 · Debussy/);
  (find("[data-test=plan-issue-take]") as HTMLButtonElement).click();
  await settle();
  assert.equal(findAll("[data-test=plan-issue]").length, 0);
  assert.match(find("[data-test=plan-focus]")!.textContent ?? "", /Le tableau/);
});

const counted = (find: (s: string) => Element | null) => find("[data-test=plan-issues] h3")!.textContent!.replace("Relire sur GitHub", "").trim();

test("the issues are not counted before GitHub has said them, nor where it does not say them", async () => {
  serve([idea(1, "Une idée")]);
  let say!: (body: object) => void;
  gateway.on("GET /api/plan/issues", () => new Promise((said) => { say = said; }));
  const { find } = await region();
  assert.equal(counted(find), "Issues…");
  say({ issues: [gh(12, "Le tableau")], failure: "" });
  await settle();
  assert.equal(counted(find), "Issues1");
  for (const answer of [() => ({ issues: [], failure: "gh auth login" }), () => { throw gateway.failure(502, "passerelle arrêtée"); }]) {
    gateway.on("GET /api/plan/issues", answer);
    (find("[data-test=plan-issues-reread]") as HTMLButtonElement).click();
    await settle();
    assert.equal(counted(find), "Issues");
    assert.match(find("[data-test=plan-issues-failure]")!.textContent ?? "", /gh auth login|passerelle arrêtée/);
  }
});

test("asking again reads the issues on GitHub anew", async () => {
  serve([idea(1, "Une idée")]);
  const { find } = await region();
  (find("[data-test=plan-issues-reread]") as HTMLButtonElement).click();
  await settle();
  assert.deepEqual(gateway.to("GET /api/plan/issues").map((c) => (c.query as { fresh: boolean }).fresh), [false, true]);
});

test("when GitHub is down, a banner says why and the ideas are still sorted", async () => {
  serve([idea(1, "Une idée")]);
  gateway.on("GET /api/plan/issues", { issues: [], failure: "gh auth login" });
  const { find, findAll } = await region();
  assert.match(find("[data-test=plan-issues-failure]")!.textContent ?? "", /gh auth login/);
  assert.equal(findAll("[data-test=plan-intake]").length, 1);
});

test("the ranking form offers the features and a new one, which asks for its title, and ranking sends what it picked", async () => {
  serve([idea(1, "Premier", "Un brief", CHOSEN)]);
  gateway.on("GET /api/plan", () => ({ cut: {}, columns: [{ key: "now", tiles: [{ kind: "feature", feature: { key: "feature:1", title: "Planifier", destination: "x", horizon: "now", intakes: [], progress: { total: 0, done: 0, failed: 0, working: 0, to_arm: 0 } } }] }], triage: [idea(1, "Premier", "Un brief", CHOSEN)] }));
  gateway.on("POST /api/plan/features", { key: "feature:2", title: "Neuve", destination: "", horizon: "", intakes: [], progress: { total: 0, done: 0, failed: 0, working: 0, to_arm: 0 } });
  const { find } = await region();
  const pick = find("[data-test=plan-feature-pick]") as HTMLSelectElement;
  assert.deepEqual([...pick.options].map((o) => o.textContent), ["Sans feature", "Planifier", "Nouvelle feature…"]);
  assert.equal(find("[data-test=plan-feature-new]"), null);
  pick.value = "__new";
  pick.dispatchEvent(new Event("change"));
  await settle();
  assert.equal((find("[data-test=plan-rank]") as HTMLButtonElement).disabled, true);
  const title = find("[data-test=plan-feature-title]") as HTMLInputElement;
  title.value = "Neuve";
  title.dispatchEvent(new Event("input"));
  await settle();
  (find("[data-test=plan-rank]") as HTMLButtonElement).click();
  await settle();
  assert.deepEqual(gateway.to("POST /api/plan/features")[0]!.body, { title: "Neuve", destination: "" });
  assert.deepEqual(gateway.to("POST /api/plan/changes").map((c) => (c.body as { change: { kind: string } }).change.kind), ["triaged", "attached"]);
});

const PEOPLE = [{ login: "alma", name: "Alma" }, { login: "boris", name: "Boris" }];

test("424:C1 with several Directors the form offers « Pour », says who the card is born for, and ranking addresses the intake", async () => {
  serve([idea(1, "Premier", "Un brief", CHOSEN)]);
  gateway.on("GET /api/plan/addressees", PEOPLE);
  const { find } = await region();
  const pick = find("[data-test=plan-addressee]") as HTMLSelectElement;
  assert.ok(pick);
  assert.equal(find("[data-test=plan-addressee-effect]"), null);
  pick.value = "boris";
  pick.dispatchEvent(new Event("change"));
  await settle();
  assert.match(find("[data-test=plan-addressee-effect]")!.textContent ?? "", /Naîtra au nom de Boris/);
  (find("[data-test=plan-rank]") as HTMLButtonElement).click();
  await settle();
  const sent = gateway.to("POST /api/plan/changes").map((c) => (c.body as { change: { kind: string; addressee?: string } }).change);
  assert.deepEqual(sent.map((c) => c.kind), ["triaged", "addressed"]);
  assert.equal(sent[1]!.addressee, "boris");
});

test("with no one to address, the field is hidden and ranking addresses nobody", async () => {
  serve([idea(1, "Premier", "Un brief", CHOSEN)]);
  gateway.on("GET /api/plan/addressees", [PEOPLE[0]]);
  const { find } = await region();
  assert.equal(find("[data-test=plan-addressee]"), null);
  (find("[data-test=plan-rank]") as HTMLButtonElement).click();
  await settle();
  assert.deepEqual(gateway.to("POST /api/plan/changes").map((c) => (c.body as { change: { kind: string } }).change.kind), ["triaged"]);
});

const LIMITED = { columns: "horizon", rows: "none", scope: "all", boards: ["b1"] };

test("491:C3 limited to a board, the triage asks it, counts what the plan answers, and heads the intakes without a board « Sans board »", async () => {
  gateway.on("GET /api/plan", () => ({ cut: {}, columns: [], triage: [{ ...idea(1, "Du board"), board: "b1" }, idea(2, "Sans board"), idea(3, "Sans board encore")] }));
  gateway.on("GET /api/boards", BOARDS);
  gateway.on("GET /api/plan/issues", { issues: [], failure: "" });
  const { findAll } = await region({ capturing: false, cut: LIMITED });
  assert.equal(gateway.to("GET /api/plan")[0]!.query?.board, "b1");
  assert.equal(gateway.to("GET /api/plan/issues")[0]!.query?.board, "b1");
  assert.equal(findAll("[data-test=plan-intake]").length, 3);
  const heads = findAll("[data-test=plan-without-board]");
  assert.equal(heads.length, 1);
  assert.match(heads[0]!.textContent ?? "", /Sans board/);
  assert.equal(heads[0]!.nextElementSibling, findAll("[data-test=plan-intake]")[1]);
});

test("without a limit, no title « Sans board » is drawn", async () => {
  serve([idea(1, "A"), idea(2, "B")]);
  const { findAll } = await region();
  assert.equal(findAll("[data-test=plan-without-board]").length, 0);
});

test("491:C9 a scope the plan refuses is told as a failed read is today, and the region stands", async () => {
  gateway.on("GET /api/plan", () => { throw gateway.failure(422, "coupe non admise : pas de board 'zz'", "CUT"); });
  gateway.on("GET /api/boards", BOARDS);
  gateway.on("GET /api/plan/issues", { issues: [], failure: "" });
  const { find } = await region({ capturing: false, cut: { ...LIMITED, boards: ["zz"] } });
  assert.ok(find("[data-test=plan-triage]"));
  assert.match(find("[data-test=plan-triage]")!.textContent ?? "", /La passerelle ne répond pas/);
});

const choose = async (el: Element | null, value: string) => { (el as HTMLSelectElement).value = value; el!.dispatchEvent(new Event("change")); await settle(); };
const TWO = { boards: [...BOARDS.boards, { id: "b2", name: "Site", problem: "", post: false, types: [{ id: "page", label: "Page" }, { id: "text", label: "Texte" }] }] };

test("an idea without a board opens with none and no type, « Ranger : prête » disabled, and neither the form nor its button ranks it until both are chosen", async () => {
  serve([idea(1, "Premier", "Un brief")]);
  gateway.on("GET /api/boards", TWO);
  const { find } = await region();
  const [board, type, rank] = ["board", "type", "rank"].map((x) => find(`[data-test=plan-${x}]`)!) as [HTMLSelectElement, HTMLSelectElement, HTMLButtonElement];
  assert.deepEqual([board.value, board.selectedOptions[0]!.textContent, type.value, type.selectedOptions[0]!.textContent], ["", "Choisir un board…", "", "Choisir un type…"]);
  assert.equal(rank.disabled, true);
  assert.equal(find("[data-test=plan-decide-hint]")!.textContent, "Choisissez son board et son type pour la ranger prête.");
  find("[data-test=plan-decide]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
  assert.equal(gateway.to("POST /api/plan/changes").length, 0);
  await choose(board, "b2");
  assert.equal(rank.disabled, true, "a board of two types leaves the type to choose");
  await choose(type, "text");
  assert.equal(rank.disabled, false);
  assert.match(find("[data-test=plan-decide-hint]")!.textContent ?? "", /suffisent pour l'armer/);
  rank.click();
  await settle();
  assert.deepEqual((gateway.to("POST /api/plan/changes")[0]!.body as { change: unknown }).change, { kind: "triaged", triage: "ready", board: "b2", type: "text", brief: "Un brief" });
});

test("what is still to choose is said in English too", async () => {
  await inLanguage("en", async () => {
    serve([idea(1, "Premier")]);
    const { find } = await region();
    assert.equal(find("[data-test=plan-decide-hint]")!.textContent, "Pick its board and its type to rank it ready.");
  });
});
