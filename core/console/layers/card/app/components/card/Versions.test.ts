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

test("another version starts afresh: the source asked for a markdown is not kept", async () => {
  const { find, findAll, set } = await mount(Versions, { shelf: FRAMING, card: 1, texts: { 5: "# v2", 3: "# v1" } });
  (findAll(".segmented button")[1] as HTMLElement).click();
  await new Promise((r) => setTimeout(r, 0));
  assert.ok(find("pre"));
  await set({ shown: 1 });
  assert.ok(find("pre") === null);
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

test("a link type keeps its stack: each deposit as a row with its state, opened in another tab, counting links, not files", async () => {
  const { find, findAll } = await mount(Versions, { shelf: PR, card: 1, texts: {}, links: { 15: { id: 15, pull: true, state: "merged", title: "" } } });
  assert.match(find("[data-test=card-version-1] summary")!.textContent!, /2 liens/);
  assert.deepEqual(findAll(".card-linkrow__title").map((t) => t.textContent), ["Le tableau", "Le tableau, corrigé"]);
  assert.deepEqual(findAll("[data-test=card-link-open]").map((a) => a.getAttribute("href")), [PR_URL, `${PR_URL}0`]);
  assert.deepEqual(findAll("[data-test=card-link-state]").map((s) => s.textContent), ["Fusionnée"], "only the link read has a state");
  assert.ok(find("figure") === null);
  assert.ok(find("[role=tablist]") === null);
  assert.ok(find("[data-test^=card-version-open]") === null);
});

test("an older version warns that a newer one was deposited, and « Voir la dernière » asks for the newest", async () => {
  const { find, emitted, set } = await mount(Versions, { shelf: FRAMING, card: 1, texts: {}, shown: 1 });
  assert.match(find("[data-test=card-version-old]")!.textContent!, /Ancienne version : une plus récente a été déposée/);
  (find("[data-test=card-version-latest]") as HTMLElement).click();
  assert.deepEqual(emitted.show, [[2]]);
  await set({ shown: 2 });
  assert.ok(find("[data-test=card-version-old]") === null, "no warning on the newest");
});

test("a version that arrives is told new and the warning appears, with the version shown and its prototype frame untouched", async () => {
  const dep = { ...DEMO.versions[0]!.deposits[0]!, id: 21, name: "variantes.html" };
  const v1 = { ...DEMO.versions[0]!, n: 1, deposits: [dep] };
  const proto = { ...DEMO, type: "maquette", form: "prototype" as const, versions: [v1] };
  const { find, findAll, set } = await mount(Versions, { shelf: proto, card: 1, texts: {}, shown: 1, fresh: [] });
  const frame = find("iframe");
  assert.ok(frame && find("[data-test=card-version-old]") === null);
  await set({ shelf: { ...proto, versions: [v1, { ...v1, n: 2, deposits: [{ ...dep, id: 22 }] }] }, fresh: [2] });
  assert.equal(find("iframe"), frame, "the same node: the prototype does not reload");
  assert.match(findAll("[role=tab]")[0]!.textContent!, /nouvelle/);
  assert.ok(find("[data-test=card-version-old]"));
});
