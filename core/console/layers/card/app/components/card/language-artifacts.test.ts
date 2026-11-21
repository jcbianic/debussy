// A card's artifacts presenters in English: the words are the catalogue's, the data (titles, names, what the agents wrote) stays as it is.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import { CAPTURES, DEMO, FRAMING, PR, QUESTIONS, QUESTIONS_DONE } from "../../../test/fixtures.ts";
import ArtifactAuthor from "./ArtifactAuthor.vue";
import ArtifactPage from "./ArtifactPage.vue";
import Captures from "./Captures.vue";
import Expected from "./Expected.vue";
import Pieces from "./Pieces.vue";
import QuestionAnswered from "./QuestionAnswered.vue";
import QuestionSteps from "./QuestionSteps.vue";
import Questionnaire from "./Questionnaire.vue";
import RecapText from "./RecapText.vue";
import VersionRow from "./VersionRow.vue";
import Versions from "./Versions.vue";

const text = (find: (s: string) => Element | null, s: string) => find(s)!.textContent!.replace(/\s+/g, " ").trim();
const tick = () => new Promise((r) => setTimeout(r, 0));

test("the author of a version, the expected answer and the pieces of the verdict say their words in English", async () => {
  await inLanguage("en", async () => {
    assert.equal(text((await mount(ArtifactAuthor, { name: "card-42", kind: "session", archived: true })).find, "[data-test=artifact-author]"), "card-42Archived session: sending wakes it.Talk to the author");
    assert.equal(text((await mount(ArtifactAuthor, { name: "engine", kind: "engine" })).find, "[data-test=artifact-author-none]"), "Deposited by the engine: no session to talk to.");
    assert.equal(text((await mount(ArtifactAuthor, { name: "me", kind: "director" })).find, "[data-test=artifact-author-none]"), "Deposited by the Director: no session to talk to.");
    const shelf = (open: number) => ({ type: "questions", label: "Questions", open });
    const expected = (open: number) => mount(Expected, { shelves: [shelf(open)], card: { id: 7, state: "validation" }, boardName: "Self" });
    assert.equal(text((await expected(1)).find, "[data-test=card-expected]"), "SelfNo. 7validationAnswer awaited: Questions — 1 open questionAnswer");
    assert.match(text((await expected(2)).find, "[data-test=card-expected]"), /2 open questions/);
    const pieces = await mount(Pieces, { pieces: [{ type: "demo", label: "Demo", count: 2 }], active: "demo" });
    assert.equal(text(pieces.find, "[data-test=card-pieces]"), "Pieces of the verdictDemo2");
    assert.equal(pieces.find("[data-test=card-pieces]")!.getAttribute("aria-label"), "Pieces of the verdict");
    const recap = { text: "Done.", by: "archivist", by_name: "archivist", at: "2026-11-09T10:00:00Z" };
    assert.match(text((await mount(RecapText, { recap })).find, "[data-test=card-recap]"), /^What is kept of it · archivist/);
  });
});

test("the versions of a type are said in English: the chips, the older version's warning, the links' count", async () => {
  await inLanguage("en", async () => {
    const row = await mount(VersionRow, { shelf: { ...FRAMING, awaited: true }, shown: 2, fresh: [2] });
    assert.equal(row.find("[data-test=card-version-tab-2]")!.getAttribute("aria-label")?.startsWith("Version 2, "), true);
    assert.match(row.find("[data-test=card-version-tab-2]")!.getAttribute("aria-label")!, /, approved$/);
    assert.match(row.find("[data-test=card-version-tab-1]")!.getAttribute("aria-label")!, /, refused$/);
    assert.equal(text(row.find, ".card-version-chip__new"), "new");
    assert.equal(text((await mount(VersionRow, { shelf: FRAMING, shown: 2 })).find, ".card-version-chip__latest"), "latest");
    const old = await mount(Versions, { shelf: FRAMING, card: 1, texts: {}, shown: 1 });
    assert.equal(text(old.find, "[data-test=card-version-old]"), "Older version: a newer one has been deposited See the latest");
    assert.match(text(old.find, "[data-test=card-version-meta]"), /^Version 1/);
    assert.equal(old.find("[data-test=card-version-open-1]")!.textContent!.trim(), "Open full page");
    assert.equal(text((await mount(Versions, { shelf: { ...DEMO, versions: [], count: 0 }, card: 1, texts: {} })).find, "[data-test=card-versions]"), "Nothing is deposited yet.");
    assert.match(text((await mount(Versions, { shelf: PR, card: 1, texts: {} })).find, "[data-test=card-version-1] summary"), /Version 12 links/);
  });
});

test("a version's page, its questionnaire's answers and its steps are said in English", async () => {
  await inLanguage("en", async () => {
    const page = (more = {}) => mount(ArtifactPage, { shelf: FRAMING, version: FRAMING.versions[0], latest: false, deposit: FRAMING.versions[0]!.deposits[0], card: 1, texts: {}, ...more });
    assert.equal(text((await page({ version: undefined })).find, "[data-test=artifact-missing]"), "This version does not exist.");
    assert.equal(text((await page()).find, "[data-test=artifact-older]"), "An older version: a newer one has been deposited since.");
    assert.equal(text((await page({ shelf: PR })).find, "[data-test=artifact-nolink]"), "A link has no page: it opens from the card's tab.");
    assert.deepEqual((await page()).findAll(".segmented button").map((b) => b.textContent!.trim()), ["Formatted", "Source"]);
    const done = QUESTIONS_DONE.versions[0]!.deposits[0]!.questions;
    const answered = await mount(QuestionAnswered, { question: done[0] });
    assert.equal(text(answered.find, ".card-question__answer"), "director answered: La retirer");
    assert.equal(text((await mount(QuestionAnswered, { question: done[1] })).find, ".card-question__answer"), "director answered: Other: “Par priorité.”");
    assert.equal(text((await mount(Questionnaire, { shelf: { ...QUESTIONS, versions: [] }, busy: false, failure: "" })).find, "[data-test=card-questionnaire]"), "No question is asked.");
    const questions = QUESTIONS.versions[0]!.deposits[0]!.questions;
    const steps = await mount(QuestionSteps, { questions, deposit: { id: 12 }, busy: false, sendLabel: "Send", doneLabel: "Done" });
    assert.equal(text(steps.find, "[data-test=card-progress]"), "Question 1 / 2");
    assert.equal(steps.find("[data-test=card-prev]")!.textContent!.trim(), "Previous");
    assert.equal(steps.find("[data-test=card-next]")!.textContent!.trim(), "Next");
    assert.equal(steps.find("[data-test=card-answer-other-mobile]")!.textContent!.trim(), "Other…");
    (steps.find("[data-test=card-next]") as HTMLElement).click();
    await tick();
    (steps.find("[data-test=card-next]") as HTMLElement).click();
    await tick();
    assert.equal(text(steps.find, "[data-test=card-progress]"), "Summary");
    assert.match(text(steps.find, "[data-test=card-recap]"), /Your answers.*Quel tri \?No answerEdit/);
    const finished = await mount(QuestionSteps, { questions: done, deposit: { id: 12 }, busy: false, sendLabel: "Send", doneLabel: "Questionnaire finished" });
    assert.equal(text(finished.find, "[data-test=card-done]"), "Questionnaire finished · 2 answers");
    assert.equal(finished.find("[data-test=card-edit]")!.textContent!.trim(), "Edit my answers");
  });
});

test("the captures say their modes, their sides, what is missing and the queue in English", async () => {
  await inLanguage("en", async () => {
    const { find, findAll } = await mount(Captures, { shelf: CAPTURES, card: 16, busy: false, failure: "" });
    assert.deepEqual(findAll(".segmented button").map((b) => b.textContent!.trim()), ["Side by side", "Sweep"]);
    assert.match(text(find, "[data-test=card-expect]"), /^To expect : La colonne Activité/);
    assert.match(text(find, "[data-test=card-band-before]"), /^Beforev5/);
    assert.match(text(find, "[data-test=card-band-after]"), /^Aftercard-8/);
    assert.equal(text(find, "[data-test=card-validated-count]"), "Approved 0 / 3");
    assert.equal(text(find, "[data-test=card-feedback-count]"), "0 feedbacks queued");
    assert.equal(text(find, "[data-test=card-feedback-send]"), "Send (0)");
    assert.equal(find("[data-test=card-note]")!.getAttribute("placeholder"), "Comment on this config (told to the handler)");
    (findAll(".card-config")[1] as HTMLElement).click();
    await tick();
    assert.match(text(find, "[data-test=card-band-before]"), /missing$/);
    assert.match(text(find, "[data-test=card-shot-before]"), /This capture is not deposited yet\.$/);
    assert.equal(find("[data-test=card-shot-after] img")!.getAttribute("alt"), "Le board (desktop · light), after");
  });
});
