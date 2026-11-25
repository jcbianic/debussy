import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardDependency } from "../../utils/boardLibrary.ts";
import Dependencies from "./Dependencies.vue";

const node = (more: Partial<BoardDependency>) => ({ kind: "agent", word: "ravel", answer: "instance", source: "", version: "", needed_by: ["board.steward"], problem: "", grants: null, ...more }) as BoardDependency;

test("each kind is a group that counts its nodes; a kind with none is not drawn", async () => {
  const { findAll, find } = await mount(Dependencies, { nodes: [node({}), node({ word: "hr", answer: "générique" }), node({ kind: "skill", word: "planning", answer: "instance", needed_by: ["artifact:plan"] })] });
  assert.deepEqual(findAll(".board-tree__kind").map((k) => k.textContent), ["Agents (2)", "Skills (1)"]);
  assert.match(find("[data-kind=skill]")!.textContent!, /planning[\s\S]*dans l'instance[\s\S]*artifact:plan/);
  assert.equal(find("[data-test=dependency-grants]"), null);
});

test("an unknown agent says why, and is not said to be harmless", async () => {
  const { find } = await mount(Dependencies, { nodes: [node({ word: "nv44jn", answer: "inconnu", needed_by: ["board.recruits"], problem: "aucune source branchée n'offre l'agent 'nv44jn'" })] });
  const text = find("[data-test=dependency]")!.textContent!;
  assert.match(text, /nv44jn[\s\S]*inconnu[\s\S]*board\.recruits[\s\S]*aucune source branchée/);
  assert.doesNotMatch(text, /ne bloque pas/);
});

test("a board that depends on nothing says so", async () => {
  const { find } = await mount(Dependencies, { nodes: [] });
  assert.match(find("[data-test=screen-dependencies]")!.textContent!, /aucun/);
});
