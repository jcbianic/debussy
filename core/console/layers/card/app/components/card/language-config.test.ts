// The words are the catalogue's; the data (titles, names, what the agents wrote) stays as it is.
import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import { AWAITED, CHANGES, GROUPS, SOURCE, WAITING } from "../../../test/fixtures.ts";
import { cardDiffContents } from "../../utils/cardDiffContents.ts";
import { cardTalkAsks } from "../../utils/cardTalk.ts";
import ChangeFiles from "./ChangeFiles.vue";
import ChangeQueue from "./ChangeQueue.vue";
import Decisions from "./Decisions.vue";
import Filters from "./Filters.vue";
import Pause from "./Pause.vue";
import Pieces from "./Pieces.vue";
import Progress from "./Progress.vue";
import RailAgents from "./RailAgents.vue";
import State from "./State.vue";
import TalkAsk from "./TalkAsk.vue";
import Waiting from "./Waiting.vue";

const text = (find: (s: string) => Element | null, s: string) => find(s)!.textContent!.replace(/\s+/g, " ").trim();

test("the agents of the rail count their interventions in English, at 1 and at 2, and say when none came", async () => {
  const agent = (n: number) => ({ id: "id-1", name: "card-42", status: "done", interventions: n, has_face: false, sessions: [] });
  const props = { busy: false, failure: "", told: "" };
  await inLanguage("en", async () => {
    assert.match(text((await mount(RailAgents, { ...props, agents: [agent(1)] })).find, "[data-test=rail-agents]"), /card-42[\s\S]*1 intervention(?!s)/);
    assert.match(text((await mount(RailAgents, { ...props, agents: [agent(2)] })).find, "[data-test=rail-agents]"), /card-42[\s\S]*2 interventions/);
    assert.equal(text((await mount(RailAgents, { ...props, agents: [] })).find, "[data-test=rail-no-agent]"), "No agent has intervened on this card yet.");
  });
});

test("the pause, the state and the filters say their words in English", async () => {
  await inLanguage("en", async () => {
    const pause = await mount(Pause, { paused: true, reason: "", since: "", busy: false, failure: "" });
    assert.equal(text(pause.find, "[data-test=card-paused]"), "Frozen");
    assert.equal(text(pause.find, "[data-test=card-resume]"), "Unfreeze");
    assert.equal(text((await mount(State, { state: "" })).find, "[data-test=card-state]"), "no state");
    assert.equal(text((await mount(Filters, { shown: "current" })).find, "[data-test=card-filters]"), "Not archivedYoursArchivedFrozen");
  });
});

test("the rail's progress and lines say their words and their gestures in English", async () => {
  const state = (s: string, status: "current" | "visited" | "never") => ({ kind: "state" as const, key: s, label: s, status, seconds: 0, visits: 2 });
  const steps = [state("Frame", "current"), { kind: "decision" as const, key: "go", decision: "go", label: "Go", status: "awaited" as const, option: "" }];
  const line = (type: string, label: string, more = {}) => ({ type, label, form: "file", version: 0, open: 0, state: "optional" as const, awaits: "" as const, verdict: null, asked: "" as const, ask: true, require: null, held: "" as const, ...more });
  const groups = [{ label: "Plan", lines: [line("plan", "The plan"), line("note", "The note", { asked: "optional", ask: false, require: { state: "b", label: "Build" } })], offers: [{ type: "report", label: "The report", form: "link" }] }];
  await inLanguage("en", async () => {
    const progress = await mount(Progress, { progress: { steps, current: steps[0] as never, rank: 1, total: 1, ended: "" } });
    assert.equal(progress.find("[data-test=card-course-progress]")!.getAttribute("aria-label"), "Progress");
    (progress.find("[data-test=card-progress-now]") as HTMLElement).click();
    await nextTick();
    assert.match(text(progress.find, "[data-test=card-progress-steps]"), /Frame×2.*Goyours/);
    const { find } = await mount(Pieces, { groups, tab: "", count: 0 });
    assert.equal(find("[data-test=card-line-plan]")!.getAttribute("aria-label"), "The plan, optional");
    assert.equal(find("[data-test=card-line-note]")!.getAttribute("aria-label"), "The note, asked for");
    assert.equal(find("[data-test=card-ask-plan]")!.getAttribute("aria-label"), "Ask for “The plan”");
    assert.equal(find("[data-test=card-require-note]")!.getAttribute("aria-label"), "Require “The note” before “Build”");
    assert.equal(find("[data-test=card-tray]")!.getAttribute("aria-label"), "Ask for one more artifact: Plan");
    assert.equal(text(find, "[data-test=card-tray-say]"), "one more artifact");
  });
});

test("what waits for the Director is said in English: the line at the foot, the bubble, and what only a session answers", async () => {
  const other = { ...WAITING, id: 16, answerable: [] };
  await inLanguage("en", async () => {
    const { find } = await mount(Waiting, { lines: [WAITING, other] });
    assert.match(text(find, "[data-test=card-waiting]"), /^A question is waiting for you\s*Answer$/);
    const [pending, session] = cardTalkAsks({ waiting: [WAITING, other], journal: [], groups: [] }, null);
    const ask = await mount(TalkAsk, { ask: pending, target: false, clock: () => Date.parse("2026-11-09T10:35:00Z") });
    assert.match(text(ask.find, "[data-test=card-ask-state]"), /Awaiting your answer for 30 min/);
    assert.equal(text(ask.find, "[data-test=card-ask-pick]"), "Answer this one");
    const aside = await mount(TalkAsk, { ask: session, target: false, clock: () => 0 });
    assert.equal(text(aside.find, "[data-test=card-ask-other]"), "A session answers; the Director has nothing to write.");
    const decisions = await mount(Decisions, { decisions: [AWAITED], busy: false, failure: "", groups: GROUPS, viewing: "framing", consequences: true });
    assert.equal(text(decisions.find, "[data-test=card-decision-on]"), "on La démo v1");
    assert.match(text(decisions.find, "[data-test=card-decision-deposit]"), /^Deposited on .* by card-1$/);
    assert.equal(text(decisions.find, "[data-test=card-decision-open]"), "Open");
    assert.match(text(decisions.find, "[data-test=card-consequences-toggle]"), /^Consequences/);
    assert.match(text(decisions.find, "[data-test=card-consequences]"), /Opens the way on\. Note optional\./);
    assert.match(text(decisions.find, "[data-test=card-consequences]"), /Goes back to the handler with the note; the verdict is asked again after a new deposit\. Note required\./);
    assert.equal(decisions.find("[data-test=card-note-validation]")!.getAttribute("placeholder"), "A note, for the handler");
    (decisions.find("[data-test=card-option-validation-fix]") as HTMLButtonElement).click();
    await nextTick();
    await nextTick();
    assert.equal(text(decisions.find, "[data-test=card-note-required-validation]"), "Note required.");
  });
});

test("the review's queue and its files count the comments in English, at 0, 1 and 2", async () => {
  const comment = (text: string) => ({ path: "core/tri.py", line: 4, side: "new" as const, text });
  await inLanguage("en", async () => {
    const none = await mount(ChangeQueue, { queue: [] });
    assert.equal(text(none.find, "[data-test=card-queue-title]"), "Review (0)");
    assert.match(text(none.find, ".card-review-queue__none"), /No comment in the review\. Nothing is sent until you click “Send the review”\./);
    const two = await mount(ChangeQueue, { queue: [comment("a"), comment("b")], sending: true });
    assert.equal(text(two.find, "[data-test=card-queue-send]"), "Sending…");
    const pending = (n: number) => mount(ChangeFiles, {
      groups: cardDiffContents(CHANGES, [SOURCE], { by: "module", filter: "", toggled: new Set(), seen: () => false, queue: Array.from({ length: n }, () => comment("q")) }).sections[0]!.groups, by: "module", selected: CHANGES[0],
    });
    assert.equal((await pending(1)).find("[data-test=card-change-pending]")!.getAttribute("title"), "1 comment in the review");
    assert.equal((await pending(2)).find("[data-test=card-change-pending]")!.getAttribute("title"), "2 comments in the review");
  });
});
