import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Journal from "./Journal.vue";

const line = (id: number, kind: string, text: string) => ({ id, at: "2026-11-10T09:30:00Z", actor: "director", actor_name: "director", kind, text });

test("the journal lists its lines in order, each signed and told in words", async () => {
  const { findAll } = await mount(Journal, { journal: [line(1, "opened", "La 1.8.0"), line(2, "merge", "la carte 4")] });
  const lines = findAll("[data-test=lane-line]");
  assert.deepEqual(lines.map((li) => li.getAttribute("data-kind")), ["opened", "merge"]);
  assert.equal(lines[0]!.querySelector("time")!.textContent, "10/11 09:30");
  assert.equal(lines[0]!.querySelector("p")!.textContent, "director a ouvert la lane « La 1.8.0 »");
  assert.equal(lines[1]!.querySelector("p")!.textContent, "director merge : la carte 4");
});

test("a journal without a line says so", async () => {
  const { find } = await mount(Journal, { journal: [] });
  assert.equal(find("[data-test=lane-line]"), null);
  assert.match(find("[data-test=lane-journal]")!.textContent!, /Rien n'est encore arrivé à la lane\./);
});
