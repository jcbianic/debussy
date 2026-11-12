import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentView } from "../../utils/assignments.ts";
import Roster from "./Roster.vue";

const role = (o: Partial<AgentView>): AgentView =>
  ({
    id: "lead", declared_by: ["core"], name: "", face: "", personality: "", instructions: "", model: "", effort: "", skills: [],
    allowed_tools: [], disallowed_tools: [], function: "", function_name: "", error: "", assignments: 0, cost_usd: 0, ...o,
  }) as AgentView;

test("each role shows what it is, who declares it, its model and effort, its persona, its assignments and what they cost", async () => {
  const agents = [
    role({ id: "lead", declared_by: ["core", "instance"], instructions: "\nTu mènes le ticket.\nLa suite.", model: "opus", effort: "high", name: "Ravel", assignments: 3, cost_usd: 1.5 }),
    role({ id: "scribe", declared_by: ["instance"] }),
  ];
  const { findAll } = await mount(Roster, { agents });
  const [lead, scribe] = findAll("[data-test=agent-row]");
  assert.match(lead!.textContent!, /lead[\s\S]*Tu mènes le ticket\.[\s\S]*le core \+ l'instance[\s\S]*opus[\s\S]*effort high[\s\S]*Ravel[\s\S]*3[\s\S]*\$1\.50/);
  assert.doesNotMatch(lead!.textContent!, /La suite/);   // the first line only
  assert.equal(lead!.querySelector("a")!.getAttribute("href"), "/organisation/lead");   // its id leads to its page
  assert.match(scribe!.textContent!, /scribe[\s\S]*l'instance[\s\S]*—[\s\S]*—[\s\S]*0[\s\S]*\$0\.00/);
});

test("a role file that does not read says why, and a role nobody declares is said so", async () => {
  const { findAll } = await mount(Roster, { agents: [role({ id: "lead", error: "agents/lead.toml.modele : clé inconnue" }), role({ id: "x", declared_by: [] })] });
  const [lead, x] = findAll("[data-test=agent-row]");
  assert.match(lead!.querySelector("[data-test=agent-error]")!.textContent!, /clé inconnue/);
  assert.match(x!.textContent!, /personne/);
  assert.equal(x!.querySelector("[data-test=agent-error]"), null);
});

test("the list has a Fonction column, its label when the agent has one and « — » when not", async () => {
  const { find, findAll } = await mount(Roster, { agents: [role({ id: "lead", function: "orchestrator", function_name: "Orchestrateur" }), role({ id: "scribe" })] });
  assert.match(find("[data-test=agents]")!.textContent!, /Fonction/);
  const [lead, scribe] = findAll("[data-test=agent-row]");
  assert.match(lead!.textContent!, /Orchestrateur/);
  assert.equal(scribe!.querySelector("[data-test=agent-function]")!.textContent, "—");
});

test("the Fonction column follows Agent, before who declares it, and the first line of the instructions is cut with its whole on hover", async () => {
  const line = "Tu mènes le ticket, tu veilles sur lui tout entier et tu rends compte au Directeur de tout ce qui le retient.";
  const { find } = await mount(Roster, { agents: [role({ id: "lead", instructions: line, function: "orchestrator", function_name: "Orchestrateur" })] });
  const heads = [...find("[data-test=agents]")!.querySelectorAll("th")].map((h) => h.textContent!.trim());
  assert.deepEqual(heads.slice(0, 3), ["Agent", "Fonction", "Déclaré par"]);
  assert.equal(find(".agent-brief")!.getAttribute("title"), line);   // the cut itself is drawn by the stylesheet
});
