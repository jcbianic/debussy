import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentProposal } from "../../utils/assignments.ts";
import Proposals from "./Proposals.vue";

const proposal = (o: Partial<AgentProposal>): AgentProposal =>
  ({
    id: 1, assignment: "assignment:9", assignment_name: "hr-1", session: null, proposed_at: "2026-11-10T10:00:00Z", why: "Il oubliait les tests.",
    file: 'instructions = "Tu testes."\n', diff: ["--- agents/lead.toml", "+++ agents/lead.toml (proposé)", '-instructions = "Tu mènes."', '+instructions = "Tu testes."'],
    changes: ["instructions", "allowed_tools"], version: true, error: "", decision: "", decided_at: "", ...o,
  }) as AgentProposal;

test("each proposal says by which learning, what it changes of the agent's version, that it waits for the Director, why, and its diff", async () => {
  const { findAll } = await mount(Proposals, { proposals: [proposal({ id: 2 }), proposal({ version: false, changes: [], decision: "refused", error: "la proposition.function : une fonction parmi …" })] });
  const [first, second] = findAll("[data-test=agent-proposal]");
  assert.match(first!.textContent!, /Proposition 2[\s\S]*hr-1[\s\S]*Nouvelle version : instructions, outils permis[\s\S]*en attente du Directeur[\s\S]*Il oubliait les tests\./);
  assert.equal(first!.querySelectorAll("[data-kind]").length, 4);
  assert.match(second!.textContent!, /Même version[\s\S]*refusée[\s\S]*une fonction parmi/);
});
