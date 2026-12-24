// The words are the catalogue's; the data (titles, names, what the agents wrote) stays as it is.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import { CAPTURES, DEMO, FRAMING, PR, QUESTIONS, QUESTIONS_DONE } from "../../../test/fixtures.ts";
import ArtifactAuthor from "./ArtifactAuthor.vue";
import ArtifactPage from "./ArtifactPage.vue";
import Captures from "./Captures.vue";
import Expected from "./Expected.vue";
import QuestionAnswered from "./QuestionAnswered.vue";
import QuestionSteps from "./QuestionSteps.vue";
import Questionnaire from "./Questionnaire.vue";
import RecapText from "./RecapText.vue";
import VersionRow from "./VersionRow.vue";
import Versions from "./Versions.vue";

const text = (find: (s: string) => Element | null, s: string) => find(s)!.textContent!.replace(/\s+/g, " ").trim();
const tick = () => new Promise((r) => setTimeout(r, 0));

test("the author of a version and the expected answer say their words in English", async () => {
  await inLanguage("en", async () => {
    assert.equal(text((await mount(ArtifactAuthor, { name: "card-42", kind: "session", archived: true })).find, "[data-test=artifact-author]"), "card-42Archived session: sending wakes it.Talk to the author");
    assert.equal(text((await mount(ArtifactAuthor, { name: "engine", kind: "engine" })).find, "[data-test=artifact-author-none]"), "Deposited by the engine: no session to talk to.");
    assert.equal(text((await mount(ArtifactAuthor, { name: "me", kind: "director" })).find, "[data-test=artifact-author-none]"), "Deposited by the Director: no session to talk to.");
    const shelf = (open: number) => ({ type: "questions", label: "Questions", open });
    const expected = (open: number) => mount(Expected, { shelves: [shelf(open)], card: { id: 7, state: "validation" }, boardName: "Self" });
    assert.equal(text((await expected(1)).find, "[data-test=card-expected]"), "Answer awaited: Questions · 1 open questionAnswer");
    assert.match(text((await expected(2)).find, "[data-test=card-expected]"), /2 open questions/);
    const recap = { text: "Done.", by: "archivist", by_name: "archivist", at: "2026-11-09T10:00:00Z" };
    assert.match(text((await mount(RecapText, { recap })).find, "[data-test=card-recap]"), /^What is kept of it · archivist/);
  });
});

test("the versions of a type are said in English: the chips, the older version's warning", async () => {
  await inLanguage("en", async () => {
    const row = await mount(VersionRow, { shelf: { ...FRAMING, awaited: true }, shown: 2, fresh: [2] });
    assert.equal(row.find("[data-test=card-version-tab-2]")!.getAttribute("aria-label")?.startsWith("Version 2, "), true);
    assert.match(row.find("[data-test=card-version-tab-2]")!.getAttribute("aria-label")!, /, approved$/);
    assert.match(row.find("[data-test=card-version-tab-1]")!.getAttribute("aria-label")!, /, refused$/);
    assert.equal(text(row.find, ".card-version-chip__new"), "new");
    assert.equal(text((await mount(VersionRow, { shelf: FRAMING, shown: 2 })).find, ".card-version-chip__latest"), "latest");
    const old = await mount(Versions, { shelf: FRAMING, card: 1, texts: {}, shown: 1 });
    assert.equal(text(old.find, "[data-test=artifact-older]"), "older · See the latest");
    assert.match(text(old.find, "[data-test=card-version-meta]"), /^older · See the latest.*FormattedSource.*card-1.*On a selected passage/);
    assert.equal(old.find("[data-test=card-version-open-1]")!.getAttribute("aria-label"), "Open full page");
    assert.equal(text((await mount(Versions, { shelf: { ...DEMO, versions: [], count: 0 }, card: 1, texts: {} })).find, "[data-test=card-versions]"), "Nothing is deposited yet.");
    assert.doesNotMatch(text((await mount(Versions, { shelf: PR, card: 1, texts: {} })).find, "[data-test=card-versions]"), /Version/, "a link list has no version header");
  });
});

test("a version's page, its questionnaire's answers and its steps are said in English", async () => {
  await inLanguage("en", async () => {
    const page = (more = {}) => mount(ArtifactPage, { shelf: FRAMING, version: FRAMING.versions[0], deposit: FRAMING.versions[0]!.deposits[0], card: 1, texts: {}, ...more });
    assert.equal(text((await page({ version: undefined })).find, "[data-test=artifact-missing]"), "This version does not exist. See the latest version (v2)");
    assert.equal(text((await page()).find, "[data-test=artifact-older]"), "older · See the latest");
    assert.equal(text((await page({ shelf: PR })).find, "[data-test=artifact-link-tab]"), "Open the card's tab");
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
    assert.equal(steps.find("label:has([data-test=card-answer-other-mobile])")!.textContent!.trim(), "Other…");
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
    const { find, findAll } = await mount(Captures, { shelf: CAPTURES, card: 16, count: 0, to: "", busy: false, failure: "", choice: { device: ["mobile", "desktop"], theme: ["dark", "light"] } });
    (find("[data-test=capture-tile]") as HTMLElement).click();
    await tick();
    assert.deepEqual(findAll(".segmented button").map((b) => b.textContent!.trim()), ["Side by side", "Sweep"]);
    assert.match(text(find, "[data-test=card-expect]"), /^To expect : La colonne Activité/);
    assert.match(text(find, "[data-test=card-band-before]"), /^Beforev5/);
    assert.match(text(find, "[data-test=card-band-after]"), /^Aftercard-8/);
    assert.equal(text(find, "[data-test=card-tally]"), "0 looking right · 0 to adjust · 3 unrated");
    assert.equal(text(find, "[data-test=card-mark-adjust]"), "Needs adjusting");
    assert.match(text(find, "[data-test=review-finish]"), /^Finish your review 0$/);
    assert.equal(find("[data-test=card-note]")!.getAttribute("placeholder"), "A comment on this config (optional with a mark)");
    (findAll(".card-config")[1] as HTMLElement).click();
    await tick();
    assert.match(text(find, "[data-test=card-band-before]"), /missing$/);
    assert.match(text(find, "[data-test=card-shot-before]"), /This capture is not deposited yet\.$/);
    assert.equal(find("[data-test=card-shot-after] img")!.getAttribute("alt"), "Le board (desktop · light), after");
  });
});

test("no text of the questionnaire says « handler », in either language", async () => {
  const { readFileSync } = await import("node:fs");
  for (const lang of ["fr", "en"]) {
    const steps = JSON.parse(readFileSync(new URL(`../../../i18n/locales/${lang}.json`, import.meta.url), "utf8")).card.steps as Record<string, string>;
    for (const [key, value] of Object.entries(steps)) assert.doesNotMatch(value, /handler/i, `${lang} card.steps.${key}`);
  }
});
