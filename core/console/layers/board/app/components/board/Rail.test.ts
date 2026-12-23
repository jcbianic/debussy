import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import type { BoardDetail } from "../../utils/boards.ts";
import Rail from "./Rail.vue";

const post = (function_: string, agent: string) => ({ function: function_, agent, agent_name: agent, tunable: false });
const detail = (): BoardDetail => ({
  board: {
    id: "flux", name: "Flux", description: "", routines: [], presets: [], preset: "", modified: false, watch: null, created_at: "", updated_at: "2026-01-01T10:00:00Z", requester: "id-9", requester_name: "steward-flux", start: "todo",
    states: [{ id: "todo", label: "À faire", start: true, sources: null, when: "", end: "", fold: false, steward: null, demandable: [] }], columns: [], types: [], issues: [],
    steward: post("board-steward", "lead"), recipes: [], activity: { first: "awaits", late: 0 }, repositories: [], problem: "", icon: "kanban", color: "", is_self: false, group: "", group_rank: 0, capacity: 0, state_capacity: {}, state_pause: {}, paused: false, model: "", post: false,
  },
  definition: "", clones: [], clone: { path: "", present: false, designated: false }, steward: null, conversations: [], sessions: [], journal: [],
} as unknown as BoardDetail);

test("the rail leads to the board's definition, and no longer repeats its id, its birth, its author, its states or its sessions", async () => {
  const { find } = await mount(Rail, { detail: detail() });
  assert.equal(find("[data-test=board-definition-link]")!.getAttribute("href"), "/instance/boards/flux");
  assert.match(find("[data-test=board-facts]")!.textContent!, /Définition/);
  assert.doesNotMatch(find("[data-test=board-facts]")!.textContent!, /Naissance|Créé par|Id/);
  assert.equal(find("[data-test=board-rules]"), null);
  assert.equal(find("[data-test=board-sessions]"), null);
});

test("a late card is said, and the rail no longer says who keeps the cards: the Veille does", async () => {
  const watched = detail();
  watched.board.watch = { steward: post("task-steward", "watcher"), pool: 5, stalled: 30, tries: 2 };
  watched.board.activity.late = 20;
  const { find } = await mount(Rail, { detail: watched });
  assert.match(find("[data-test=board-facts]")!.textContent!, /Retard\s*après 20 min/);
  assert.doesNotMatch(find("[data-test=board-facts]")!.textContent!, /Garde|watcher/);
  const plain = await mount(Rail, { detail: detail() });
  assert.doesNotMatch(plain.find("[data-test=board-facts]")!.textContent!, /Garde|Retard/);
});

test("the recipes are the section Recettes' of the definition's page, not the rail's", async () => {
  const named = detail();
  named.board.recipes = [{ id: "p", label: "Parcours", argv: ["pnpm", "e2e"], cwd: "", repository: "", ready: 0, skill: "", cited_by: [] }];
  const { find } = await mount(Rail, { detail: named, here: true, recruits: [] });
  assert.equal(find("[data-test=board-recipes]"), null);
  assert.equal(find("[data-test=board-rail-recipes]"), null);
});

const recruits = [{ agent: "ravel", agent_name: "Ravel", posts: [{ function: "stage-steward", post: "todo" }, { function: "handler", post: "Idée" }] }, { agent: "poulenc", agent_name: "Poulenc", posts: [] }, { agent: "satie", agent_name: "Satie", posts: [{ function: "handler", post: "Idée" }] }];

test("on the definition's page the rail does not lead to the page it is on, and keeps the Définition fold: the active definition's date and the late cards", async () => {
  const late = detail();
  late.board.activity.late = 60;
  const { find, unfold } = await mount(Rail, { detail: late, here: true, recruits: [] });
  await unfold();
  assert.equal(find("[data-test=board-definition-link]"), null);
  assert.match(find("[data-test=board-facts]")!.textContent!, /Définition/);
  assert.match(find("[data-test=board-facts]")!.textContent!, /Retard\s*après 60 min/);
});

test("the Définition fold says how the file stands, which the banner alone said before", async () => {
  const { find, set, unfold } = await mount(Rail, { detail: detail(), here: true, recruits: [], file: { path: "/i/boards/flux.toml", status: "same", problem: "", text: "" } });
  await unfold();
  assert.match(find("[data-test=board-facts]")!.textContent!, /Fichier\s*à jour : la définition active est celle du fichier/);
  await set({ file: { path: "/i/boards/flux.toml", status: "changed", problem: "", text: "" } });
  assert.match(find("[data-test=board-facts]")!.textContent!, /Fichier\s*[^]*modifié/);
});

test("the Postes fold is folded by default and counts the agents that hold a post, each with the posts it holds; it is the definition's page's alone", async () => {
  const { find, findAll, unfold } = await mount(Rail, { detail: detail(), here: true, recruits });
  const fold = find("[data-test=board-rail-posts]")!;
  assert.equal(fold.getAttribute("data-open"), null);
  assert.equal(fold.querySelector(".fold__head .num")!.textContent, "2");
  await unfold();
  assert.deepEqual(findAll("[data-test=board-agents] li").map((li) => li.textContent!.replace(/\s+/g, " ").trim()), ["RavelGarde l'état « todo », Prend les cartes « Idée »", "SatiePrend les cartes « Idée »"]);
  assert.equal(findAll("[data-test=board-agents] a")[0]!.getAttribute("href"), "/agents/ravel");
  const there = await mount(Rail, { detail: detail(), recruits });
  assert.equal(there.find("[data-test=board-rail-posts]"), null);
});

test("393:C4 the Postes fold says an agent's title after its name, and nothing for one without", async () => {
  const titled = [{ ...recruits[0], title: "Product Owner", description: "" }, recruits[2]!];
  const { findAll, unfold } = await mount(Rail, { detail: detail(), here: true, recruits: titled });
  await unfold();
  const lis = findAll("[data-test=board-agents] li");
  assert.equal(lis[0]!.querySelector(".role")!.textContent!.trim(), "Product Owner");
  assert.equal(lis[1]!.querySelector(".role"), null);
});

test("a board whose posts nobody holds has no Postes fold", async () => {
  const { find } = await mount(Rail, { detail: detail(), here: true, recruits: [recruits[1]] });
  assert.equal(find("[data-test=board-rail-posts]"), null);
});

test("a board that has a repository leads to its clone's page; one that has none shows no fold", async () => {
  const { find } = await mount(Rail, { detail: detail() });
  assert.equal(find("[data-test=board-clone-link]"), null);
  const cloned = detail();
  cloned.clones = [{ path: "/w/flux", designated: true, present: true, repository: "app" }];
  const withClone = await mount(Rail, { detail: cloned });
  assert.equal(withClone.find("[data-test=board-clone-link]")!.getAttribute("href"), "/boards/flux?view=clone");
});

test("on its definition's page the folds are the prototype's, in its order, folded: Définition, Postes, Dépôt (its repositories, and the way to its clone)", async () => {
  const full = detail();
  full.board.repositories = [{ id: "app", repository: "jcbianic/debussy", role: "", default: true, product: false }];
  full.clones = [{ path: "/w/flux", designated: true, present: true, repository: "app" }];
  const recruits = [{ agent: "lead", agent_name: "Lead", posts: [{ function: "board-steward", post: "" }], cards: 0, reliefs: 0, working: false, has_face: false }];
  const { find, findAll, unfold } = await mount(Rail, { detail: full, here: true, recruits });
  assert.deepEqual(findAll("section.fold").map((f) => f.getAttribute("data-test")), ["board-rail-definition", "board-rail-posts", "board-rail-clone"]);
  assert.deepEqual(findAll("section.fold").map((f) => f.hasAttribute("data-open")), [false, false, false]);
  assert.equal(find("[data-test=board-rail-clone] .fold__title")!.textContent, "Dépôt");
  await unfold();
  assert.match(find("[data-test=board-rail-clone]")!.textContent!, /jcbianic\/debussy/);
  assert.equal(find("[data-test=board-clone-link]")!.getAttribute("href"), "/boards/flux?view=clone");
});

test("on the board's own page the definition fold stays open, as before", async () => {
  const { find } = await mount(Rail, { detail: detail() });
  assert.equal(find("[data-test=board-rail-definition]")!.hasAttribute("data-open"), true);
});

test("in English, the threshold of a late card reads as one, never as a lead time", async () => {
  const late = detail();
  late.board.activity.late = 60;
  await inLanguage("en", async () => {
    const facts = (await mount(Rail, { detail: late })).find("[data-test=board-facts]")!;
    const at = [...facts.querySelectorAll("dt")].find((dt) => dt.textContent === "Late after")!;
    assert.equal(`${at.textContent} ${at.nextElementSibling!.textContent}`, "Late after 60 min waiting for the Director");
  });
});
