// A card's page presenters in English: the words are the catalogue's, the data (titles, names, what the agents wrote) stays as it is.
import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import { AWAITED, CHANGES, GROUPS, SOURCE, WAITING, detail } from "../../../test/fixtures.ts";
import { cardDiffContents } from "../../utils/cardDiffContents.ts";
import { cardTalkAsks } from "../../utils/cardTalk.ts";
import ChangeFiles from "./ChangeFiles.vue";
import ChangeQueue from "./ChangeQueue.vue";
import Course from "./Course.vue";
import Decisions from "./Decisions.vue";
import Filters from "./Filters.vue";
import Pause from "./Pause.vue";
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
    assert.equal(text((await mount(Filters, { shown: "current" })).find, "[data-test=card-filters]"), "ActiveYoursArchivedFrozen");
  });
});

test("the rail names its stages' status, its end and its decisions' in English", async () => {
  const stage = (id: string, status: string, more = {}) => ({ stage: id, label: id, status, seconds: 0, result: false, decisions: [], pieces: [], steps: [{ state: id, label: id, status, visits: [], seconds: 0 }], ...more });
  const decision = (status: string) => ({ decision: "go", label: "Go", status, option: "", option_label: "Yes", green: true, before: "b", opens: "b", pieces: [{ type: "demo", role: "judged" }] });
  const course = [stage("Frame", "visited"), stage("Build", "current", { decisions: [decision("awaited")] }), stage("Ship", "never", { result: true, decisions: [{ ...decision("upcoming"), decision: "ship", label: "Ship it", pieces: [] }] })];
  await inLanguage("en", async () => {
    const { find } = await mount(Course, { detail: detail({ course, outcome: "" }) });
    assert.equal(find("[data-test=card-course]")!.getAttribute("aria-label"), "The card's course");
    assert.equal(text(find, "[data-test=card-stage-Frame] .card-stage__second"), "gone through");
    assert.equal(text(find, "[data-test=card-stage-Build] .card-stage__second"), "in progress");
    assert.equal(text(find, "[data-test=card-stage-Ship] .card-stage__second"), "never reached");
    assert.match(text(find, "[data-test=card-frieze-go]"), /Go\s*awaits your decision/);
    assert.equal(text(find, "[data-test=card-frieze-ship]"), "Ship itto come");
    const done = await mount(Course, { detail: detail({ course: course.map((g) => (g.status === "current" ? g : g)), outcome: "success" }) });
    assert.equal(text(done.find, "[data-test=card-stage-Build] .card-stage__second"), "finished, succeeded");
  });
});

test("536 the rail's lines say their tags and their gestures in English", async () => {
  const shelf = (type: string, label: string) => ({ ...GROUPS[0]!.types[0]!, type, label, count: 0, versions: [], awaited: false, open: 0 });
  const course = [{ stage: "a", label: "Frame", status: "current", seconds: 0, result: false, decisions: [], pieces: [{ type: "plan", role: "free" }, { type: "note", role: "free" }, { type: "report", role: "free" }], steps: [{ state: "a", label: "Frame", status: "current", visits: [], seconds: 0 }] }] as never;
  const d = detail({ course, outcome: "", groups: [{ label: "", types: [shelf("plan", "The plan"), shelf("note", "The note")] }], demands: [{ type: "note", type_label: "The note", state: "", state_label: "", required: false, deposited: false, missing: true, always: false, description: "" }], ask_steps: [{ state: "b", label: "Build", demandable: ["note"] }], type: { artifacts: [{ id: "report", label: "The report", form: "link" }] } as never });
  await inLanguage("en", async () => {
    const { find } = await mount(Course, { detail: d });
    assert.equal(text(find, "[data-test=card-line-plan] .card-line__tag"), "optional");
    assert.equal(text(find, "[data-test=card-line-note] .card-line__tag"), "asked for");
    assert.equal(find("[data-test=card-ask-plan]")!.getAttribute("aria-label"), "Ask for “The plan”");
    assert.equal(find("[data-test=card-require-note]")!.getAttribute("aria-label"), "Require “The note” before “Build”");
    assert.equal(find("[data-test=card-tray]")!.getAttribute("aria-label"), "Ask for one more artifact: Frame");
    assert.equal(text(find, "[data-test=card-tray-say]"), "one more artifact");
  });
});

test("what waits for the Director is said in English: the line at the foot, the bubble, and what only a session answers", async () => {
  const other = { ...WAITING, id: 16, answerable: [] };
  await inLanguage("en", async () => {
    const { find } = await mount(Waiting, { lines: [WAITING, other] });
    assert.match(text(find, "[data-test=card-waiting]"), /^A question is waiting for you\s*Answer$/);
    const [pending, session] = cardTalkAsks({ waiting: [WAITING, other], journal: [], groups: [] }, null);
    const ask = await mount(TalkAsk, { ask: pending, target: false, now: Date.parse("2026-11-09T10:35:00Z") });
    assert.match(text(ask.find, "[data-test=card-ask-state]"), /Waiting for your answer · for 30 min/);
    assert.equal(text(ask.find, "[data-test=card-ask-pick]"), "Answer this one");
    const aside = await mount(TalkAsk, { ask: session, target: false, now: 0 });
    assert.equal(text(aside.find, "[data-test=card-ask-other]"), "A session answers; the Director has nothing to write.");
    const decisions = await mount(Decisions, { decisions: [AWAITED], busy: false, failure: "", groups: GROUPS, viewing: "framing", consequences: true });
    assert.equal(text(decisions.find, "[data-test=card-decision-on]"), "on La démo v1");
    assert.match(text(decisions.find, "[data-test=card-decision-deposit]"), /^Deposited on .* by card-1$/);
    assert.equal(text(decisions.find, "[data-test=card-decision-open]"), "Open");
    assert.match(text(decisions.find, "[data-test=card-consequences-toggle]"), /^Consequences/);
    assert.match(text(decisions.find, "[data-test=card-consequences]"), /Opens the way on\. Note optional\./);
    assert.match(text(decisions.find, "[data-test=card-consequences]"), /Goes back to the handler with the note; the verdict is asked again after a new deposit\. Note required\./);
    assert.equal(decisions.find("[data-test=card-note-validation]")!.getAttribute("placeholder"), "A note, for the handler");   // seen with no click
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
    assert.equal(text(none.find, "[data-test=card-queue-title]"), "Pending (0)");
    assert.match(text(none.find, ".card-review-queue__none"), /No comment queued\. Nothing is sent until you click “Send the batch”\./);
    const two = await mount(ChangeQueue, { queue: [comment("a"), comment("b")], sending: true });
    assert.equal(text(two.find, "[data-test=card-queue-send]"), "Sending…");
    const pending = (n: number) => mount(ChangeFiles, {
      groups: cardDiffContents(CHANGES, [SOURCE], { by: "module", filter: "", toggled: new Set(), seen: () => false, queue: Array.from({ length: n }, () => comment("q")) }).sections[0]!.groups, by: "module", selected: CHANGES[0],
    });
    assert.equal((await pending(1)).find("[data-test=card-change-pending]")!.getAttribute("title"), "1 comment queued");
    assert.equal((await pending(2)).find("[data-test=card-change-pending]")!.getAttribute("title"), "2 comments queued");
  });
});
