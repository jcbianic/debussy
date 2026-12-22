import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { DEMO, FRAMING, PR, PR_URL } from "../../../test/fixtures.ts";
import Versions from "./Versions.vue";

test("a type draws its row of versions and one version only, the newest unless another is asked for, with no fold", async () => {
  const { find, findAll, set } = await mount(Versions, { shelf: FRAMING, card: 1, texts: { 5: "# Cadrage v2", 3: "- un" } });
  assert.deepEqual(findAll("[role=tab]").map((t) => [t.getAttribute("data-test"), t.getAttribute("aria-selected")]), [["card-version-tab-2", "true"], ["card-version-tab-1", "false"]]);
  assert.deepEqual(findAll("[data-test^=card-version-]").filter((e) => /^card-version-\d+$/.test(e.getAttribute("data-test")!)).map((e) => e.getAttribute("data-test")), ["card-version-2"]);
  assert.equal(find(".md h3")!.textContent, "Cadrage v2");
  assert.ok(find("details") === null);
  await set({ shown: 1 });
  assert.equal(find("[data-test=card-version-1] .md li")!.textContent, "un");
  assert.equal(find("[data-test=card-version-1] blockquote")!.textContent, "Garde le tri actuel.");
  assert.equal(findAll("[role=tab]")[1]!.getAttribute("aria-selected"), "true");
  await set({ shown: 9 });
  assert.ok(find("[data-test=card-version-2]"), "an unknown version shows the newest");
});

test("a chip asks the version to be shown", async () => {
  const { find, emitted } = await mount(Versions, { shelf: FRAMING, card: 1, texts: {} });
  (find("[data-test=card-version-tab-1]") as HTMLElement).click();
  assert.deepEqual(emitted.show, [[1]]);
});

test("one Formaté / Source, in the row, turns every markdown of the version to its source: the page holds which, and the row asks for it", async () => {
  const two = { ...FRAMING, versions: [{ ...FRAMING.versions[0]!, deposits: [...FRAMING.versions[0]!.deposits, { ...FRAMING.versions[0]!.deposits[0]!, id: 4, name: "notes.md" }] }, FRAMING.versions[1]!] };
  const { find, findAll, set, emitted } = await mount(Versions, { shelf: two, card: 1, texts: { 5: "# v2", 3: "# un", 4: "# deux" }, shown: 1 });
  assert.equal(findAll(".segmented").length, 1, "a single choice for the version");
  assert.ok(find(".card-version-aside .segmented"), "in the row's right group");
  assert.equal(findAll(".card-version-stage .md").length, 2);
  (findAll(".segmented button")[1] as HTMLElement).click();
  assert.deepEqual(emitted["update:view"], [["source"]]);
  await set({ view: "source" });
  assert.deepEqual(findAll(".card-version-stage pre").map((p) => p.textContent), ["# un", "# deux"], "both markdown files turn to source");
  assert.equal(findAll(".segmented button")[1]!.getAttribute("aria-pressed"), "true");
});

const REVISION = (added: number, removed: number) => ({ against: 1, added, removed, rows: [{ kind: "ctx", old: 1, new: 1, text: "# Cadrage" }, ...(removed ? [{ kind: "del", old: 2, new: null, text: "- un" }] : []), ...(added ? [{ kind: "add", old: null, new: 2, text: "- deux" }] : [])] });
const READ = (revision?: unknown) => ({ lines: ["# Cadrage", "- deux"], ...(revision ? { revision } : {}) });

test("415:C1 three views on v2 when v1 is to compare with, two on v1", async () => {
  const { findAll, set } = await mount(Versions, { shelf: FRAMING, card: 1, texts: {}, sources: { 5: READ(REVISION(1, 1)), 3: READ() } });
  assert.deepEqual(findAll(".segmented button").map((b) => b.textContent!.trim().split(/\s/)[0]), ["Formaté", "Source", "Changements"]);
  await set({ shown: 1 });
  assert.deepEqual(findAll(".segmented button").map((b) => b.textContent!.trim()), ["Formaté", "Source"]);
});

test("415:C3 the label says +n −m", async () => {
  const { findAll } = await mount(Versions, { shelf: FRAMING, card: 1, texts: {}, sources: { 5: READ(REVISION(1, 1)) } });
  assert.match(findAll(".segmented button")[2]!.textContent!, /Changements\s*\+1\s*−1/);
});

test("415:C4 no change says so, in the label and in the view", async () => {
  const { find, findAll, set } = await mount(Versions, { shelf: FRAMING, card: 1, texts: {}, sources: { 5: READ(REVISION(0, 0)) } });
  assert.match(findAll(".segmented button")[2]!.textContent!, /Changements\s*·?\s*aucun/);
  await set({ view: "changes" });
  assert.match(find("[data-test=source-nochange]")!.textContent!, /Aucun changement depuis v1/);
  (find("[data-test=source-nochange] button") as HTMLElement).click();
});

test("415:C7 the buffer loses nothing from one view to another", async () => {
  const feedback = [{ artifact: 5, line: 2, text: "À revoir.", type: "framing", version: 2 }];
  const { find, set } = await mount(Versions, { shelf: FRAMING, card: 1, texts: {}, review: { items: feedback, numbers: [1], focus: null, target: null, hover() {}, reveal() {} }, sources: { 5: READ(REVISION(1, 1)) } });
  for (const view of ["formatted", "source", "changes", "source"]) {
    await set({ view });
    assert.match(find("[data-test=source-waiting]")!.textContent!, /1 en attente/, view);
    assert.ok(find("[data-test=source-waiting]")!.closest(view === "formatted" ? ".source__margin-bar" : ".source__head"), view);
  }
});

test("a version with no markdown has no Formaté / Source", async () => {
  const { find } = await mount(Versions, { shelf: DEMO, card: 1, texts: {} });
  assert.ok(find(".segmented") === null);
  const txt = { ...FRAMING, versions: [{ ...FRAMING.versions[1]!, deposits: [{ ...FRAMING.versions[1]!.deposits[0]!, name: "notes.txt" }] }] };
  assert.ok((await mount(Versions, { shelf: txt, card: 1, texts: {} })).find(".segmented") === null);
});

test("627 the row says the decision or that one is awaited, the author is in ⓘ, and leads to the version's page, all in one group of the row", async () => {
  const { find } = await mount(Versions, { shelf: FRAMING, card: 1, board: "self", texts: {}, shown: 1 });
  const meta = find("[data-test=card-version-meta]")!;
  assert.ok(meta.closest(".card-version-line") && meta.closest("[data-test=card-version-row]") === null);
  assert.match(meta.textContent!, /Verdict de cadrage : Réviser/);
  assert.match(find("[data-test=artifact-info-panel]")!.textContent!, /card-1/);
  const row = meta.cloneNode(true) as Element;
  row.querySelector("[data-test=artifact-info-panel]")!.remove();
  assert.doesNotMatch(row.textContent!, /card-1|\d{1,2}:\d{2}|nov/, "no author and no date in the row");
  const open = find("[data-test=card-version-open-1]")!;
  assert.equal(open.getAttribute("href"), "/cards/1/artifacts/framing/1");
  assert.equal(open.getAttribute("aria-label"), "Ouvrir en pleine page");
  assert.equal(open.textContent!.trim(), "", "its icon alone");
  assert.ok(meta.contains(open));
  const awaiting = await mount(Versions, { shelf: DEMO, card: 1, texts: {} });
  assert.match(awaiting.find("[data-test=card-version-meta]")!.textContent!, /décision attendue/);
  for (const form of ["prototype", "questionnaire"] as const)
    assert.equal((await mount(Versions, { shelf: { ...FRAMING, form }, card: 1, texts: {}, shown: 2 })).find("[data-test=card-version-open-2]")!.getAttribute("href"), "/cards/1/artifacts/framing/2", form);
  const gone = { ...FRAMING, versions: [FRAMING.versions[0]!, { ...FRAMING.versions[1]!, deposits: [{ ...FRAMING.versions[1]!.deposits[0]!, pruned: true }] }] };
  assert.ok((await mount(Versions, { shelf: gone, card: 1, texts: {} })).find("[data-test=card-version-open-2]") === null, "every file pruned: no page");
});

test("with one version the row has one chip", async () => {
  const { findAll } = await mount(Versions, { shelf: DEMO, card: 1, texts: {} });
  assert.equal(findAll("[role=tab]").length, 1);
});

test("a type with nothing deposited says so", async () => {
  const { find } = await mount(Versions, { shelf: { ...DEMO, count: 0, versions: [] }, card: 1, texts: {} });
  assert.match(find("[data-test=card-versions]")!.textContent!, /Rien n'est encore déposé/);
  assert.ok(find("[role=tablist]") === null);
});

test("a link type is a flat list, the newest first, each link with its own state, no version header or chooser", async () => {
  const { find, findAll } = await mount(Versions, { shelf: PR, card: 1, texts: {}, links: { 14: { id: 14, kind: "pull", state: "open", title: "" }, 15: { id: 15, kind: "pull", state: "merged", title: "" } } });
  assert.deepEqual(findAll(".card-linkrow__title").map((t) => t.textContent), ["Le tableau, corrigé", "Le tableau"]);
  assert.deepEqual(findAll("[data-test=card-link-open]").map((a) => a.getAttribute("href")), [`${PR_URL}0`, PR_URL]);
  assert.deepEqual(findAll("[data-test=card-link-state]").map((s) => s.textContent), ["Fusionnée", "Ouverte"], "every link has its state");
  assert.doesNotMatch(find("[data-test=card-versions]")!.textContent!, /Version \d/);
  assert.ok(find("details") === null && find("[role=tablist]") === null && find("figure") === null && find("[data-test^=card-version-open]") === null);
});

test("a link address deposited again shows once, by its latest deposit", async () => {
  const dep = PR.versions[0]!.deposits[0]!;
  const again = { ...PR, versions: [{ ...PR.versions[0]!, deposits: [dep, { ...dep, id: 16, name: "Le tableau, v2" }] }] };
  const { findAll } = await mount(Versions, { shelf: again, card: 1, texts: {}, links: { 16: { id: 16, kind: "pull", state: "open", title: "" } } });
  assert.deepEqual(findAll(".card-linkrow__title").map((t) => t.textContent), ["Le tableau, v2"]);
  assert.deepEqual(findAll("[data-test=card-link-state]").map((s) => s.textContent), ["Ouverte"]);
});

test("an older version says « ancienne » in the row, and « Voir la dernière » shows the newest", async () => {
  const { find, emitted, set } = await mount(Versions, { shelf: FRAMING, card: 1, texts: {}, shown: 1 });
  const old = find("[data-test=artifact-older]")!;
  assert.match(old.textContent!, /ancienne/);
  assert.ok(old.closest(".card-version-line") && find("[data-test=card-version-row]")!.contains(old) === false, "in the row, beside the chips");
  assert.ok(find(".notice") === null, "no full-width notice");
  (find("[data-test=artifact-latest]") as HTMLElement).click();
  assert.deepEqual(emitted.show, [[2]]);
  await set({ shown: 2 });
  assert.ok(find("[data-test=artifact-older]") === null, "no warning on the newest");
});

test("a version that arrives is told new and the warning appears, with the version shown and its prototype frame untouched", async () => {
  const dep = { ...DEMO.versions[0]!.deposits[0]!, id: 21, name: "variantes.html" };
  const v1 = { ...DEMO.versions[0]!, n: 1, deposits: [dep] };
  const proto = { ...DEMO, type: "maquette", form: "prototype" as const, versions: [v1] };
  const { find, findAll, set } = await mount(Versions, { shelf: proto, card: 1, texts: {}, shown: 1, fresh: [] });
  const frame = find("iframe");
  assert.ok(frame && find("[data-test=artifact-older]") === null);
  await set({ shelf: { ...proto, versions: [v1, { ...v1, n: 2, deposits: [{ ...dep, id: 22 }] }] }, fresh: [2] });
  assert.equal(find("iframe"), frame, "the same node: the prototype does not reload");
  assert.match(findAll("[role=tab]")[0]!.textContent!, /nouvelle/);
  assert.ok(find("[data-test=artifact-older]"));
});

test("415:C10 the chips count the review's items by version, of this type", async () => {
  const feedback = [{ artifact: 5, line: 2, text: "a", type: "framing", version: 2 }, { artifact: 4, text: "b", type: "framing", version: 1 }, { artifact: 4, line: 1, text: "c", type: "framing", version: 1 }, { artifact: 9, text: "d", type: "plan", version: 2 }];
  const { find } = await mount(Versions, { shelf: FRAMING, card: 1, texts: {}, review: { items: feedback, numbers: [1, 2, 3, 4], focus: null, target: null, hover() {}, reveal() {} } });
  assert.equal(find("[data-test=card-version-tab-2] .card-version-chip__pending")!.textContent, "1");
  assert.equal(find("[data-test=card-version-tab-1] .card-version-chip__pending")!.textContent, "2");
});
