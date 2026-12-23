import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, nuxt, settle, startEach } from "../../../../test/composable.ts";
import { CAPTURES, DEMO, detail, FRAMING, PR, QUESTIONS_WIDE } from "../../test/fixtures.ts";
import { useCardArtifactPage } from "./useCardArtifactPage.ts";

startEach(import.meta.url);

const card = detail({ groups: [{ label: "Cadrage", types: [FRAMING, PR] }], board_name: "Le Flux" });

test("the version asked for is read from its type's shelf; an unknown one is none", async () => {
  gateway.on("GET /api/cards/1", card);
  gateway.on("GET /api/cards/1/artifacts/5", "# Cadrage v2");
  const n = ref(2);
  const { result, unmount } = await mountComposable(() => useCardArtifactPage(ref("1"), ref("framing"), n));
  await settle();
  assert.equal(result.version.value?.n, 2);
  assert.equal(result.deposit.value?.id, 5);
  assert.equal(result.texts.value[5], "# Cadrage v2");
  n.value = 1;
  n.value = 9;
  assert.equal(result.version.value, undefined);
  assert.equal(result.deposit.value, undefined);
  await unmount();
});

test("a type the card has no artifact of has no shelf, no version and no text to read, and its card is still read (UX 39)", async () => {
  gateway.on("GET /api/cards/1", card);
  const { result, unmount } = await mountComposable(() => useCardArtifactPage(ref("1"), ref("nope"), ref(1)));
  assert.deepEqual([result.data.value?.card.id, result.shelf.value, result.version.value, result.deposit.value], [card.card.id, undefined, undefined, undefined]);
  assert.deepEqual([result.error.value, result.texts.value], [undefined, {}]);
  await unmount();
});

test("?f= chooses the file of a version, and choosing one keeps the rest of the address", async () => {
  gateway.on("GET /api/cards/1", card);
  gateway.on("GET /api/cards/1/artifacts/5", "x");
  gateway.on("GET /api/cards/1/artifacts/8", "y");
  const two = { ...FRAMING, versions: [{ ...FRAMING.versions[1]!, deposits: [FRAMING.versions[1]!.deposits[0]!, { ...FRAMING.versions[1]!.deposits[0]!, id: 8, name: "annexe.md" }] }] };
  gateway.on("GET /api/cards/1", detail({ groups: [{ label: "Cadrage", types: [two] }] }));
  nuxt.route.query = { vue: "framing", f: "8" };
  const { result, unmount } = await mountComposable(() => useCardArtifactPage(ref("1"), ref("framing"), ref(2)));
  await settle();
  assert.equal(result.deposit.value?.id, 8);
  await result.select(5);
  assert.deepEqual(nuxt.navigations.at(-1), { query: { vue: "framing", f: "5" } });
  await unmount();
});

test("a link has no text to read, and the trail ends on the card with the tab", async () => {
  gateway.on("GET /api/cards/1", card);
  const { result, unmount } = await mountComposable(() => useCardArtifactPage(ref("1"), ref("pr"), ref(1)));
  await settle();
  assert.deepEqual(result.texts.value, {});
  assert.equal(gateway.calls.filter((c) => c.path.includes("/artifacts/")).length, 0);
  assert.deepEqual(result.crumbs.value?.slice(-2), [{ label: "La PR", to: "/cards/1?vue=pr" }, { label: "version 1" }]);
  assert.equal(result.back.value, "/cards/1?vue=pr");
  await unmount();
});

test("a draft made here is the tab's, and a proposal of a prototype is put in words once the card is read", async () => {
  gateway.on("GET /api/cards/1", card);
  const { result, unmount } = await mountComposable(() => useCardArtifactPage(ref("1"), ref("framing"), ref(2)));
  await settle();
  result.answerDrafts.value = { 12: { mobile: { option: "keep", other: false, free: "", notes: {} } } };
  assert.deepEqual(JSON.parse(globalThis.sessionStorage?.getItem("debussy:card:1:drafts") ?? "{}").answers, { 12: { mobile: { option: "keep", other: false, free: "", notes: {} } } });
  assert.equal(result.proposal.value, "");
  await unmount();
  globalThis.sessionStorage?.removeItem("debussy:card:1:drafts");
});

test("a markdown of 3 sections has an outline, none in its source view, none for a text, none for 2 sections", async () => {
  const LONG = "# Cadrage\n## Problème\n## Solution\n## Périmètre";
  gateway.on("GET /api/cards/1", card);
  gateway.on("GET /api/cards/1/artifacts/5", LONG);
  const { result, unmount } = await mountComposable(() => useCardArtifactPage(ref("1"), ref("framing"), ref(2)));
  await settle();
  assert.deepEqual(result.outline.value.map((e) => e.id), ["md-probleme", "md-solution", "md-perimetre"]);
  nuxt.route.query = { view: "source" };
  assert.deepEqual(result.outline.value, []);
  nuxt.route.query = {};
  gateway.on("GET /api/cards/1/artifacts/5", "# Cadrage\n## Problème\n## Solution");
  await unmount();

  const short = await mountComposable(() => useCardArtifactPage(ref("1"), ref("framing"), ref(2)));
  await settle();
  assert.deepEqual(short.result.outline.value, []);
  await short.unmount();

  const txt = { ...FRAMING, versions: [{ ...FRAMING.versions[1]!, deposits: [{ ...FRAMING.versions[1]!.deposits[0]!, name: "notes.txt" }] }] };
  gateway.on("GET /api/cards/1", detail({ groups: [{ label: "Cadrage", types: [txt] }] }));
  gateway.on("GET /api/cards/1/artifacts/5", LONG);
  const plain = await mountComposable(() => useCardArtifactPage(ref("1"), ref("framing"), ref(2)));
  await settle();
  assert.deepEqual(plain.result.outline.value, []);
  await plain.unmount();
});

test("on the page of a questionnaire with a wider context, `c` unfolds and folds them; without one it has no act", async () => {
  const asked = { ...QUESTIONS_WIDE, versions: [{ ...QUESTIONS_WIDE.versions[0]!, n: 1 }] };
  gateway.on("GET /api/cards/1", detail({ groups: [{ label: "Cadrage", types: [asked, { ...FRAMING }] }] }));
  const acts = () => (nuxt.states.get("page-acts")!.value as (() => Record<string, (() => void) | undefined>)[]).map((a) => a()["card.question.context"]);
  const { result, unmount } = await mountComposable(() => useCardArtifactPage(ref("1"), ref("questions"), ref(1)));
  await settle();
  acts()[0]!();
  assert.deepEqual([...result.contexts.value], ["12:mobile"]);
  acts()[0]!();
  assert.deepEqual([...result.contexts.value], []);
  await unmount();
  const none = await mountComposable(() => useCardArtifactPage(ref("1"), ref("framing"), ref(2)));
  await settle();
  assert.equal(acts().at(-1), undefined);
  await none.unmount();
});

test("`f` on the page of a viewer goes full screen and back; a questionnaire has no such act; another version leaves it", async () => {
  gateway.on("GET /api/cards/1", detail({ groups: [{ label: "Preuves", types: [CAPTURES, DEMO, { ...QUESTIONS_WIDE }] }] }));
  const acts = () => (nuxt.states.get("page-acts")!.value as (() => Record<string, (() => void) | undefined>)[]).map((a) => a()["card.viewer.full"]);
  const n = ref(1);
  const { result, unmount } = await mountComposable(() => useCardArtifactPage(ref("1"), ref("screens"), n));
  await settle();
  assert.equal(result.full.value, false);
  acts()[0]!();
  assert.equal(result.full.value, true);
  n.value = 2;
  await settle();
  assert.equal(result.full.value, false);
  result.full.value = true;
  n.value = 1;
  await settle();
  assert.equal(result.full.value, false);
  acts()[0]!();
  acts()[0]!();
  assert.equal(result.full.value, false);
  await unmount();
  const image = await mountComposable(() => useCardArtifactPage(ref("1"), ref("demo"), ref(1)));
  await settle();
  assert.equal(typeof acts().at(-1), "function");
  await image.unmount();
  const none = await mountComposable(() => useCardArtifactPage(ref("1"), ref("questions"), ref(1)));
  await settle();
  assert.equal(acts().at(-1), undefined);
  await none.unmount();
});

test("542:C1 the page of a version of captures does not give `z` (its captures region does); the mode is off on another version", async () => {
  gateway.on("GET /api/cards/1", detail({ groups: [{ label: "Preuves", types: [CAPTURES, DEMO, { ...QUESTIONS_WIDE }] }] }));
  const acts = () => (nuxt.states.get("page-acts")!.value as (() => Record<string, (() => void) | undefined>)[]).map((a) => a());
  const n = ref(1);
  const { result, unmount } = await mountComposable(() => useCardArtifactPage(ref("1"), ref("screens"), n));
  await settle();
  assert.ok(acts().every((a) => !("card.viewer.zone" in a)), "no key at all: an undefined one would wipe the region's act");
  result.zoning.value = true;
  n.value = 2;
  await settle();
  assert.equal(result.zoning.value, false, "another version: out of the mode");
  await unmount();
  const image = await mountComposable(() => useCardArtifactPage(ref("1"), ref("demo"), ref(1)));
  await settle();
  assert.ok(acts().every((a) => !("card.viewer.zone" in a)), "an image has no zone");
  await image.unmount();
});

test("460:C1 `z` on the page of a prototype toggles the zone mode, unless its file was pruned away", async () => {
  const file = DEMO.versions[0]!.deposits[0]!;
  const proto = (pruned: boolean) => ({ ...DEMO, type: "proto", label: "Le prototype", form: "prototype", versions: [{ ...DEMO.versions[0]!, deposits: [{ ...file, id: 30, name: "maquette.html", pruned }] }] });
  const act = () => (nuxt.states.get("page-acts")!.value as (() => Record<string, (() => void) | undefined>)[]).map((a) => a()["card.viewer.zone"]).at(-1);
  gateway.on("GET /api/cards/1", detail({ groups: [{ label: "Preuves", types: [proto(false)] }] }));
  const live = await mountComposable(() => useCardArtifactPage(ref("1"), ref("proto"), ref(1)));
  await settle();
  act()!();
  assert.equal(live.result.zoning.value, true);
  act()!();
  assert.equal(live.result.zoning.value, false);
  await live.unmount();
  gateway.on("GET /api/cards/1", detail({ groups: [{ label: "Preuves", types: [proto(true)] }] }));
  const gone = await mountComposable(() => useCardArtifactPage(ref("1"), ref("proto"), ref(1)));
  await settle();
  assert.equal(act(), undefined, "a pruned file is no frame to freeze");
  await gone.unmount();
});

const REVISION = { against: 1, added: 1, removed: 0, rows: [{ kind: "ctx", old: 1, new: 1, text: "# Cadrage" }, { kind: "add", old: null, new: 2, text: "- deux" }] };

test("415:C8 ?view=changes is the page's view while the source is not read, and stays once it brings a revision", async () => {
  nuxt.route.query = { vue: "framing", view: "changes" };
  gateway.on("GET /api/cards/1", card);
  gateway.on("GET /api/cards/1/artifacts/5", "# Cadrage\n- deux");
  gateway.on("GET /api/cards/1/artifacts/5/source", { lines: ["# Cadrage", "- deux"], revision: REVISION });
  const { result, unmount } = await mountComposable(() => useCardArtifactPage(ref("1"), ref("framing"), ref(2)));
  assert.equal(result.view.value, "changes");
  await settle();
  assert.equal(result.view.value, "changes");
  assert.deepEqual(result.read.value?.revision, REVISION);
  assert.equal(nuxt.navigations.length, 0, "the address was never rewritten");
  await unmount();
});

test("a version with nothing to compare with falls back on Formaté once its source is read, and the address follows", async () => {
  nuxt.route.query = { vue: "framing", view: "changes" };
  gateway.on("GET /api/cards/1", card);
  gateway.on("GET /api/cards/1/artifacts/5", "# Cadrage");
  gateway.on("GET /api/cards/1/artifacts/5/source", { lines: ["# Cadrage"], revision: null });
  const { result, unmount } = await mountComposable(() => useCardArtifactPage(ref("1"), ref("framing"), ref(2)));
  await settle();
  assert.equal(result.view.value, "formatted");
  assert.deepEqual(nuxt.navigations.at(-1), { query: { vue: "framing", view: undefined } });
  await unmount();
});

test("415:C10 the outline counts the items waiting in each section of the file shown", async () => {
  gateway.on("GET /api/cards/1", card);
  gateway.on("GET /api/cards/1/artifacts/5", "# Cadrage\n## Problème\nx\n## Solution\ny\n## Périmètre");
  const { result, unmount } = await mountComposable(() => useCardArtifactPage(ref("1"), ref("framing"), ref(2)));
  await settle();
  assert.deepEqual(result.outlineCounts.value, {});
  result.feedback.add({ artifact: 5, type: "framing", version: 2, line: 3, text: "a" });
  result.feedback.add({ artifact: 5, type: "framing", version: 2, line: 5, text: "b" });
  result.feedback.add({ artifact: 5, type: "framing", version: 2, text: "whole file" });
  assert.deepEqual(result.outlineCounts.value, { "md-probleme": 1, "md-solution": 1 });
  result.feedback.discard(0);
  result.feedback.discard(0);
  result.feedback.discard(0);
  await unmount();
  globalThis.sessionStorage?.removeItem("debussy:card:1:feedback");
});

test("459 T3 `f` is the viewer's full screen on an image and the focus on a text, never both", async () => {
  gateway.on("GET /api/cards/1", detail({ groups: [{ label: "Preuves", types: [DEMO, FRAMING] }] }));
  const acts = () => (nuxt.states.get("page-acts")!.value as (() => Record<string, (() => void) | undefined>)[]).map((a) => a()).at(-1)!;
  const image = await mountComposable(() => useCardArtifactPage(ref("1"), ref("demo"), ref(1)));
  await settle();
  assert.deepEqual([typeof acts()["card.viewer.full"], acts()["card.focus"]], ["function", undefined]);
  await image.unmount();
  const text = await mountComposable(() => useCardArtifactPage(ref("1"), ref("framing"), ref(2)));
  await settle();
  assert.deepEqual([acts()["card.viewer.full"], typeof acts()["card.focus"]], [undefined, "function"]);
  await text.unmount();
});
