import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { CHANGES } from "../../../test/fixtures.ts";
import Changes from "./Changes.vue";

test("each changed file says its name, its folder, its lines, its session and run, and unfolds into its tinted diff", async () => {
  const { findAll, find } = await mount(Changes, { files: CHANGES });
  const files = findAll("[data-test=card-change]");
  assert.equal(files.length, 2);
  assert.match(files[0]!.textContent!, /tri\.py\/w\/core\+1.*−1.*card-1 · run 1/);
  assert.match(files[1]!.textContent!, /notes\.md.*\+2.*−0.*aide · run 1/);
  assert.equal(find("pre.diff"), null);   // folded
  (files[0]!.querySelector("button.disclosure__head") as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r, 0));
  assert.deepEqual([...files[0]!.querySelectorAll("pre.diff span")].map((s) => s.getAttribute("data-kind")), ["hunk", "del", "add"]);
});

test("nothing read, nothing changed and a failed read each say so", async () => {
  assert.match((await mount(Changes, { files: null })).find("[data-test=card-changes]")!.textContent!, /Le diff n'est pas lu/);
  assert.match((await mount(Changes, { files: null, busy: true })).find("[data-test=card-changes]")!.textContent!, /Lecture du diff/);
  assert.match((await mount(Changes, { files: [] })).find("[data-test=card-changes]")!.textContent!, /Aucune session de la carte n'a encore modifié/);
  assert.match((await mount(Changes, { files: null, failure: "Carte introuvable" })).find("[data-test=card-changes]")!.textContent!, /Carte introuvable/);
});
