import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { FRAMING, SERVER } from "../../../test/fixtures.ts";
import VersionTools from "./VersionTools.vue";

const props = (more = {}) => ({ shelf: FRAMING, version: FRAMING.versions[1]!, card: 1, views: ["formatted", "source"], ...more });
const flat = (el: Element | null) => el!.textContent!.replace(/\s+/g, " ").trim();
const labels = (findAll: (s: string) => Element[]) => findAll("[data-test=artifact-views] button").map(flat);

test("627 « ancienne », the verdict, the views and ⓘ, in this order", async () => {
  const { findAll } = await mount(VersionTools, props({ version: FRAMING.versions[0]! }));
  assert.deepEqual(findAll("[data-test=artifact-older], [data-test=artifact-decision], [data-test=artifact-views], [data-test=artifact-info]").map((e) => e.getAttribute("data-test")), ["artifact-older", "artifact-decision", "artifact-views", "artifact-info"]);
});

test("627 an older version says so and emits `latest`; the newest says nothing", async () => {
  const old = await mount(VersionTools, props({ version: FRAMING.versions[0]! }));
  assert.match(flat(old.find("[data-test=artifact-older]")), /ancienne · Voir la dernière/);
  (old.find("[data-test=artifact-latest]") as HTMLElement).click();
  assert.equal(old.emitted.latest!.length, 1);
  assert.equal((await mount(VersionTools, props())).find("[data-test=artifact-older]"), null);
});

test("627 the verdict is the decision's text, else that one is awaited", async () => {
  assert.match(flat((await mount(VersionTools, props())).find("[data-test=artifact-decision]")), /Verdict de cadrage : Go/);
  const open = { ...FRAMING, awaited: true, versions: [{ ...FRAMING.versions[1]!, decision: null }] };
  assert.match(flat((await mount(VersionTools, props({ shelf: open, version: open.versions[0]! }))).find("[data-test=artifact-decision]")), /décision attendue/);
});

test("627 a markdown offers its views, a choice is the model's, and Changements carries its counts", async () => {
  const { findAll, emitted } = await mount(VersionTools, props());
  assert.deepEqual(labels(findAll), ["Formaté", "Source"]);
  (findAll("[data-test=artifact-views] button")[1] as HTMLButtonElement).click();
  assert.deepEqual(emitted["update:modelValue"], [["source"]]);
  const changed = await mount(VersionTools, props({ views: ["formatted", "source", "changes"], revision: { against: 1, added: 1, removed: 1, rows: [] } }));
  assert.equal(labels(changed.findAll)[2], "Changements +1 −1");
  assert.equal(changed.findAll("[data-test=artifact-views] button")[2]!.getAttribute("title"), "Changements +1 −1", "its counts stay when the words go");
  assert.equal((await mount(VersionTools, props({ views: [] }))).find("[data-test=artifact-views]"), null);
});

test("627 ⓘ gives the author, the date, the raw file and the gestures", async () => {
  const { find } = await mount(VersionTools, props());
  const info = find("[data-test=artifact-info-panel]")!;
  assert.match(flat(info), /card-1/);
  assert.match(flat(info), /08\/11 11:00/);
  assert.equal(info.querySelector("a")!.getAttribute("href"), "/api/cards/1/artifacts/5");
  assert.equal(info.querySelector("a")!.textContent!.trim(), "cadrage.md");
  assert.ok(info.querySelector("[data-test=artifact-gestures]"));
  assert.equal(find("[data-test=artifact-info]")!.getAttribute("aria-label"), "Auteur, fichier et gestes");
});

test("627 no raw file for a prototype or for several files, no gestures outside Formaté", async () => {
  const proto = await mount(VersionTools, props({ shelf: { ...FRAMING, form: "prototype" }, views: [] }));
  assert.equal(proto.find("[data-test=artifact-info-panel] a"), null);
  assert.equal(proto.find("[data-test=artifact-gestures]"), null);
  const two = { ...FRAMING.versions[1]!, deposits: [FRAMING.versions[1]!.deposits[0]!, { ...FRAMING.versions[1]!.deposits[0]!, id: 7, name: "b.md" }] };
  const several = await mount(VersionTools, props({ version: two }));
  assert.equal(several.find("[data-test=artifact-info-panel] a"), null);
  assert.ok(several.find("[data-test=artifact-gestures]"));
  assert.equal((await mount(VersionTools, props({ modelValue: "source" }))).find("[data-test=artifact-gestures]"), null);
});

test("627 ⓘ links no file when the page shows another than the one it was handed: captures, a DAG, the images of a version", async () => {
  const d = FRAMING.versions[1]!.deposits[0]!;
  const two = (name: string) => ({ ...FRAMING.versions[1]!, deposits: [{ ...d, name }, { ...d, id: 7, name: `b-${name}` }] });
  const linked = async (form: string, name: string) => (await mount(VersionTools, props({ shelf: { ...FRAMING, form }, version: two(name), deposit: two(name).deposits[0] }))).find("[data-test=artifact-info-panel] a");
  assert.ok(await linked("markdown", "a.md"), "the file the selector names");
  assert.equal(await linked("captures", "a.png"), null);
  assert.equal(await linked("dag", "a.toml"), null);
  assert.equal(await linked("markdown", "a.png"), null, "the viewer steps through the images by itself");
});

test("627 a server is deposited with no file: ⓘ links none", async () => {
  const { find } = await mount(VersionTools, props({ shelf: SERVER, version: SERVER.versions[0]!, views: [] }));
  assert.match(flat(find("[data-test=artifact-info-panel]")), /card-1/);
  assert.ok(find("[data-test=artifact-info-panel] a") === null, "no dead link");
});

test("627 ⓘ is a square icon, the size of its neighbours", async () => {
  assert.ok((await mount(VersionTools, props())).find("[data-test=artifact-info]")!.classList.contains("card-ico-btn"));
});
