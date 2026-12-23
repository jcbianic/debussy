import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { postSaid } from "../../../../../app/utils/post.ts";
import { inLanguage, tongueOf } from "../../../../../test/i18n.ts";
import { mount } from "../../../../../test/mount.ts";
import type { AgentPost, AgentView } from "../../utils/assignments.ts";
import type { AgentSettings } from "../../utils/agentSettings.ts";
import Rail from "./Rail.vue";

const agent = (o: Partial<AgentView>): AgentView =>
  ({
    id: "lead", declared_by: ["core", "instance"], name: "Ravel", face: "imagery/ravel.png", personality: "Précis, sobre.", instructions: "",
    model: "opus", effort: "high", skills: ["tdd", "pr"], allowed_tools: [], disallowed_tools: ["WebFetch"], error: "", assignments: 2, cost_usd: 0.5,
    department: "", shown: "Ravel", ...o,
  }) as AgentView;

const settings: AgentSettings = { model: "opus", model_from: "agent", effort: "high", effort_from: "agent" };

test("its persona shows its face, its name and its personality; its permissions, who declares it, its skills and its tools", async () => {
  const { find } = await mount(Rail, { settings, agent: agent({}), face: "/api/agents/lead/face", posts: [] });
  assert.equal(find("[data-test=agent-face]")!.getAttribute("src"), "/api/agents/lead/face");
  assert.equal(find("[data-test=agent-face]")!.getAttribute("alt"), "Ravel");
  assert.match(find("[data-test=agent-persona]")!.textContent!, /Ravel[\s\S]*Précis, sobre\./);
  const facts = find("[data-test=agent-permissions]")!.textContent!;
  assert.match(facts, /le core \+ l'instance[\s\S]*tdd, pr[\s\S]*tous[\s\S]*WebFetch/);
  assert.doesNotMatch(facts, /opus|high|Modèle|Effort/);
  assert.match(find("[data-test=agent-settings]")!.textContent!, /Claude Code/);
  assert.match(find("[data-test=agent-rail-settings]")!.textContent!, /Réglages\s*opus · high/);
});

test("a click in the settings fold is the rail's to say: it emits the change, and the write's state reaches the fold", async () => {
  const { find, emitted, set } = await mount(Rail, { settings, agent: agent({}), face: null, posts: [] });
  [...find("[data-test=agent-model]")!.querySelectorAll("button")][3]!.click();
  assert.deepEqual(emitted.edit, [[{ model: "sonnet" }]]);
  await set({ settingsFailure: "éditez-le à la main" });
  assert.match(find("[data-test=agent-settings-failure]")!.textContent!, /éditez-le à la main/);
});

test("a skill the instance does not hold is marked in the permissions' facts", async () => {
  const { find } = await mount(Rail, { settings, agent: agent({ skills_missing: ["pr"] }), face: null, posts: [] });
  assert.match(find("[data-test=agent-permissions]")!.textContent!, /tdd, pr \(absent du catalogue : ses sessions ne l'ont pas\)/);
});

test("an agent without a persona or a face says so, and its tools when it restricts them", async () => {
  const { find } = await mount(Rail, { settings, agent: agent({ name: "", shown: "lead", face: "", personality: "", declared_by: [], allowed_tools: ["Read"], disallowed_tools: [] }), face: null, posts: [] });
  assert.equal(find("img[data-test=agent-face]"), null);
  assert.equal(find("[data-test=agent-face]")!.textContent, "L");
  assert.match(find("[data-test=agent-persona]")!.textContent!, /Aucun persona/);
  assert.match(find("[data-test=agent-permissions]")!.textContent!, /personne[\s\S]*Read[\s\S]*aucun/);
});

test("its connectors: the account's when it names none, none when it names none at all, else the servers it names and why they are not defined", async () => {
  const facts = async (o: Partial<AgentView>) => (await mount(Rail, { settings, agent: agent(o), face: null, posts: [] })).find("[data-test=agent-permissions]")!.textContent!;
  assert.match(await facts({ mcp: null }), /Connecteurs[\s\S]*ceux du compte/);
  assert.match(await facts({ mcp: [] }), /Connecteurs[\s\S]*aucun/);
  assert.match(await facts({ mcp: ["github", "notes"] }), /Connecteurs[\s\S]*github, notes/);
  assert.match(await facts({ mcp: ["github"], mcp_problem: "mcp.toml : boom" }), /github[\s\S]*mcp\.toml : boom/);
});

test("its hooks: none when it names none, else their names, why a launch is refused, and that its harness holds none", async () => {
  const facts = async (o: Partial<AgentView>) => (await mount(Rail, { settings, agent: agent(o), face: null, posts: [] })).find("[data-test=agent-permissions]")!.textContent!;
  assert.doesNotMatch(await facts({ hooks: [] }), /Hooks/);
  assert.match(await facts({ hooks: [{ name: "lint", event: "PreToolUse", matcher: "", command: "x" }] }), /Hooks[\s\S]*lint/);
  assert.match(await facts({ hooks: [{ name: "lint", event: "", matcher: "", command: "" }], hooks_problem: "hooks.toml : lint n'est pas défini" }), /lint[\s\S]*refusé[\s\S]*hooks\.toml : lint n'est pas défini/);
  assert.match(await facts({ hooks: [{ name: "lint", event: "PreToolUse", matcher: "", command: "x" }], hooks_unheld: true }), /lint[\s\S]*hooks non tenus/);
});

test("the posts it holds, each where it is, without a post, none", async () => {
  const post: AgentPost = { agent: "lead", on_duty: false, scope: "ticket:7", scope_name: "Le ticket 7", post: "Handler des tickets", function: "handler", requests: "" };
  const { find } = await mount(Rail, { settings, agent: agent({}), face: null, posts: [post] });
  assert.match(find("[data-test=agent-posts]")!.textContent!, /Handler des tickets[\s\S]*Le ticket 7/);
  assert.doesNotMatch(find("[data-test=agent-posts]")!.textContent!, /handler/);
  const idle = await mount(Rail, { settings, agent: agent({}), face: null, posts: [] });
  assert.match(idle.find("[data-test=agent-posts]")!.textContent!, /Aucun poste : il ne reçoit que des délégations/);
});

test("its department sits with its persona and leads to the departments; without one, nothing is said", async () => {
  const { find } = await mount(Rail, { settings, agent: agent({ department: "Tech" }), face: null, posts: [] });
  assert.match(find("[data-test=agent-persona] [data-test=agent-department]")!.textContent!, /Département · Tech/);
  assert.equal(find("[data-test=agent-department] a")!.getAttribute("href"), "/agents?view=departments");
  assert.equal(find("[data-test=agent-line]"), null);
  const none = await mount(Rail, { settings, agent: agent({}), face: null, posts: [] });
  assert.equal(none.find("[data-test=agent-department]"), null);
});

test("a post that holds requests leads to them", async () => {
  const post: AgentPost = { agent: "lead", on_duty: false, scope: "flux:1", scope_name: "Flux", post: "Steward", function: "steward", requests: "poste-master-flux" };
  const { find, findAll } = await mount(Rail, { settings, agent: agent({}), face: null, posts: [post, { ...post, post: "Task Steward", requests: "" }] });
  assert.deepEqual(findAll("[data-test=agent-post-requests]").map((a) => a.getAttribute("href")!.endsWith("/poste-master-flux")), [true]);
  assert.match(find("[data-test=agent-post-requests]")!.textContent!, /Requêtes · Steward, Flux/);
});

test("its rail does not repeat its id, which the page's header copies", async () => {
  const { find } = await mount(Rail, { settings, agent: agent({ id: "k7m2qx" }), face: null, posts: [] });
  assert.equal(find("[data-test=agent-id]"), null);
  assert.equal(find("[data-test=copy-id]"), null);
});

test("a post with no label of its own is said by its function, in the reader's language", async () => {
  const post: AgentPost = { agent: "lead", on_duty: false, scope: "instance", scope_name: "Démo", post: "", function: "instance-steward", requests: "poste-master" };
  const said = async () => (await mount(Rail, { settings, agent: agent({}), face: null, posts: [post] })).find("[data-test=agent-posts]")!.textContent!;
  assert.match(await said(), new RegExp(`${postSaid(post, tongueOf("fr"))}[\\s\\S]*Démo`));
  await inLanguage("en", async () => assert.match(await said(), new RegExp(postSaid(post, tongueOf("en")))));
  assert.doesNotMatch(await said(), /instance-steward/);
});

test("an agent that has a short title shows it in its persona; without one, nothing is made up", async () => {
  const { find } = await mount(Rail, { settings, agent: agent({ title: "Designer UX/UI" }), face: null, posts: [] });
  assert.equal(find("[data-test=agent-title]")!.textContent!.trim(), "Designer UX/UI");
  const bare = await mount(Rail, { settings, agent: agent({ title: "" }), face: null, posts: [] });
  assert.equal(bare.find("[data-test=agent-title]"), null);
});

test("a role and its description are shown whole; without a role the rail offers « Ajouter un rôle » and nothing else is added", async () => {
  const { find } = await mount(Rail, { settings, agent: agent({ title: "Product Owner", description: "Tient le backlog.\nTranche." }), face: null, posts: [] });
  assert.equal(find("[data-test=agent-description]")!.textContent, "Tient le backlog.\nTranche.");
  assert.equal(find("[data-test=agent-role-add]"), null);
  const bare = await mount(Rail, { settings, agent: agent({ title: "", description: "" }), face: null, posts: [] });
  assert.equal(bare.find("[data-test=agent-description]"), null);
  assert.match(bare.find("[data-test=agent-role-add]")!.textContent!, /Ajouter un rôle/);
});

test("the role is edited in place: 60 and 280 characters at most, the draft starts from the file, save emits both, cancel closes", async () => {
  const { find, emitted } = await mount(Rail, { settings, agent: agent({ title: "Designer", description: "Dessine." }), face: null, posts: [] });
  (find("[data-test=agent-role-edit-open]") as HTMLButtonElement).click();
  await nextTick();
  const title = find("[data-test=agent-role-title]") as HTMLInputElement;
  const description = find("[data-test=agent-role-description]") as HTMLTextAreaElement;
  assert.equal(title.maxLength, 60);
  assert.equal(description.maxLength, 280);
  assert.equal(description.hasAttribute("data-editor"), true);
  assert.equal(title.value, "Designer");
  assert.equal(description.value, "Dessine.");
  title.value = "Product Owner";
  title.dispatchEvent(new Event("input"));
  description.value = "";
  description.dispatchEvent(new Event("input"));
  await nextTick();
  find("[data-test=agent-role-edit]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.save, [["Product Owner", ""]]);
  (find("[data-test=agent-role-cancel]") as HTMLButtonElement).click();
  await nextTick();
  assert.equal(find("[data-test=agent-role-edit]"), null);
});

test("an agent without a role is given one from « Ajouter un rôle »; the refusal of the domain is shown as it came", async () => {
  const { find } = await mount(Rail, { settings, agent: agent({ title: "", description: "" }), face: null, posts: [], error: "persona.title : 60 caractères au plus" });
  (find("[data-test=agent-role-add]") as HTMLButtonElement).click();
  await nextTick();
  assert.equal((find("[data-test=agent-role-title]") as HTMLInputElement).value, "");
  assert.equal(find("[data-test=agent-role-error]")!.textContent!.trim(), "persona.title : 60 caractères au plus");
});

test("with the instance's personas, the persona fold offers to change it: the choice opens, casting is emitted, and the form opens to create", async () => {
  const personas = [{ word: "clara", name: "Clara", face: "", personality: "", agent: "", agent_name: "" }];
  const { find, emitted } = await mount(Rail, { settings, agent: agent({ persona: "" }), face: null, posts: [], personas, faces: [] });
  assert.equal(find("[data-test=persona-pick]"), null);
  (find("[data-test=persona-change]") as HTMLElement).click();
  await nextTick();
  (find("[data-test=persona-clara] [data-test=persona-choose]") as HTMLElement).click();
  assert.deepEqual(emitted.cast, [["clara"]]);
  (find("[data-test=persona-create]") as HTMLElement).click();
  await nextTick();
  assert.ok(find("[data-test=persona-form]"));
});

test("without the personas read, the persona fold offers no change", async () => {
  const { find } = await mount(Rail, { settings, agent: agent({}), face: null, posts: [] });
  assert.equal(find("[data-test=persona-change]"), null);
});
