import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { DEMO, FRAMING, PR } from "../../../test/fixtures.ts";
import ArtifactPage from "./ArtifactPage.vue";

const of = (shelf: typeof FRAMING, n: number, more = {}) => {
  const version = shelf.versions.find((v) => v.n === n)!;
  return { shelf, version, latest: n === shelf.versions.at(-1)!.n, deposit: version.deposits[0], card: 1, texts: {}, ...more };
};

test("draws the text of a version: a markdown formatted unless its source is asked for", async () => {
  const { find, findAll } = await mount(ArtifactPage, of(FRAMING, 2, { texts: { 5: "# Cadrage v2" } }));
  assert.equal(find("[data-test=artifact-page] .md h3")!.textContent, "Cadrage v2");
  assert.ok(find("[data-test=artifact-older]") === null);
  (findAll(".segmented button").find((b) => b.textContent === "Source") as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r, 0));
  assert.match(find("pre.card-doc")!.textContent!, /# Cadrage v2/);
});

test("an older version says so, with the decision that closed it", async () => {
  const { find } = await mount(ArtifactPage, of(FRAMING, 1, { texts: { 3: "- un" } }));
  assert.match(find("[data-test=artifact-older]")!.textContent!, /ancienne version/);
  assert.match(find("[data-test=artifact-decision]")!.textContent!, /Verdict de cadrage : Réviser/);
});

test("a link has no page, and a version that does not exist says so", async () => {
  const link = await mount(ArtifactPage, of(PR, 1));
  assert.match(link.find("[data-test=artifact-nolink]")!.textContent!, /lien n'a pas de page/);
  const none = await mount(ArtifactPage, { shelf: FRAMING, latest: false, card: 1, texts: {} });
  assert.match(none.find("[data-test=artifact-missing]")!.textContent!, /Cette version n'existe pas/);
});

test("a version of several files offers each, and tells which is shown", async () => {
  const { findAll, emitted } = await mount(ArtifactPage, of(DEMO, 1));
  assert.equal(findAll("img").length, 1);
  const files = findAll("[data-test=artifact-files] button");
  assert.deepEqual(files.map((b) => b.textContent), ["avant.png", "apres.png"]);
  (files[1] as HTMLButtonElement).click();
  assert.deepEqual(emitted.file, [[9]]);
});

test("a pruned file is named and nothing leads to it", async () => {
  const pruned = { ...FRAMING.versions[0]!.deposits[0]!, pruned: true };
  const shelf = { ...FRAMING, versions: [{ ...FRAMING.versions[0]!, deposits: [pruned] }, FRAMING.versions[1]!] };
  const { find } = await mount(ArtifactPage, of(shelf, 1, { deposit: pruned }));
  assert.match(find("[data-test=artifact-pruned]")!.textContent!, /cadrage\.md · fichier retiré/);
});
