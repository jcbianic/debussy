import { test } from "node:test";
import assert from "node:assert/strict";
import { h } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { CAPTURES, DEMO, FRAMING, PR, QUESTIONS, SERVER } from "../../../test/fixtures.ts";
import ArtifactPage from "./ArtifactPage.vue";

const of = (shelf: typeof FRAMING, n: number, more = {}) => {
  const version = shelf.versions.find((v) => v.n === n)!;
  return { shelf, version, deposit: version.deposits[0], card: 1, texts: {}, ...more };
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
  assert.match(find("[data-test=artifact-older]")!.textContent!, /ancienne · Voir la dernière/);
  assert.match(find("[data-test=artifact-decision]")!.textContent!, /Verdict de cadrage : Réviser/);
});

test("one line of tools carries the files, the « ancienne » notice, the decision and Formaté / Source; the note is folded to a line", async () => {
  const two = { ...FRAMING.versions[0]!, deposits: [FRAMING.versions[0]!.deposits[0]!, { ...FRAMING.versions[0]!.deposits[0]!, id: 7, name: "annexe.md" }] };
  const shelf = { ...FRAMING, versions: [two, FRAMING.versions[1]!] };
  const { find, findAll, emitted } = await mount(ArtifactPage, of(shelf, 1, { texts: { 3: "- un" } }));
  const row = find("[data-test=artifact-tools]")!;
  assert.ok(row !== null && findAll("[data-test=artifact-tools]").length === 1, "one row of tools");
  for (const sel of ["[data-test=artifact-files]", "[data-test=artifact-older]", "[data-test=artifact-decision]", ".segmented"]) assert.ok(row.querySelector(sel), `${sel} is in the row`);
  assert.ok(find("[data-test=artifact-older]")!.querySelector("[data-test=artifact-latest]"), "the notice offers the latest");
  (find("[data-test=artifact-latest]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.latest, [[]]);
  assert.ok(find("blockquote")!.closest(".clamp"), "the note is in a BaseClamp");
  assert.ok(!row.contains(find("blockquote")), "the note is under the row");
});

test("a version of one file has no file selector, and its row still holds ⓘ", async () => {
  const one = await mount(ArtifactPage, of(FRAMING, 2, { texts: { 5: "# v2" } }));
  assert.ok(one.find("[data-test=artifact-files]") === null);
  assert.ok(one.find("[data-test=artifact-tools] .segmented") !== null);
  const image = await mount(ArtifactPage, of({ ...DEMO, versions: [{ ...DEMO.versions[0]!, deposits: [DEMO.versions[0]!.deposits[0]!] }] }, 1));
  assert.ok(image.find("[data-test=artifact-tools] [data-test=artifact-info]") !== null);
  assert.ok(image.find("[data-test=artifact-tools] [data-test=artifact-files]") === null);
});

test("the page of a link shows its title and its address, opens it, and leads to the card's tab (UX 56)", async () => {
  const { find } = await mount(ArtifactPage, of(PR, 1));
  const link = find("[data-test=artifact-link]")!, url = PR.versions[0]!.deposits[0]!.url;
  assert.ok(link.textContent!.includes("Le tableau") && link.textContent!.includes(url));
  assert.equal(find("[data-test=artifact-link-open]")!.getAttribute("href"), url);
  const tab = find("[data-test=artifact-link-tab]")!;
  assert.deepEqual([tab.textContent!.trim(), tab.getAttribute("href")], ["Ouvrir l'onglet de la carte", "/cards/1?vue=pr"]);
});

test("a version that does not exist says so and offers the last one (UX 56)", async () => {
  const { find, emitted } = await mount(ArtifactPage, { shelf: FRAMING, card: 1, texts: {} });
  assert.match(find("[data-test=artifact-missing]")!.textContent!, /Cette version n'existe pas/);
  const last = find("[data-test=artifact-latest]") as HTMLButtonElement;
  assert.equal(last.textContent!.trim(), "Voir la dernière version (v2)");
  last.click();
  assert.deepEqual(emitted.latest, [[]]);
});

test("a type of several versions has its row of versions beside Formaté / Source, the one shown selected; another asked for is said (UX 41)", async () => {
  const { find, emitted } = await mount(ArtifactPage, of(FRAMING, 2, { texts: { 5: "# v2" } }));
  const tools = find("[data-test=artifact-tools]")!;
  assert.ok(tools.querySelector("[data-test=card-version-row]") && tools.querySelector(".segmented"));
  assert.equal(find("[data-test=card-version-tab-2]")!.getAttribute("aria-selected"), "true");
  (find("[data-test=card-version-tab-1]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.show, [[1]]);
  const one = await mount(ArtifactPage, of({ ...FRAMING, versions: [FRAMING.versions[1]!] }, 2, { texts: { 5: "# v2" } }));
  assert.ok(!one.find("[data-test=card-version-row]"), "a type of one version has none");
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

test("a questionnaire is read as in the tab, from the drafts it is given, and its answers leave through the page", async () => {
  const drafts = { 12: { mobile: { option: "keep", other: false, free: "", notes: { "keep": "Plus étroite." } }, tri: { option: "a", other: false, free: "", notes: {} } } };
  const { find, emitted } = await mount(ArtifactPage, of(QUESTIONS, 1, { answerDrafts: drafts }));
  assert.ok(find("[data-test=card-questionnaire]") !== null);
  assert.equal((find("[data-test=card-answer-note-mobile-keep]") as HTMLTextAreaElement).value, "Plus étroite.");
  assert.ok(find("[data-test=artifact-other]") === null);
  assert.ok(find("[data-test=artifact-files]") === null);
  (find("[data-test=card-next]") as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r, 0));
  (find("[data-test=card-next]") as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r, 0));
  (find("[data-test=card-send]") as HTMLButtonElement).click();
  assert.equal((emitted.answer![0]![0] as { answers: unknown[] }).answers.length, 2);
});

test("captures are read with their queue of feedback, as of the version asked for", async () => {
  const { find } = await mount(ArtifactPage, of(CAPTURES, CAPTURES.versions.at(-1)!.n));
  assert.ok(find("[data-test=card-captures]") !== null);
  assert.ok(find("[data-test=review-finish]") !== null);
});

test("a prototype is played in its frame, says it is read again on return, and puts its proposal to the Director", async () => {
  const shelf = { ...QUESTIONS, type: "proto", label: "Le prototype", form: "prototype" };
  const { find, emitted } = await mount(ArtifactPage, of(shelf, 1, { proposal: "Le prototype propose : La garder." }));
  assert.equal(find("iframe.card-prototype")!.getAttribute("src"), "/api/cards/1/artifacts/12");
  assert.equal(find("iframe.card-prototype")!.getAttribute("sandbox"), "allow-scripts");
  assert.match(find("[data-test=artifact-reload]")!.textContent!, /se recharge/);
  assert.deepEqual(emitted.frame!.map((f) => f[1]), [true]);
  (find("[data-test=card-prototype-send]") as HTMLButtonElement).click();
  (find("[data-test=card-prototype-ignore]") as HTMLButtonElement).click();
  assert.deepEqual([...emitted.prototype!].flat().sort(), ["drop", "send"]);
  const none = await mount(ArtifactPage, of(shelf, 1));
  assert.ok(none.find("[data-test=card-prototype-proposal]") === null);
});

test("a video has its page: a player and its name", async () => {
  const shelf = { ...DEMO, versions: [{ ...DEMO.versions[0]!, deposits: [{ ...DEMO.versions[0]!.deposits[0]!, id: 20, name: "parcours.webm" }] }] };
  const { find } = await mount(ArtifactPage, of(shelf, 1));
  const video = find("video[data-test=artifact-video]")!;
  assert.equal(video.getAttribute("src"), "/api/cards/1/artifacts/20");
  assert.equal(video.hasAttribute("controls"), true);
  assert.equal(find(".card-file figcaption")!.textContent, "parcours.webm");
});

test("a Mermaid source deposited as a file is read line by line, each with its comment margin", async () => {
  const mmd = { ...FRAMING.versions[1]!.deposits[0]!, name: "archi.mmd" };
  const shelf = { ...FRAMING, versions: [{ ...FRAMING.versions[1]!, deposits: [mmd] }] };
  const { find, findAll } = await mount(ArtifactPage, of(shelf, 2, { deposit: mmd, texts: { 5: "graph TD\n  A --> B" }, read: { lines: ["graph TD", "  A --> B"] } }));
  assert.ok(find("[data-test=source]") !== null);
  assert.equal(findAll("[data-test=source-row]").length, 2);
  assert.equal(findAll("[data-test=source-add]").length, 2);
});

test("the stage's image carries data-svg for an SVG and not for a PNG", async () => {
  const dep = DEMO.versions[0]!.deposits;
  const svg = { ...DEMO, versions: [{ ...DEMO.versions[0]!, deposits: [{ ...dep[0]!, name: "archi.svg" }, dep[1]!] }] };
  assert.equal((await mount(ArtifactPage, of(svg, 1))).find("img")!.hasAttribute("data-svg"), true);
  assert.equal((await mount(ArtifactPage, of(DEMO, 1))).find("img")!.hasAttribute("data-svg"), false);
});

test("the images of a version and the captures are drawn in a viewer whose full screen is the page's model", async () => {
  for (const props of [of(DEMO, 1), of(CAPTURES, 1)]) {
    const { find, emitted } = await mount(ArtifactPage, { ...props, full: true });
    const viewer = find("[data-test=viewer], [data-test=card-captures]") as HTMLElement;
    assert.equal(viewer.hasAttribute("data-full"), true);
    (find("[data-test=viewer-full]") as HTMLButtonElement).click();
    await Promise.resolve();
    assert.deepEqual(emitted["update:full"], [[false]]);
  }
});

test("« Commenter l'ensemble » is on an image, a video and a prototype, and on no text, questionnaire nor capture", async () => {
  const proto = { ...QUESTIONS, type: "proto", label: "Le prototype", form: "prototype" };
  const video = { ...DEMO, versions: [{ ...DEMO.versions[0]!, deposits: [{ ...DEMO.versions[0]!.deposits[0]!, id: 20, name: "parcours.webm" }] }] };
  const open = async (props: Record<string, unknown>) => (await mount(ArtifactPage, props)).find("[data-test=whole-open]") !== null;
  assert.deepEqual([await open(of(DEMO, 1)), await open(of(video, 1)), await open(of(proto, 1))], [true, true, true]);
  assert.deepEqual([await open(of(FRAMING, 2, { texts: { 5: "# x" } })), await open(of(QUESTIONS, 1)), await open(of(CAPTURES, 1))], [false, false, false]);
});

test("a comment on the whole is buffered for the shown file, with the place it was made on", async () => {
  const { find, emitted } = await mount(ArtifactPage, of(DEMO, 1));
  (find("[data-test=whole-open]") as HTMLElement).click();
  await new Promise((r) => setTimeout(r, 0));
  const field = find("[data-test=whole-composer] textarea") as HTMLTextAreaElement;
  field.value = "Beau.";
  field.dispatchEvent(new Event("input"));
  await new Promise((r) => setTimeout(r, 0));
  find("[data-test=whole-composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await new Promise((r) => setTimeout(r, 0));
  assert.deepEqual(emitted.buffer, [[{ artifact: DEMO.versions[0]!.deposits[0]!.id, text: "Beau.", type: DEMO.type, version: 1 }]]);
});

test("a video's field starts with its playing time", async () => {
  const video = { ...DEMO, versions: [{ ...DEMO.versions[0]!, deposits: [{ ...DEMO.versions[0]!.deposits[0]!, id: 20, name: "parcours.webm" }] }] };
  const { find } = await mount(ArtifactPage, of(video, 1));
  const player = find("video[data-test=artifact-video]") as HTMLVideoElement;
  Object.defineProperty(player, "currentTime", { value: 83 });
  player.dispatchEvent(new Event("timeupdate"));
  await new Promise((r) => setTimeout(r, 0));
  (find("[data-test=whole-open]") as HTMLElement).click();
  await new Promise((r) => setTimeout(r, 0));
  assert.equal((find("[data-test=whole-composer] textarea") as HTMLTextAreaElement).value, "à 1:23 : ");
});

test("a markdown of a file's form is drawn Formatted with no gutter: no number, no « + »", async () => {
  const { find, findAll } = await mount(ArtifactPage, of(FRAMING, 2, { texts: { 5: "# Cadrage v2\n\nUn para" }, read: { lines: ["# Cadrage v2", "", "Un para"] } }));
  assert.ok(find("[data-view=formatted]") !== null);
  assert.equal(findAll("[data-test=source-n]").length, 0);
  assert.equal(findAll("[data-test=source-add]").length, 0);
});

/** Stand-in for the server region: hands its `quote` to a button. */
const region = { server: ({ quote }: { quote: (t: string) => void }) => h("button", { "data-test": "region", onClick: () => quote("Le serveur ne démarre pas (exit 2) :\n    Error: no module\n    exit\n") }, "region") };

test("500:C5 a shelf of the form server draws its slot and, under it, the comment on the whole (ADR 0097)", async () => {
  const { find } = await mount(ArtifactPage, of(SERVER, 1), region as never);
  assert.ok(find("[data-test=region]"));
  assert.ok(find("[data-test=whole-open]"), "a server is commented as a whole, like a prototype");
  assert.equal(find("[data-test=artifact-other]"), null);
});

test("500:C5 the slot's quote opens the comment on the whole with the quotation, to send the card back with a precise reason", async () => {
  const { find } = await mount(ArtifactPage, of(SERVER, 1), region as never);
  assert.equal(find("[data-test=whole-composer]"), null);
  (find("[data-test=region]") as HTMLElement).click();
  await new Promise((r) => setTimeout(r, 0));
  const field = find("[data-test=whole-composer] textarea") as HTMLTextAreaElement;
  assert.equal(field.value, "Le serveur ne démarre pas (exit 2) :\n    Error: no module\n    exit\n");
});

test("the provenance is drawn for an artifact a recipe made, and absent for one made by hand", async () => {
  const by = { ...DEMO.versions[0]!.deposits[0]!, recipe: "parcours", recipe_label: "Parcours réel", job: 412, commit: "3f9c2e1" };
  const made = await mount(ArtifactPage, { ...of(DEMO, 1), deposit: by });
  assert.match(made.find("[data-test=artifact-recipe]")!.textContent!, /Parcours réel/);
  const hand = await mount(ArtifactPage, of(DEMO, 1));
  assert.equal(hand.find("[data-test=artifact-recipe]"), null);
});

test("the source of a .py version is drawn in colour, its text as it is", async () => {
  const base = of(FRAMING, 2, { texts: { 5: "def f():\n    return 1\n" } });
  const deposit = { ...base.deposit!, name: "core/x.py" };
  const { find } = await mount(ArtifactPage, { ...base, deposit });
  const pre = find("pre.card-doc")!;
  assert.ok(pre.querySelector("[data-tok=keyword]"));
  assert.equal(pre.textContent, "def f():\n    return 1\n");
});

const REVISION = { against: 1, added: 1, removed: 1, rows: [{ kind: "ctx", old: 1, new: 1, text: "# Cadrage" }, { kind: "del", old: 2, new: null, text: "- un" }, { kind: "add", old: null, new: 2, text: "- deux" }] };

test("415:C1 the page offers Changements beside Formaté and Source when the version has a revision, with its counts", async () => {
  const { find, findAll } = await mount(ArtifactPage, of(FRAMING, 2, { texts: { 5: "# Cadrage\n- deux" }, read: { lines: ["# Cadrage", "- deux"], revision: REVISION } }));
  assert.deepEqual(findAll(".segmented button").map((b) => b.textContent!.replace(/\s+/g, " ").trim()), ["Formaté", "Source", "Changements +1 −1"]);
  (findAll(".segmented button")[2] as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r, 0));
  assert.ok(find("[data-view=changes]") !== null);
  assert.equal(findAll("[data-test=source-removed]").length, 1);
});

test("415:C1 a first version has no Changements", async () => {
  const { findAll } = await mount(ArtifactPage, of(FRAMING, 1, { texts: { 3: "# Cadrage" }, read: { lines: ["# Cadrage"], revision: null } }));
  assert.deepEqual(findAll(".segmented button").map((b) => b.textContent!.trim()), ["Formaté", "Source"]);
});
