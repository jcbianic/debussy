import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { relationsFixture } from "../../../../../test/relations.ts";
import RelationsInstruments from "./RelationsInstruments.vue";

const { instruments, servers } = relationsFixture;
const click = (el: Element | null) => el!.dispatchEvent(new Event("click", { bubbles: true }));
const base = { name: "card-42", kind: "tools", read: instruments(), command: null, tool: null };

test("the tools are listed with their calls: the run, the argument, and a failed call marked", async () => {
  const { find, findAll } = await mount(RelationsInstruments, base);
  assert.equal(find("[data-test=instruments-head]")!.textContent, "Outils de card-42");
  assert.deepEqual(findAll("[data-test=instruments-tool]").map((e) => e.getAttribute("data-tool")), ["Bash", "Read"]);
  const bash = find("[data-test=instruments-tool][data-tool=Bash]")!;
  assert.equal(bash.querySelectorAll("[data-test=instruments-call]").length, 5);
  assert.match(bash.querySelector("[data-test=instruments-call]")!.textContent!, /run 1.*sed -n 1p a/);
  assert.equal(bash.querySelectorAll("[data-test=instruments-call][data-failed]").length, 1);
});

test("the commands of Bash are a filter: a click on one keeps its calls, a second click lets go", async () => {
  const { find, findAll, emitted, set } = await mount(RelationsInstruments, base);
  assert.deepEqual(findAll("[data-test=instruments-command]").map((b) => b.textContent), ["sed ×3", "grep ×2"]);
  click(find("[data-test=instruments-command][data-command=sed]"));
  assert.deepEqual(emitted.command, [["sed"]]);
  await set({ command: "sed" });
  assert.equal(find("[data-test=instruments-command][data-command=sed]")!.getAttribute("aria-pressed"), "true");
  assert.equal(findAll("[data-test=instruments-tool][data-tool=Bash] [data-test=instruments-call]").length, 3);
  click(find("[data-test=instruments-command][data-command=sed]"));
  assert.deepEqual(emitted.command!.at(-1), [null]);
  assert.equal(find("[data-test=instruments-tool][data-tool=Read] [data-test=instruments-command]"), null, "only Bash has commands");
});

test("the tool chosen on the graph is the one that is open", async () => {
  const { find } = await mount(RelationsInstruments, { ...base, tool: "Read" });
  assert.equal(find("[data-test=instruments-tool][data-tool=Read]")!.hasAttribute("open"), true);
  assert.equal(find("[data-test=instruments-tool][data-tool=Bash]")!.hasAttribute("open"), false);
});

test("the skills are listed with their activations and when", async () => {
  const { find, findAll } = await mount(RelationsInstruments, { ...base, kind: "skills" });
  assert.equal(find("[data-test=instruments-head]")!.textContent, "Skills de card-42");
  assert.equal(findAll("[data-test=instruments-skill]").length, 1);
  assert.match(find("[data-test=instruments-skill]")!.textContent!, /tdd.*2 activations/);
});

test("the states: being read, unreadable, no tool called, no skill activated", async () => {
  const text = async (o: object) => (await mount(RelationsInstruments, { ...base, ...o })).find("[data-test=instruments-empty]")?.textContent;
  assert.equal(await text({ read: undefined }), "Les outils se lisent…");
  assert.equal(await text({ read: instruments({ readable: false, tools: [] }) }), "outils illisibles");
  assert.equal(await text({ read: instruments({ tools: [] }) }), "aucun outil appelé");
  assert.equal(await text({ read: instruments({ skills: [] }), kind: "skills" }), "aucun skill activé par card-42");
  assert.equal(await text({}), undefined);
  assert.equal(await text({ read: instruments({ readable: false }) }), undefined, "what was read is listed all the same");
});

test("the MCP panel lists the servers, then their tools, then the calls: the run, the argument, a failed call marked", async () => {
  const { find, findAll } = await mount(RelationsInstruments, { ...base, kind: "mcp", read: servers() });
  assert.equal(find("[data-test=instruments-head]")!.textContent, "MCP de card-42");
  assert.deepEqual(findAll("[data-test=instruments-server]").map((e) => e.getAttribute("data-server")), ["github", "sentry", "linear"]);
  const github = find("[data-test=instruments-server][data-server=github]")!;
  assert.deepEqual([...github.querySelectorAll("[data-test=instruments-mcp-tool]")].map((e) => e.getAttribute("data-tool")), ["get_pull_request", "create_pull_request"]);
  assert.equal(github.querySelectorAll("[data-test=instruments-call]").length, 5);
  assert.match(github.querySelector("[data-test=instruments-call]")!.textContent!, /run 1.*#1/);
});

test("in the MCP panel a server never called is grey and says so, a failing one has the bad tone, and its failed calls are marked", async () => {
  const { find } = await mount(RelationsInstruments, { ...base, kind: "mcp", read: servers() });
  const linear = find("[data-test=instruments-server][data-server=linear]")!;
  assert.equal(linear.getAttribute("data-tone"), "unused");
  assert.match(linear.textContent!, /non utilisé/);
  const sentry = find("[data-test=instruments-server][data-server=sentry]")!;
  assert.equal(sentry.getAttribute("data-tone"), "bad");
  assert.match(sentry.textContent!, /en échec/);
  assert.equal(sentry.querySelectorAll("[data-test=instruments-call][data-failed]").length, 2);
  assert.equal(find("[data-test=instruments-server][data-server=github]")!.getAttribute("data-tone"), null);
});

test("the MCP panel's states: being read, no MCP configured, no call, unreadable; and the replay's caveat", async () => {
  const text = async (o: object) => (await mount(RelationsInstruments, { ...base, kind: "mcp", ...o })).find("[data-test=instruments-empty]")?.textContent;
  assert.equal(await text({ read: undefined }), "Les MCP se lisent…");
  assert.equal(await text({ read: instruments({ mcp: "none" }) }), "aucun MCP configuré");
  assert.equal(await text({ read: instruments({ mcp: "unused" }) }), "aucun appel");
  assert.equal(await text({ read: instruments({ mcp: "unreadable" }) }), "MCP illisibles");
  assert.equal(await text({ read: servers() }), undefined);
  const final = await mount(RelationsInstruments, { ...base, kind: "mcp", read: servers({ mcp_timed: false }), replay: true });
  assert.match(final.find("[data-test=instruments-head]")!.nextElementSibling!.textContent!, /MCP : total final/);
});

test("a steward's shared runs are told in the foot of the panel, « + n runs sur le board », and its servers are said of the board", async () => {
  const foot = async (o: object) => (await mount(RelationsInstruments, { ...base, ...o })).find("[data-test=instruments-board]")?.textContent;
  assert.equal(await foot({ read: instruments({ board_runs: 2 }) }), "+ 2 runs sur le board");
  assert.equal(await foot({ read: instruments({ board_runs: 1 }), kind: "skills" }), "+ 1 run sur le board");
  assert.equal(await foot({ read: instruments() }), undefined);
  assert.equal(await foot({ read: undefined }), undefined);
  const { find } = await mount(RelationsInstruments, { ...base, kind: "mcp", read: servers({ servers_of_board: true }) });
  assert.match(find("[data-test=instruments-head]")!.nextElementSibling!.textContent!, /sur le board/);
  assert.doesNotMatch(find("[data-test=instruments-server][data-server=sentry]")!.textContent!, /en échec/);
  assert.equal(find("[data-test=instruments-server][data-server=sentry]")!.getAttribute("data-tone"), null);
});
