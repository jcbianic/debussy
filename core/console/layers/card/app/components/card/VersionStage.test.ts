import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { DEMO, FRAMING } from "../../../test/fixtures.ts";
import VersionStage from "./VersionStage.vue";

const click = (el: Element | null) => (el as HTMLButtonElement).click();
const stage = (shelf: typeof FRAMING, n: number, more: Record<string, unknown> = {}) =>
  mount(VersionStage, { shelf, version: shelf.versions.find((v) => v.n === n)!, card: 1, texts: {}, ...more });

test("a version is drawn with who and when, the decision that closed it and its note, and no fold", async () => {
  const { find } = await stage(FRAMING, 1, { texts: { 3: "- un" } });
  assert.match(find("[data-test=card-version-meta]")!.textContent!, /Version 1.*card-1.*Verdict de cadrage : Réviser/);
  assert.equal(find("blockquote")!.textContent, "Garde le tri actuel.");
  assert.equal(find("[data-test=card-version-1] .md li")!.textContent, "un");   // a markdown is shown formatted, once read
  assert.ok(find("details") === null && find("summary") === null);
});

test("a file pruned away is named and no link or image leads to it, nor the page of its version", async () => {
  const gone = { ...FRAMING, versions: [{ ...FRAMING.versions[0]!, deposits: [{ ...FRAMING.versions[0]!.deposits[0]!, pruned: true }] }, FRAMING.versions[1]!] };
  const { find } = await stage(gone, 1);
  assert.match(find("[data-test=card-file-pruned]")!.textContent!, /cadrage\.md · fichier retiré/);
  assert.ok(find("a") === null);
});

test("the current version says a decision awaits on it; an image is drawn; every file opens", async () => {
  const { find, findAll } = await stage(DEMO, 1);
  assert.match(find("[data-test=card-version-meta]")!.textContent!, /décision attendue/);
  assert.deepEqual(findAll("img").map((i) => i.getAttribute("src")), ["/api/cards/1/artifacts/8", "/api/cards/1/artifacts/9"]);
  assert.deepEqual(findAll("figcaption a").map((a) => a.textContent), ["avant.png", "apres.png"]);
});

test("an image opens in the viewer with the version's other images a step away, and closes back to the files", async () => {
  const { find, findAll } = await stage(DEMO, 1);
  click(findAll("[data-test=card-image-open]")[1]!);
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(find("[data-test=card-viewer] img")!.getAttribute("src"), "/api/cards/1/artifacts/9");
  assert.equal(find("[data-test=viewer-count]")!.textContent, "2 / 2");
  click(find("[data-test=viewer-next]"));
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(find("[data-test=card-viewer] img")!.getAttribute("src"), "/api/cards/1/artifacts/8");
  click(find("[data-test=card-viewer-close]"));
  await new Promise((r) => setTimeout(r, 0));
  assert.ok(find("[data-test=card-viewer]") === null);
  assert.equal(findAll("[data-test=card-image-open]").length, 2);
});

test("a video is drawn in a player that reads the artifact, not as an image or a link only", async () => {
  const shelf = { ...DEMO, versions: [{ ...DEMO.versions[0]!, deposits: [{ ...DEMO.versions[0]!.deposits[0]!, id: 20, name: "parcours.mp4" }] }] };
  const { find, findAll } = await stage(shelf, 1);
  const video = find("video[data-test=card-video]")!;
  assert.equal(video.getAttribute("src"), "/api/cards/1/artifacts/20");
  assert.equal(video.hasAttribute("controls"), true);
  assert.equal(findAll("img").length, 0);
  assert.equal(find("figcaption a")!.textContent, "parcours.mp4");
});

test("a markdown can be read as its source, and a text that is not markdown is always shown as it is", async () => {
  const { find, findAll } = await stage(FRAMING, 2, { texts: { 5: "# Cadrage v2" } });
  assert.deepEqual(findAll(".segmented button").map((b) => [b.textContent, b.getAttribute("aria-pressed")]), [["Formaté", "true"], ["Source", "false"]]);
  (findAll(".segmented button")[1] as HTMLElement).click();
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(find("pre")!.textContent, "# Cadrage v2");
  assert.ok(find(".md") === null);

  const txt = { ...FRAMING, versions: [{ ...FRAMING.versions[1]!, deposits: [{ ...FRAMING.versions[1]!.deposits[0]!, name: "notes.txt" }] }] };
  const other = await stage(txt, 2, { texts: { 5: "# brut" } });
  assert.equal(other.find("pre")!.textContent, "# brut");
  assert.ok(other.find(".segmented") === null);
});

test("a diff is drawn with its additions, removals and hunks tinted, and stays out of the markdown view", async () => {
  const patch = { ...FRAMING, versions: [{ ...FRAMING.versions[1]!, deposits: [{ ...FRAMING.versions[1]!.deposits[0]!, name: "changes.patch" }] }] };
  const { find, findAll } = await stage(patch, 2, { texts: { 5: "@@ -1 +1 @@\n-vieux\n+neuf\n reste" } });
  assert.deepEqual(findAll("pre.diff span").map((s) => s.getAttribute("data-kind")), ["hunk", "del", "add", "ctx"]);
  assert.ok(find(".segmented") === null);
  assert.ok(find("pre.card-doc") === null);
});

test("a prototype is played in a frame, with its link kept below it to open it alone; a markdown is not", async () => {
  const proto = { ...DEMO, type: "maquette", form: "prototype", versions: [{ ...DEMO.versions[0]!, deposits: [{ ...DEMO.versions[0]!.deposits[0]!, id: 21, name: "variantes.html" }] }] };
  const { find, findAll, emitted } = await stage(proto, 1);
  assert.deepEqual([findAll("iframe").length, find("iframe")!.getAttribute("src"), find("iframe")!.getAttribute("sandbox")], [1, "/api/cards/1/artifacts/21", "allow-scripts"]);
  assert.equal(find("figcaption a")!.getAttribute("href"), "/api/cards/1/artifacts/21");
  assert.deepEqual(emitted.frame?.map(([el, on]) => [el === find("iframe"), on]), [[true, true]]);   // its frame is said to the page
  assert.ok((await stage(FRAMING, 2)).find("iframe") === null);
});

test("the version leads to its page, on its board or none", async () => {
  assert.equal((await stage(FRAMING, 2, { board: "self" })).find("[data-test=card-version-open-2]")!.getAttribute("href"), "/boards/self/cards/1/artifacts/framing/2");
  assert.equal((await stage(FRAMING, 1)).find("[data-test=card-version-open-1]")!.getAttribute("href"), "/cards/1/artifacts/framing/1");
  for (const form of ["prototype", "questionnaire"] as const)
    assert.equal((await stage({ ...FRAMING, form }, 2)).find("[data-test=card-version-open-2]")!.getAttribute("href"), "/cards/1/artifacts/framing/2", form);
});

test("the image of an SVG carries data-svg, in the thumbnail and in the viewer; a PNG's never does", async () => {
  const svg = { ...DEMO, versions: [{ ...DEMO.versions[0]!, deposits: [{ ...DEMO.versions[0]!.deposits[0]!, name: "archi.svg" }, DEMO.versions[0]!.deposits[1]!] }] };
  const { find, findAll } = await stage(svg, 1);
  assert.deepEqual(findAll("img").map((i) => i.hasAttribute("data-svg")), [true, false]);
  click(findAll("[data-test=card-image-open]")[0]!);
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(find("[data-test=card-viewer] img")!.hasAttribute("data-svg"), true);
  click(find("[data-test=viewer-next]"));
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(find("[data-test=card-viewer] img")!.hasAttribute("data-svg"), false);
});
