import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../../../test/i18n.ts";
import { CONSOLE_COMMANDS, keyCatalogue } from "../../../../app/utils/keys.ts";
import { CARD_COMMANDS, cardActs, cardColumnActs, cardDiffActs, cardViewActs, CARD_ARTIFACT_COMMANDS, cardArtifactViewed } from "./cardCommands.ts";
test("459 card commands declare card.focus with f, given only with an act, and no card.artifact.open any more", () => {
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.focus")?.keys, ["f"]);
  assert.equal(CARD_COMMANDS.list.some((c) => c.id === "card.artifact.open"), false);
  assert.equal(cardActs()["card.focus"], undefined);
  const focus = () => {};
  assert.equal(cardActs(focus)["card.focus"], focus);
});

test("card.question.context is on the card and on the artifact page, given only with an act", () => {
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.question.context")?.keys, ["c"]);
  assert.deepEqual(CARD_ARTIFACT_COMMANDS.list.map((c) => c.id).slice(0, 3), ["card.question.context", "card.dag.back", "card.dag.next"]);
  assert.equal(CARD_ARTIFACT_COMMANDS.page, "card.artifact");
  assert.equal(cardActs()["card.question.context"], undefined);
  const toggle = () => {};
  assert.equal(cardActs(undefined, undefined, toggle)["card.question.context"], toggle);
});

test("the DAG's moves are the arrows, on the card and on the artifact page, and each has no act but the dag's", () => {
  const moves = { "card.dag.need": "arrowleft", "card.dag.unblock": "arrowright", "card.dag.prev": "arrowup", "card.dag.after": "arrowdown" };
  for (const list of [CARD_COMMANDS.list, CARD_ARTIFACT_COMMANDS.list]) {
    for (const [id, key] of Object.entries(moves)) assert.deepEqual(list.find((c) => c.id === id)?.keys, [key]);
  }
  assert.equal(Object.keys(moves).some((id) => id in cardActs() && cardActs()[id as keyof ReturnType<typeof cardActs>]), false);
});

test("« Revenir au DAG » is Échap and « Prochaine prête » has no key of its own; both are given only with an act", () => {
  for (const commands of [CARD_COMMANDS, CARD_ARTIFACT_COMMANDS]) {
    assert.deepEqual(commands.list.find((c) => c.id === "card.dag.back")?.keys, ["escape"]);
    assert.deepEqual(commands.list.find((c) => c.id === "card.dag.next")?.keys, []);
  }
  assert.equal(cardActs()["card.dag.back"], undefined);
  const back = () => {}, next = () => {};
  const acts = cardActs(undefined, undefined, undefined, back, next);
  assert.deepEqual([acts["card.dag.back"], acts["card.dag.next"]], [back, next]);
});

test("« Plein écran » is f on the artifact page only: the card's page keeps f for « Agrandir l'artefact » (card.focus)", () => {
  const full = CARD_ARTIFACT_COMMANDS.list.find((c) => c.id === "card.viewer.full");
  assert.deepEqual([full?.label, full?.keys], ["card.commands.viewerFull", ["f"]]);
  assert.equal(CARD_COMMANDS.list.some((c) => c.id === "card.viewer.full"), false);
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.focus")?.keys, ["f"]);
  // the focus is declared there too, on the same key: the page gives an act to one of the two, never both
  assert.deepEqual(CARD_ARTIFACT_COMMANDS.list.filter((c) => c.keys?.includes("f")).map((c) => c.id), ["card.viewer.full", "card.focus"]);
});

test("a viewer is drawn for captures, and for an image that is not pruned and of no prototype, questionnaire or dag", () => {
  const png = { name: "a.png", pruned: false }, txt = { name: "a.md", pruned: false };
  assert.equal(cardArtifactViewed("captures", undefined), true);
  assert.equal(cardArtifactViewed("file", png), true);
  assert.equal(cardArtifactViewed("file", { ...png, pruned: true }), false);
  assert.equal(cardArtifactViewed("file", txt), false);
  assert.equal(cardArtifactViewed("file", undefined), false);
  for (const form of ["prototype", "questionnaire", "dag", "link"]) assert.equal(cardArtifactViewed(form, png), false);
});

test("card.decide is d, given only with an act", () => {
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.decide")?.keys, ["d"]);
  assert.equal(cardActs()["card.decide"], undefined);
  const decide = () => {};
  assert.equal(cardActs(undefined, undefined, undefined, undefined, undefined, decide)["card.decide"], decide);
});

test("`[` and `]` are commands of the page, given only with an act", () => {
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.course.previous")?.keys, ["["]);
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.course.next")?.keys, ["]"]);
  assert.equal(cardActs()["card.course.next"], undefined);
  const seen: number[] = [];
  const acts = cardActs(undefined, undefined, undefined, undefined, undefined, undefined, (by) => seen.push(by));
  acts["card.course.previous"]!(); acts["card.course.next"]!();
  assert.deepEqual(seen, [-1, 1]);
});

test("`n` is a command of the page, to the next « À vous » entry, given only with an act", () => {
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.forYou.next")?.keys, ["n"]);
  assert.equal(cardActs()["card.forYou.next"], undefined);
  let n = 0;
  cardActs(undefined, undefined, undefined, undefined, undefined, undefined, undefined, () => n++)["card.forYou.next"]!();
  assert.equal(n, 1);
});

test("« Mode Zone » is z on the artifact page and on the card (its captures region gives the act), with no other command on that key", () => {
  const zone = CARD_ARTIFACT_COMMANDS.list.find((c) => c.id === "card.viewer.zone");
  assert.deepEqual([zone?.label, zone?.keys], ["card.commands.viewerZone", ["z"]]);
  assert.equal(CARD_ARTIFACT_COMMANDS.list.flatMap((c) => c.keys).filter((k) => k === "z").length, 1);
});

test("v reads the file in the Diff: declared on the card, given an act only with the diff's acts, and the step apart", () => {
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.diff.seen")?.keys, ["v"]);
  assert.equal(cardDiffActs()["card.diff.seen"], undefined);
  assert.equal(cardDiffActs({ step: () => {} })["card.diff.seen"], undefined);
  const seen = () => {};
  assert.equal(cardDiffActs({ seen })["card.diff.seen"], seen);
  assert.equal(cardDiffActs({ seen })["card.diff.next"], undefined);
  const steps: number[] = [];
  cardDiffActs({ step: (by) => steps.push(by) })["card.diff.previous"]?.();
  assert.deepEqual(steps, [-1]);
});

test("J and K bring the next and the previous hunk of the Diff: declared on the card, given an act only with the diff's hunk act", () => {
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.diff.hunkNext")?.keys, ["shift+j"]);
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.diff.hunkPrevious")?.keys, ["shift+k"]);
  assert.equal(cardDiffActs()["card.diff.hunkNext"], undefined);
  assert.equal(cardDiffActs({ step: () => {} })["card.diff.hunkPrevious"], undefined);
  const moves: number[] = [];
  const acts = cardDiffActs({ hunk: (by) => moves.push(by) });
  acts["card.diff.hunkNext"]?.();
  acts["card.diff.hunkPrevious"]?.();
  assert.deepEqual(moves, [1, -1]);
});

test("m and M go to the next and the previous comment of the Diff: declared on the card, given an act only with the diff's note act", () => {
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.diff.noteNext")?.keys, ["m"]);
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.diff.notePrevious")?.keys, ["shift+m"]);
  assert.equal(cardDiffActs()["card.diff.noteNext"], undefined);
  assert.equal(cardDiffActs({ hunk: () => {} })["card.diff.notePrevious"], undefined);
  const moves: number[] = [];
  const acts = cardDiffActs({ note: (by) => moves.push(by) });
  acts["card.diff.noteNext"]?.();
  acts["card.diff.notePrevious"]?.();
  assert.deepEqual(moves, [1, -1]);
});

test("the parent card's command has an act only when one is given, and its key is held by no other command of the page nor of the console", () => {
  assert.equal(cardActs()["card.split.parent"], undefined);
  const up = () => {};
  assert.equal(cardActs(undefined, undefined, undefined, undefined, undefined, undefined, undefined, undefined, up)["card.split.parent"], up);
  const parent = CARD_COMMANDS.list.find((c) => c.id === "card.split.parent")!;
  assert.deepEqual(parent.keys, ["shift+u"]);
  const others: { label: string; keys?: readonly string[] }[] = [...CARD_COMMANDS.list.filter((c) => c.id !== parent.id), ...Object.values(CONSOLE_COMMANDS)];   // widened: the console's keys are literal tuples, none of which holds "shift+u" by type
  assert.deepEqual(others.filter((c) => c.keys?.includes("shift+u")).map((c) => c.label), []);
});

test("415:C11 card.text.strike is ⌫ on the card and on the artifact page, and no act of cardActs: the text gives it", () => {
  for (const list of [CARD_COMMANDS.list, CARD_ARTIFACT_COMMANDS.list]) assert.deepEqual(list.find((c) => c.id === "card.text.strike")?.keys, ["backspace"]);
});

test("457:C4 the walkthrough's steps are ← and →, declared on the card's page only: the region gives their acts", () => {
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.walkthrough.previous")?.keys, ["arrowleft"]);
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.walkthrough.next")?.keys, ["arrowright"]);
  assert.equal(CARD_ARTIFACT_COMMANDS.list.some((c) => c.id.startsWith("card.walkthrough")), false);
  assert.equal("card.walkthrough.next" in cardActs(), false);
});

test("458:C4 `v` is also the walkthrough's: card.walkthrough.seen, on the card's page only, and the region gives its act", () => {
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.walkthrough.seen")?.keys, ["v"]);
  assert.equal(CARD_ARTIFACT_COMMANDS.list.some((c) => c.id === "card.walkthrough.seen"), false);
  assert.equal("card.walkthrough.seen" in cardActs(), false);
});

test("497:C6 the card's page declares the previous and next card of its column on { and }, and an instance's choice replaces them", () => {
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.column.previous")?.keys, ["{"]);
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.column.next")?.keys, ["}"]);
  assert.equal(CARD_ARTIFACT_COMMANDS.list.some((c) => c.id.startsWith("card.column")), false);
  const entry = keyCatalogue([], [CARD_COMMANDS], { "card.column.next": ["shift+n"] }, tongueOf("fr")).find((e) => e.id === "card.column.next")!;
  assert.deepEqual(entry.keys, ["shift+n"]);
  assert.equal(entry.chosen, true);
});

test("the column's commands have an act only where there is a card to go to", () => {
  assert.equal(cardColumnActs()["card.column.next"], undefined);
  assert.equal(cardColumnActs({ previous: undefined, next: undefined })["card.column.previous"], undefined);
  const seen: number[] = [];
  const acts = cardColumnActs({ previous: () => seen.push(-1), next: () => seen.push(1) });
  acts["card.column.next"]!(); acts["card.column.previous"]!();
  assert.deepEqual(seen, [1, -1]);
});

test("542 card.viewer.zone is on the card on z, and no other command of the card takes z", () => {
  assert.deepEqual(CARD_COMMANDS.list.find((c) => c.id === "card.viewer.zone")?.keys, ["z"]);
  assert.deepEqual(CARD_COMMANDS.list.filter((c) => c.keys?.includes("z")).map((c) => c.id), ["card.viewer.zone"]);
});

test("624:C4 ⇧J and ⇧K say « piece of the diff », true in the Diff tab and in the walkthrough", () => {
  const fr = tongueOf("fr"), en = tongueOf("en");
  assert.deepEqual([fr.t("card.commands.diffHunkNext"), fr.t("card.commands.diffHunkPrevious")], ["Morceau de diff suivant", "Morceau de diff précédent"]);
  assert.deepEqual([en.t("card.commands.diffHunkNext"), en.t("card.commands.diffHunkPrevious")], ["Next piece of the diff", "Previous piece of the diff"]);
});

test("each view of the card's own has its command, said in both languages, with no key by default; so has the list of the artifacts (UX 53)", () => {
  const ids = ["card.view.talk", "card.view.diff", "card.view.journal", "card.view.timeline", "card.view.metrics", "card.artifacts"];
  const mine = CARD_COMMANDS.list.filter((c) => ids.includes(c.id));
  assert.deepEqual(mine.map((c) => [c.id, c.keys]), ids.map((id) => [id, []]));
  assert.deepEqual(mine.map((c) => tongueOf("fr").label(c.label)), ["Échange", "Diff", "Journal", "Chronologie", "Métriques", "Aller à l'artefact…"]);
  assert.deepEqual(mine.map((c) => tongueOf("en").label(c.label)), ["Talk", "Diff", "Journal", "Timeline", "Metrics", "Go to the artifact…"]);
  const opened: string[] = [], acts: Record<string, (() => void) | undefined> = cardViewActs((tab) => opened.push(tab), () => opened.push("artifacts"));
  for (const id of ids) acts[id]!();
  assert.deepEqual(opened, ["echange", "diff", "journal", "timeline", "metrics", "artifacts"]);
  assert.deepEqual(Object.values(cardViewActs()).filter(Boolean), [], "no card, no act");
});
