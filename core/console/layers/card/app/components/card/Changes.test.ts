import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { CHANGES } from "../../../test/fixtures.ts";
import Changes from "./Changes.vue";

test("the files are stacked on the left, the diff of the open one is on the right with no unfolding, and no session or run is named", async () => {
  const { findAll, find } = await mount(Changes, { files: CHANGES });
  const files = findAll("[data-test=card-change]");
  assert.equal(files.length, 2);
  assert.match(files[0]!.textContent!, /tri\.py.*core.*\+1.*−1/);
  assert.match(files[1]!.textContent!, /notes\.md.*\+2.*−0/);
  assert.doesNotMatch(find("[data-test=card-changes]")!.textContent!, /run \d|card-1|aide/);
  assert.equal(files[0]!.getAttribute("aria-current"), "true");   // the first by default
  assert.equal(files[1]!.getAttribute("aria-current"), null);
  assert.match(find("[data-test=card-diff]")!.textContent!, /core\/tri\.py/);
  assert.deepEqual([...findAll("pre.diff > span")].map((s) => s.getAttribute("data-kind")), ["hunk", "ctx", "del", "add"]);
});

test("each row draws its two numbers, left empty where the brick gave none, and a cut file says so", async () => {
  const { findAll, find } = await mount(Changes, { files: CHANGES });
  const numbers = [...findAll("pre.diff > span")].map((s) => [...s.querySelectorAll(".diff__n")].map((n) => n.textContent));
  assert.deepEqual(numbers, [["", ""], ["4", "4"], ["5", ""], ["", "5"]]);
  assert.equal(find("[data-test=card-diff-cut]"), null);
  const cut = await mount(Changes, { files: [{ ...CHANGES[0]!, truncated: true }] });
  assert.match(cut.find("[data-test=card-diff-cut]")!.textContent!, /tronqué/);
});

test("the chosen file is the one lit and the one whose diff is drawn; a click asks for another", async () => {
  const { findAll, find, emitted } = await mount(Changes, { files: CHANGES, selected: CHANGES[1] });
  const files = findAll("[data-test=card-change]");
  assert.equal(files[1]!.getAttribute("aria-current"), "true");
  assert.match(find("[data-test=card-diff]")!.textContent!, /notes\.md/);
  assert.deepEqual([...findAll("pre.diff > span")].map((s) => s.getAttribute("data-kind")), ["hunk", "add", "add"]);
  (files[0] as HTMLButtonElement).click();
  assert.deepEqual(emitted.select, [["core/tri.py"]]);
});

test("nothing read, nothing changed and a failed read each say so", async () => {
  assert.match((await mount(Changes, { files: null })).find("[data-test=card-changes]")!.textContent!, /Le diff n'est pas lu/);
  assert.match((await mount(Changes, { files: null, busy: true })).find("[data-test=card-changes]")!.textContent!, /Lecture du diff/);
  assert.match((await mount(Changes, { files: [], branch: "card-42" })).find("[data-test=card-changes]")!.textContent!, /Aucun fichier modifié sur la branche/);
  assert.match((await mount(Changes, { files: [], branch: "" })).find("[data-test=card-changes]")!.textContent!, /Pas de branche : rien à relire\./);
  assert.match((await mount(Changes, { files: null, failure: "Carte introuvable" })).find("[data-test=card-changes]")!.textContent!, /Carte introuvable/);
});
