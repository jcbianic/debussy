import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardDependency, BoardPreview } from "../../utils/boardLibrary.ts";
import Screen from "./Screen.vue";

const grants = {
  word: "developer", source: "acme/s", version: "abc1234", text: "", allowed_tools: ["Bash", "Read"], disallowed_tools: ["WebFetch"], owns: ["repo:docs"],
  model: "opus", effort: "high", skills: ["manage-card", "tdd"], missing_skills: ["manage-card", "tdd"], face: "avatars/vivaldi.png", face_missing: true, face_offer: "vivaldi.png",
  commands: [{ agent: "developer", command: "debussy card show", words: ["card", "show"], options: ["--id"], wrong: "" },
    { agent: "developer", command: "debussy card frobnicate", words: ["card", "frobnicate"], options: [], wrong: "card frobnicate n'est pas une commande" }],
};
const node = (more: Partial<BoardDependency>) => ({ kind: "agent", word: "ravel", answer: "instance", source: "", version: "", needed_by: ["board.steward"], problem: "", grants: null, ...more }) as BoardDependency;
const screen = {
  word: "release", source: "acme/s", version: "abc1234", text: 'name = "Release"\n', name: "Release", states: ["todo", "done"], types: ["feature"],
  posts: [{ place: "board.steward", agent: "ravel", answer: "instance", source: "" }, { place: "types[0].handler", agent: "hr", answer: "générique", source: "" }],
  dependencies: [node({}), node({ word: "hr", answer: "générique", needed_by: ["types[0].handler"] })],
  tests: [{ id: "unit", argv: ["pytest", "-q"], cwd: "core", heavy: true }],
  routines: [{ id: "nightly", label: "Nightly", every: 1440, title: "Audit" }],
  recipes: [{ id: "apercu", label: "Aperçu", argv: ["node", "preview.mjs", "--console-port", "{port}"], cwd: "core/console", repository: "", ready: 180,
    cited_by: [{ type: "feature", type_label: "Feature", artifact: "app", artifact_label: "L'application" }, { type: "quick", type_label: "Quick", artifact: "app", artifact_label: "L'application" }] }],
  servers: [{ type: "feature", artifact: "app", label: "L'application", argv: ["pnpm", "dev", "--port", "{port}"], cwd: "web", repository: "" }],
} as BoardPreview;
const developer = node({ word: "developer", answer: "à tirer", source: "acme/s", version: "abc1234", needed_by: ["board.recruits"], grants } as Partial<BoardDependency>);
const tree = [
  ...screen.dependencies, developer,
  node({ kind: "skill", word: "manage-card", answer: "à tirer", source: "acme/s", version: "abc1234", needed_by: ["agent:developer"] }),
  node({ kind: "skill", word: "tdd", answer: "inconnu", needed_by: ["agent:developer"], problem: "aucune source branchée n'offre le skill 'tdd'" }),
  node({ kind: "avatar", word: "vivaldi.png", answer: "à tirer", source: "acme/s", version: "abc1234", needed_by: ["agent:developer"] }),
];

const mounted = (more: Partial<BoardPreview> = {}) => mount(Screen, { open: true, screen: { ...screen, ...more }, error: "" });

test("each server is drawn as type/artifact : command with its folder, and none says so", async () => {
  const { findAll } = await mounted();
  const lines = findAll("[data-test=screen-server]");
  assert.equal(lines.length, 1);
  assert.match(lines[0]!.textContent!, /feature\/app : pnpm dev --port \{port\}[\s\S]*web/);
  const none = await mounted({ servers: [] });
  assert.equal(none.findAll("[data-test=screen-server]").length, 0);
  assert.match(none.find("[data-test=screen-grants]")!.textContent!, /Serveurs[\s\S]*aucun/);
});

test("each recipe is drawn with its command, folder, delay and who cites it, and a server of the former form stays under Serveurs", async () => {
  const { find, findAll } = await mounted();
  const lines = findAll("[data-test=screen-recipe]");
  assert.equal(lines.length, 1);
  assert.match(lines[0]!.textContent!, /apercu : node preview\.mjs --console-port \{port\}[\s\S]*core\/console[\s\S]*180[\s\S]*feature\/app, quick\/app/);
  assert.equal(findAll("[data-test=screen-server]").length, 1);
  assert.match(find("[data-test=screen-grants]")!.textContent!, /Recettes/);
  const none = await mounted({ recipes: [] });
  assert.equal(none.findAll("[data-test=screen-recipe]").length, 0);
});

test("the screen says the grammar read, each agent's answer and what the board grants, as written, before the file whole", async () => {
  const { find, findAll } = await mounted();
  const text = find("[data-test=board-screen]")!.textContent!;
  assert.match(text, /release[\s\S]*acme\/s[\s\S]*abc1234/);
  assert.match(text, /Release[\s\S]*todo, done[\s\S]*feature/);
  assert.deepEqual(findAll("[data-test=dependency]").map((n) => n.querySelector(".mono")!.textContent), ["ravel", "hr"]);
  assert.match(find("[data-test=dependency]")!.textContent!, /dans l'instance[\s\S]*board\.steward/);
  assert.match(find("[data-test=screen-grants]")!.textContent!, /unit : pytest -q[\s\S]*core[\s\S]*nightly[\s\S]*Audit/);
  assert.match(find("[data-test=screen-text]")!.textContent!, /name = "Release"/);
});

test("with nothing to pull, the button says Pull the board, is open and emits the pull", async () => {
  const { find, emitted } = await mounted();
  assert.equal(find("[data-test=screen-blocked]"), null);
  const submit = find("button[type=submit]") as HTMLButtonElement;
  assert.equal(submit.disabled, false);
  assert.match(submit.textContent!, /^\s*Tirer le board\s*$/);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.pull, [[{}]]);
  assert.equal(find("[data-test=screen-slots]"), null);
});

test("an agent to pull shows its grants whole, Bash in clear, its wrong command marked, and its source at its version", async () => {
  const { find, findAll } = await mounted({ dependencies: tree });
  const agent = findAll("[data-test=dependency]").find((n) => n.textContent!.includes("developer"))!;
  assert.match(agent.textContent!, /à tirer[\s\S]*acme\/s@abc1234/);
  assert.deepEqual([...agent.querySelectorAll("[data-test=dependency-tool]")].map((n) => n.textContent), ["Bash", "Read"]);
  assert.match(agent.querySelector("[data-test=dependency-grants]")!.textContent!, /WebFetch[\s\S]*repo:docs[\s\S]*debussy card show --id[\s\S]*opus · high/);
  const wrong = agent.querySelectorAll("[data-test=dependency-wrong]");
  assert.equal(wrong.length, 1);
  assert.match(wrong[0]!.textContent!, /debussy card frobnicate[\s\S]*n'est pas une commande/);
  assert.equal(find("[data-test=screen-blocked]"), null);
});

test("the skills and the avatar follow the agents; an unknown skill is shown, reported without blocking", async () => {
  const { findAll } = await mounted({ dependencies: tree });
  const kinds = findAll("[data-test=dependency]").map((n) => n.getAttribute("data-kind"));
  assert.deepEqual(kinds, ["agent", "agent", "agent", "skill", "skill", "avatar"]);
  const tdd = findAll("[data-test=dependency]").find((n) => n.textContent!.includes("tdd"))!;
  assert.match(tdd.textContent!, /inconnu[\s\S]*agent:developer[\s\S]*aucune source branchée[\s\S]*signalé, ne bloque pas/);
});

test("the button pulls the board and its dependencies in one gesture: open with an agent to pull and an unknown skill, closed by an unknown agent", async () => {
  const { find, set } = await mounted({ dependencies: tree });
  const submit = () => find("button[type=submit]") as HTMLButtonElement;
  assert.equal(submit().disabled, false);
  assert.match(submit().textContent!, /Tirer le board et ses 3 dépendances/);
  assert.equal(find("[data-test=screen-agents-link]"), null);
  assert.equal(find("[data-test=screen-blocked]"), null);
  await set({ screen: { ...screen, dependencies: [...screen.dependencies, tree[3]!, tree[4]!] } });  // a skill to pull, an unknown one
  assert.equal(submit().disabled, false);
  assert.match(submit().textContent!, /^\s*Tirer le board et sa dépendance\s*$/);
  await set({ screen: { ...screen, dependencies: [...tree, node({ word: "ghost", answer: "inconnu", problem: "aucune source branchée n'offre l'agent 'ghost'" })] } });
  assert.equal(submit().disabled, true);
  assert.match(find("[data-test=screen-blocked]")!.textContent!, /ghost/);
});

test("a field per repository slot, labelled by its role or its id, required: the button stays closed while one is empty or wrong", async () => {
  const slots = [{ id: "produit", role: "le dépôt du produit", default: true }, { id: "docs", role: "", default: false }];
  const { find, findAll, emitted } = await mounted({ slots });
  const fields = findAll("[data-test=screen-slot]");
  assert.equal(fields.length, 2);
  assert.deepEqual(fields.map((f) => f.getAttribute("data-label")), ["le dépôt du produit", "docs"]);
  const submit = () => find("button[type=submit]") as HTMLButtonElement;
  const type = async (i: number, value: string) => {
    const input = fields[i]!.querySelector("input")!;
    input.value = value;
    input.dispatchEvent(new Event("input"));
    await new Promise((r) => setTimeout(r));
  };
  assert.equal(submit().disabled, true);
  await type(0, "acme");
  await type(1, "acme/docs");
  assert.equal(submit().disabled, true);
  await type(0, "acme/app");
  assert.equal(submit().disabled, false);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.pull, [[{ produit: "acme/app", docs: "acme/docs" }]]);
});
