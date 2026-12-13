import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentListing, AgentView } from "../../utils/assignments.ts";
import { agentRoster, rosterState } from "../../utils/roster.ts";
import Roster from "./Roster.vue";

const agent = (id: string, o: Partial<AgentView> = {}): AgentView =>
  ({
    id, declared_by: ["instance"], name: "", face: "", personality: "", title: "", instructions: "", model: "", effort: "", skills: [], allowed_tools: [],
    disallowed_tools: [], error: "", department: "", assignments: 0, cost_usd: 0, ...o, shown: o.shown || o.name || id,
  }) as AgentView;
type Place = AgentListing["places"][number];
const holds = (id: string, ...posts: string[]) => ({ agent: id, posts: posts.map((post) => ({ post, function_name: "F", requests: "" })), recruit: false });
const team = (id: string) => ({ agent: id, posts: [], recruit: true });
const place = (scope: string, scope_name: string, agents: Place["agents"]): Place => ({ scope, scope_name, agents });
const roster = (agents: AgentView[], places: Place[] = [], at = "") => agentRoster({ agents, departments: [], places, posts: [] } as AgentListing, rosterState({ place: at }));

const WORLD = roster(
  [
    agent("ravel", { name: "Ravel", department: "Dev", title: "Développeur", cost_usd: 2, face: "r.png" }),
    agent("satie", { name: "Satie", department: "Dev", model: "opus", effort: "high", cost_usd: 1 }),
    agent("cage", { name: "Cage", cost_usd: 0.5 }),
    agent("ghost", { declared_by: [], assignments: 3, cost_usd: 4 }),
  ],
  [place("instance:i", "Medicis", [holds("ravel", "Steward")]), place("b:1", "Un", [holds("ravel", "Build"), team("cage")])],
);
const text = (el: Element | null) => el!.textContent!.replace(/\s+/g, " ");

test("a table: the agent, a column per place, the cost last; a row per agent under its department with its cost", async () => {
  const { find, findAll } = await mount(Roster, { roster: WORLD });
  assert.deepEqual([...find("[data-test=agents] thead")!.querySelectorAll("th")].map((h) => text(h).trim()), ["Agent", "Medicis", "Un", "Coût cumulé"]);
  const [dev, none] = findAll("[data-test=agents-department]");
  assert.match(text(dev!), /Dev[\s\S]*2 agents[\s\S]*\$3\.00/);
  assert.match(text(none!), /Sans département/);
  const [ravel, satie, cage] = findAll("[data-test=agent-row]");
  assert.match(text(ravel!), /Ravel[\s\S]*Développeur[\s\S]*Steward[\s\S]*Build[\s\S]*\$2\.00/);
  assert.match(text(satie!), /Satie[\s\S]*opus · high[\s\S]*\$1\.00/);
  assert.match(text(cage!), /Équipe/);
  assert.equal(findAll("[data-test=agent-row]").length, 3);   // the registry's entry is no row
});

test("the cell of an agent leads to its page and has « Converser » and its face", async () => {
  const { find, findAll, emitted } = await mount(Roster, { roster: WORLD });
  const [ravel] = findAll("[data-test=agent-row]");
  assert.equal(ravel!.querySelector("a")!.getAttribute("href"), "/agents/ravel");
  assert.equal(ravel!.querySelector("img")!.getAttribute("src"), "/api/agents/ravel/face");
  (find("[data-test=talk-button]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.talk, [["ravel"]]);
});

test("an agent on no place says so; two of the same name each say with whom", async () => {
  const r = roster([agent("a1", { name: "Ravel" }), agent("b2", { name: "Ravel" })], [place("b:1", "Un", [holds("a1", "Build")])]);
  const { findAll } = await mount(Roster, { roster: r });
  const [a1, b2] = findAll("[data-test=agent-row]");
  assert.match(text(a1!), /Même nom qu'un autre agent/);
  assert.match(text(b2!), /Même nom qu'un autre agent/);
  assert.doesNotMatch(text(a1!), /Sur aucun lieu/);
  assert.match(text(b2!), /Sur aucun lieu/);
});

test("an agent file that does not read is warned of at the top, with its file and its error; without one, no warning", async () => {
  const bad = roster([agent("ravel", { error: "ligne 9 : effort inconnu" })]);
  const { find } = await mount(Roster, { roster: bad });
  assert.match(text(find("[data-test=agents-unreadable]")), /agents\/ravel\.toml[\s\S]*ligne 9 : effort inconnu/);
  assert.equal((await mount(Roster, { roster: WORLD })).find("[data-test=agents-unreadable]"), null);
});

test("the entries of the registry with no file nor post are folded: their number and cost, then each with its link", async () => {
  const { find } = await mount(Roster, { roster: WORLD });
  const fold = find("[data-test=agents-registry]")!;
  assert.match(text(fold), /1 entrée du registre[\s\S]*\$4\.00/);
  assert.equal(fold.querySelector("a"), null);   // folded
  (fold.querySelector("button") as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r, 5));
  assert.equal(fold.querySelector("a")!.getAttribute("href"), "/agents/ghost");
  assert.equal((await mount(Roster, { roster: roster([agent("a")]) })).find("[data-test=agents-registry]"), null);
});

test("the description of the role is the tooltip of the line, the fallback has none, and the badge does not say the role twice", async () => {
  const { findAll } = await mount(Roster, { roster: roster([agent("ravel", { name: "Ravel", title: "Développeur", description: "Écrit le code." }), agent("satie", { name: "Satie", model: "opus", effort: "high" })]) });
  const [ravel, satie] = findAll("[data-test=agent-row]");
  assert.equal(ravel!.querySelector("[data-test=agent-line]")!.getAttribute("title"), "Écrit le code.");
  assert.equal(satie!.querySelector("[data-test=agent-line]")!.hasAttribute("title"), false);
  assert.equal(ravel!.querySelector("[data-test=role]"), null);
});

test("492:C1 492:C2 « Agent » and « Coût cumulé » are sort buttons: the order in effect has its arrow and aria-sort, a click says the column", async () => {
  const { findAll, emitted } = await mount(Roster, { roster: WORLD });
  const [agentHead, , , costHead] = findAll("[data-test=agents] thead th");
  assert.equal(agentHead!.getAttribute("aria-sort"), "ascending");
  assert.equal(agentHead!.querySelector("button.table__sort [data-icon]")?.getAttribute("data-icon"), "i-lucide-arrow-up");
  assert.equal(costHead!.getAttribute("aria-sort"), "none");
  assert.equal(costHead!.querySelector("[data-icon]"), null);
  (costHead!.querySelector("button.table__sort") as HTMLButtonElement).click();
  assert.deepEqual(emitted.sort, [["cost"]]);
});

test("492:C2 a roster sorted by cost, dearest first, puts « descending » on the cost and « none » on Agent", async () => {
  const byCost = agentRoster({ agents: [agent("a")], departments: [], places: [], posts: [] } as AgentListing, { place: "", sort: { key: "cost", asc: false } });
  const { findAll } = await mount(Roster, { roster: byCost });
  const heads = findAll("[data-test=agents] thead th");
  assert.equal(heads[1]!.getAttribute("aria-sort"), "descending");
  assert.equal(heads[0]!.getAttribute("aria-sort"), "none");
});

test("492:C1 492:C6 each place's header is a sort button that says its scope; the sorted place has its arrow and aria-sort, the filtered one keeps data-lit", async () => {
  const places = [place("instance:i", "Medicis", [holds("ravel", "Steward")]), place("b:1", "Un", [holds("ravel", "Build")])];
  const at = agentRoster({ agents: [agent("ravel")], departments: [], places, posts: [] } as AgentListing, { place: "b:1", sort: { key: "b:1", asc: true } });
  const { findAll, emitted } = await mount(Roster, { roster: at });
  const heads = findAll("[data-test=agents] thead th");
  assert.equal(heads[1]!.getAttribute("aria-sort"), "none");
  assert.equal(heads[1]!.querySelector("[data-icon]"), null);
  assert.equal(heads[2]!.getAttribute("aria-sort"), "ascending");
  assert.equal(heads[2]!.querySelector("button.table__sort [data-icon]")?.getAttribute("data-icon"), "i-lucide-arrow-up");
  assert.equal(heads[2]!.hasAttribute("data-lit"), true);
  (heads[1]!.querySelector("button.table__sort") as HTMLButtonElement).click();
  assert.deepEqual(emitted.sort, [["instance:i"]]);
});
