import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { DEMO, FRAMING, PR, PR_URL } from "../../../test/fixtures.ts";
import Versions from "./Versions.vue";

const click = (el: Element | null) => (el as HTMLButtonElement).click();

test("a type's versions are drawn the newest first and open, each with the decision that closed it and its note", async () => {
  const { findAll, find } = await mount(Versions, { shelf: FRAMING, card: 1, texts: { 5: "# Cadrage v2", 3: "- un" } });
  const versions = findAll("details.card-version");
  assert.deepEqual(versions.map((v) => [v.getAttribute("data-test"), (v as HTMLDetailsElement).open]), [["card-version-2", true], ["card-version-1", false]]);
  assert.match(versions[0]!.querySelector("summary")!.textContent!, /Version 2.*1 fichier.*card-1.*Verdict de cadrage : Go/);
  assert.equal(find("[data-test=card-version-2] .md h3")!.textContent, "Cadrage v2");   // a markdown is shown formatted, once read
  assert.equal(find("[data-test=card-version-1] .md li")!.textContent, "un");
  assert.equal(find("[data-test=card-version-1] blockquote")!.textContent, "Garde le tri actuel.");
});

test("a file pruned away is named and no link or image leads to it", async () => {
  const gone = { ...FRAMING, versions: [{ ...FRAMING.versions[0]!, deposits: [{ ...FRAMING.versions[0]!.deposits[0]!, pruned: true }] }, FRAMING.versions[1]!] };
  const { find } = await mount(Versions, { shelf: gone, card: 1, texts: { 5: "# Cadrage v2" } });
  assert.match(find("[data-test=card-version-1] [data-test=card-file-pruned]")!.textContent!, /cadrage\.md · fichier retiré/);
  assert.ok(find("[data-test=card-version-1] a") === null);
  assert.ok(find("[data-test=card-version-2] a"));   // the last version is whole
});

test("the current version says a decision awaits on it; an image is drawn; every file opens", async () => {
  const { find, findAll } = await mount(Versions, { shelf: DEMO, card: 1, texts: {} });
  assert.match(find("[data-test=card-version-1] summary")!.textContent!, /2 fichiers.*décision attendue/);
  assert.deepEqual(findAll("img").map((i) => i.getAttribute("src")), ["/api/cards/1/artifacts/8", "/api/cards/1/artifacts/9"]);
  assert.deepEqual(findAll("figcaption a").map((a) => a.textContent), ["avant.png", "apres.png"]);
});

test("an image opens in the viewer with the version's other images a step away, and closes back to the files", async () => {
  const { find, findAll } = await mount(Versions, { shelf: DEMO, card: 1, texts: {} });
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
  const { find, findAll } = await mount(Versions, { shelf, card: 1, texts: {} });
  const video = find("video[data-test=card-video]")!;
  assert.equal(video.getAttribute("src"), "/api/cards/1/artifacts/20");
  assert.equal(video.hasAttribute("controls"), true);
  assert.equal(findAll("img").length, 0);
  assert.equal(find("figcaption a")!.textContent, "parcours.mp4");
});

test("a type with nothing deposited says so", async () => {
  const { find } = await mount(Versions, { shelf: { ...DEMO, count: 0, versions: [] }, card: 1, texts: {} });
  assert.match(find("[data-test=card-versions]")!.textContent!, /Rien n'est encore déposé/);
});

test("a markdown can be read as its source, and a text that is not markdown is always shown as it is", async () => {
  const { find, findAll } = await mount(Versions, { shelf: FRAMING, card: 1, texts: { 5: "# Cadrage v2" } });
  const v2 = "[data-test=card-version-2]";
  assert.deepEqual(findAll(`${v2} .segmented button`).map((b) => [b.textContent, b.getAttribute("aria-pressed")]), [["Formaté", "true"], ["Source", "false"]]);
  (findAll(`${v2} .segmented button`)[1] as HTMLElement).click();
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(find(`${v2} pre`)!.textContent, "# Cadrage v2");
  assert.ok(find(`${v2} .md`) === null);

  const txt = { ...FRAMING, versions: [{ ...FRAMING.versions[1]!, deposits: [{ ...FRAMING.versions[1]!.deposits[0]!, name: "notes.txt" }] }] };
  const other = await mount(Versions, { shelf: txt, card: 1, texts: { 5: "# brut" } });
  assert.equal(other.find("pre")!.textContent, "# brut");
  assert.ok(other.find(".segmented") === null);
});

test("a link type draws each deposit as a row with its state, opens it in another tab, and counts links, not files", async () => {
  const { find, findAll } = await mount(Versions, { shelf: PR, card: 1, texts: {}, links: { 15: { id: 15, pull: true, state: "merged", title: "" } } });
  assert.match(find("[data-test=card-version-1] summary")!.textContent!, /2 liens/);
  assert.deepEqual(findAll(".card-linkrow__title").map((t) => t.textContent), ["Le tableau", "Le tableau, corrigé"]);
  assert.deepEqual(findAll("[data-test=card-link-open]").map((a) => a.getAttribute("href")), [PR_URL, `${PR_URL}0`]);
  assert.deepEqual(findAll("[data-test=card-link-state]").map((s) => s.textContent), ["Fusionnée"], "only the link read has a state");
  assert.ok(find("figure") === null);
});

test("a diff is drawn with its additions, removals and hunks tinted, and stays out of the markdown view", async () => {
  const patch = { ...FRAMING, versions: [{ ...FRAMING.versions[1]!, deposits: [{ ...FRAMING.versions[1]!.deposits[0]!, name: "changes.patch" }] }] };
  const { find, findAll } = await mount(Versions, { shelf: patch, card: 1, texts: { 5: "@@ -1 +1 @@\n-vieux\n+neuf\n reste" } });
  assert.deepEqual(findAll("pre.diff span").map((s) => s.getAttribute("data-kind")), ["hunk", "del", "add", "ctx"]);
  assert.ok(find(".segmented") === null);
  assert.ok(find("pre.card-doc") === null);
});

test("a prototype is played in a frame, with its link kept below it to open it alone; a markdown is not", async () => {
  const proto = { ...DEMO, type: "maquette", form: "prototype", versions: [{ ...DEMO.versions[0]!, deposits: [{ ...DEMO.versions[0]!.deposits[0]!, id: 21, name: "variantes.html" }] }] };
  const { find, findAll, emitted } = await mount(Versions, { shelf: proto, card: 1, texts: {} });
  assert.deepEqual([findAll("iframe").length, find("iframe")!.getAttribute("src"), find("iframe")!.getAttribute("sandbox")], [1, "/api/cards/1/artifacts/21", "allow-scripts"]);
  assert.equal(find("figcaption a")!.getAttribute("href"), "/api/cards/1/artifacts/21");
  assert.deepEqual(emitted.frame?.map(([el, on]) => [el === find("iframe"), on]), [[true, true]]);   // its frame is said to the page
  assert.ok((await mount(Versions, { shelf: FRAMING, card: 1, texts: {} })).find("iframe") === null);
});

test("a version leads to its page, on its board or none, but a link keeps its tab", async () => {
  const { findAll } = await mount(Versions, { shelf: FRAMING, card: 1, board: "self", texts: {} });
  assert.deepEqual(findAll("a[data-test^=card-version-open]").map((a) => [a.getAttribute("data-test"), a.getAttribute("href")]), [
    ["card-version-open-2", "/boards/self/cards/1/artifacts/framing/2"], ["card-version-open-1", "/boards/self/cards/1/artifacts/framing/1"],
  ]);
  assert.equal((await mount(Versions, { shelf: FRAMING, card: 1, texts: {} })).find("[data-test=card-version-open-2]")!.getAttribute("href"), "/cards/1/artifacts/framing/2");
  assert.ok((await mount(Versions, { shelf: PR, card: 1, board: "self", texts: {} })).find("[data-test^=card-version-open]") === null);
  const gone = { ...FRAMING, versions: [{ ...FRAMING.versions[0]!, deposits: [{ ...FRAMING.versions[0]!.deposits[0]!, pruned: true }] }] };
  assert.ok((await mount(Versions, { shelf: gone, card: 1, texts: {} })).find("[data-test^=card-version-open]") === null, "pruned");
  for (const form of ["prototype", "questionnaire"] as const)
    assert.equal((await mount(Versions, { shelf: { ...FRAMING, form }, card: 1, texts: {} })).find("[data-test=card-version-open-2]")!.getAttribute("href"), "/cards/1/artifacts/framing/2", form);
});

test("the image of an SVG carries data-svg, in the thumbnail and in the viewer; a PNG's never does", async () => {
  const svg = { ...DEMO, versions: [{ ...DEMO.versions[0]!, deposits: [{ ...DEMO.versions[0]!.deposits[0]!, name: "archi.svg" }, DEMO.versions[0]!.deposits[1]!] }] };
  const { find, findAll } = await mount(Versions, { shelf: svg, card: 1, texts: {} });
  assert.deepEqual(findAll("img").map((i) => i.hasAttribute("data-svg")), [true, false]);
  click(findAll("[data-test=card-image-open]")[0]!);
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(find("[data-test=card-viewer] img")!.hasAttribute("data-svg"), true);
  click(find("[data-test=viewer-next]"));
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(find("[data-test=card-viewer] img")!.hasAttribute("data-svg"), false);
});
