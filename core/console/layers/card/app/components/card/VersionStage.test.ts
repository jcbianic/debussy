import { test } from "node:test";
import { h } from "vue";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { DEMO, FRAMING, SERVER } from "../../../test/fixtures.ts";
import VersionStage from "./VersionStage.vue";
import { select, textIn } from "../../../../../test/selection.ts";

const click = (el: Element | null) => (el as HTMLButtonElement).click();
const stage = (shelf: typeof FRAMING, n: number, more: Record<string, unknown> = {}) =>
  mount(VersionStage, { shelf, version: shelf.versions.find((v) => v.n === n)!, card: 1, texts: {}, view: "formatted", ...more });

test("a version is drawn with its decision's note folded to a line, and no head and no fold: the row above says the rest", async () => {
  const { find } = await stage(FRAMING, 1, { texts: { 3: "- un" } });
  assert.ok(find("[data-test=card-version-meta]") === null);
  assert.ok(find("[data-test=card-version-open-1]") === null);
  assert.equal(find("blockquote")!.textContent, "Garde le tri actuel.");
  assert.ok(find("blockquote")!.closest(".clamp"), "the note is in a BaseClamp");
  assert.equal(find("[data-test=card-version-1] .md li")!.textContent, "un");
  assert.ok(find("details") === null && find("summary") === null);
});

test("a text of a file's form, once its source is read, is drawn with its margin in the tab; a comment goes to the buffer with its type and version", async () => {
  const { find, findAll, emitted } = await stage(FRAMING, 2, { texts: { 5: "# Titre\n\nLe but" }, sources: { 5: { lines: ["# Titre", "", "Le but"] } }, review: { items: [{ artifact: 5, type: "framing", version: 2, line: 3, text: "Préciser", quote: "Le but" }], numbers: [1] } });
  assert.equal(findAll("[data-test=source-add]").length, 0);
  assert.equal(findAll("[data-test=source-n]").length, 0);
  assert.equal(find("[data-test=source-tag]")!.textContent, "1", "a pending comment is at the rail: the text keeps its number");
  const title = findAll("[data-view=formatted] [data-test=source-row]")[0]!;
  await select(textIn(title, "Titre"), 0, textIn(title, "Titre"), 5);
  click(find("[data-test=source-ask]"));
  await new Promise((r) => setTimeout(r, 0));
  const field = find("[data-test=source-composer] textarea") as HTMLTextAreaElement;
  field.value = "Garder";
  field.dispatchEvent(new Event("input"));
  await new Promise((r) => setTimeout(r, 0));
  click(find("[data-test=review-form-add]"));
  assert.deepEqual(emitted.buffer?.[0]?.[0], { artifact: 5, line: 1, quote: "# Titre", text: "Garder", excerpt: "Titre", type: "framing", version: 2 });
});

test("without its source read, a text is drawn as it is, with no margin", async () => {
  const { find } = await stage(FRAMING, 2, { texts: { 5: "# Titre" } });
  assert.ok(find("[data-test=source-add]") === null);
  assert.equal(find(".md h3")!.textContent, "Titre");
});

test("a file pruned away is named and no link or image leads to it, nor the page of its version", async () => {
  const gone = { ...FRAMING, versions: [{ ...FRAMING.versions[0]!, deposits: [{ ...FRAMING.versions[0]!.deposits[0]!, pruned: true }] }, FRAMING.versions[1]!] };
  const { find } = await stage(gone, 1);
  assert.match(find("[data-test=card-file-pruned]")!.textContent!, /cadrage\.md · fichier retiré/);
  assert.ok(find("a") === null);
});

test("an image is drawn; every file opens", async () => {
  const { findAll } = await stage(DEMO, 1);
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

test("a markdown is read as its source when the version asks for it (`source`), and a text that is not markdown is always shown as it is; the stage has no selector of its own", async () => {
  const { find, findAll, set } = await stage(FRAMING, 2, { texts: { 5: "# Cadrage v2" }, view: "formatted" });
  assert.ok(find(".segmented") === null);
  assert.ok(find(".md") && find("pre") === null);
  await set({ view: "source" });
  assert.equal(find("pre")!.textContent, "# Cadrage v2");
  assert.ok(find(".md") === null);

  const txt = { ...FRAMING, versions: [{ ...FRAMING.versions[1]!, deposits: [{ ...FRAMING.versions[1]!.deposits[0]!, name: "notes.txt" }] }] };
  const other = await stage(txt, 2, { texts: { 5: "# brut" }, view: "formatted" });
  assert.equal(other.find("pre")!.textContent, "# brut");
  assert.equal(findAll(".segmented").length, 0);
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
  assert.deepEqual(emitted.frame?.map(([el, on]) => [el === find("iframe"), on]), [[true, true]]);
  assert.ok((await stage(FRAMING, 2)).find("iframe") === null);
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

const slotted = (slots: Record<string, (...args: never[]) => unknown>) => mount(VersionStage, { shelf: SERVER, version: SERVER.versions[0]!, card: 1, texts: {}, view: "formatted" }, slots);

test("500:C1 a version of a server draws the server's slot in place of its files, and no link to a file", async () => {
  const { find, findAll } = await slotted({ server: () => h("p", { "data-test": "srv" }, "le serveur") });
  assert.equal(find("[data-test=srv]")!.textContent, "le serveur");
  assert.equal(findAll("a.card-link").length, 0);
  assert.equal(findAll("figcaption").length, 0);
  assert.ok(find(".card-version__files") === null);
});

test("500:C2 the slot's quote buffers a comment on the whole of the version's deposit", async () => {
  let quote: (text: string) => void = () => {};
  const { emitted } = await slotted({ server: ((p: { quote: (text: string) => void }) => { quote = p.quote; return h("p"); }) as never });
  quote("Cannot bind");
  assert.deepEqual(emitted.buffer?.[0]?.[0], { artifact: 20, text: "Cannot bind", type: "app", version: 1 });
});

test("a text's caption waits for the text: drawn under its « … », it would be pushed off the screen once read", async () => {
  const txt = { ...FRAMING, versions: [{ ...FRAMING.versions[1]!, deposits: [{ ...FRAMING.versions[1]!.deposits[0]!, name: "notes.txt" }] }] };
  for (const texts of [{}, { 5: "…" }] as Record<number, string>[]) {
    const { find, unmount } = await stage(txt, 2, { texts });
    assert.ok(find("figcaption") === null, JSON.stringify(texts));
    unmount();
  }
  assert.ok((await stage(txt, 2, { texts: { 5: "# Titre" } })).find("figcaption a"));
  assert.ok((await stage(txt, 2, { sources: { 5: { lines: ["# Titre"] } } })).find("figcaption a"));
});

test("627 a formatted markdown alone says its name nowhere: ⓘ has it", async () => {
  for (const more of [{ texts: { 5: "# Titre" } }, { sources: { 5: { lines: ["# Titre"] } } }]) {
    const { find, unmount } = await stage(FRAMING, 2, more);
    assert.ok(find("figcaption") === null, Object.keys(more)[0]);
    unmount();
  }
  assert.ok((await stage(FRAMING, 2, { sources: { 5: { lines: ["# Titre"] } }, view: "source" })).find("figcaption a"), "Source keeps its link");
});

test("627 of several markdown files each is named once, above its sheet", async () => {
  const d = FRAMING.versions[1]!.deposits[0]!;
  const two = { ...FRAMING, versions: [{ ...FRAMING.versions[1]!, deposits: [d, { ...d, id: 7, name: "annexe.md" }] }] };
  const { findAll } = await stage(two, 2, { sources: { 5: { lines: ["# Un"] }, 7: { lines: ["# Deux"] } } });
  assert.deepEqual(findAll("figcaption a").map((a) => a.textContent), ["cadrage.md", "annexe.md"]);
  assert.ok(findAll("figure").every((f) => f.firstElementChild!.tagName === "FIGCAPTION"));
  assert.equal(findAll(".source__name").length, 0);
});

test("627 a formatted markdown is one sheet, read line by line or before", async () => {
  for (const more of [{ texts: { 5: "# Titre" } }, { sources: { 5: { lines: ["# Titre"] } } }]) {
    const { find, findAll, unmount } = await stage(FRAMING, 2, more);
    assert.equal(findAll(".card-sheet").length, 1, Object.keys(more)[0]);
    assert.ok(find(".card-sheet h3, .card-sheet h1, .card-sheet h2"));
    unmount();
  }
  assert.equal((await stage(FRAMING, 2, { sources: { 5: { lines: ["# Titre"] } }, view: "source" })).find(".card-sheet"), null);
});
