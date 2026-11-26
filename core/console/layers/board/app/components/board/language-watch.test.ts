// The Veille and the Steward's panels in English: the words are the catalogue's, the plurals agree, the brick's own words stay as they came.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import type { BoardStewardState } from "../../utils/boardStewards.ts";
import type { BoardView } from "../../utils/boards.ts";
import Stewards from "./Stewards.vue";
import StewardsPanel from "./StewardsPanel.vue";
import StageMark from "./StageMark.vue";
import StewardPill from "./StewardPill.vue";
import Talks from "./Talks.vue";

const NOW = Date.parse("2026-11-19T10:00:00Z");
const post = (agent: string) => ({ function: "f", agents: [{ agent, agent_name: agent, weight: 1, share: 100 }] });
const entry = (id: string, more: Partial<BoardStewardState> = {}) => ({
  id, kind: id === "watch" ? "task" : "stage", state: id === "watch" ? "" : id.slice(6), post: post("board-steward"), brief: "Tu es le task steward.", after: 0, archiving: false, stalled: 15, pool: 5,
  agents: [], keepers: [], handled: [], reliefs: [], reliefs_out: 0, held: 0, cost_usd: 0, status: "idle", in_charge: 2, cards: [], next_card: 0, next_at: "", off_since: "2026-11-19T09:05:30Z", ...more,
}) as unknown as BoardStewardState;
const board = (more = {}) => ({ id: "flux", name: "Flux", problem: "", steward: post("lead"), watch: { pool: 5, stalled: 15 }, ...more }) as unknown as BoardView;
const flat = (el: Element): string => { const out: string[] = []; const walk = (n: Node) => { if (n.nodeType === 3) out.push(n.textContent!.trim()); else n.childNodes.forEach(walk); }; walk(el); return out.filter(Boolean).join(" "); };
const text = (find: (s: string) => Element | null, s: string) => flat(find(s)!);

test("the Veille says in English its task steward, its watched states and its guard, the cards agreeing at 0, 1 and 2", async () => {
  const props = (n: number, more = {}) => ({ board: board(), stewards: [entry("watch", { in_charge: n, status: "running" }), entry("stage:b")], states: [{ id: "a", label: "A" }, { id: "b", label: "B" }], routines: [], now: NOW, watch: null, recruits: [], atWork: null, busy: false, failure: "", ...more });
  await inLanguage("en", async () => {
    const said = async (n: number) => text((await mount(Stewards, props(n))).find, "[data-test=board-stewards-task]");
    assert.deepEqual([await said(0), await said(1), await said(2)], ["Task Steward 0 cards in charge · threshold 15 min", "Task Steward 1 card in charge · threshold 15 min", "Task Steward 2 cards in charge · threshold 15 min"]);
    const { find } = await mount(Stewards, props(1));
    assert.equal(find("[data-test=board-stewards]")!.getAttribute("aria-label"), "Board watch");
    assert.match(text(find, "[data-test=board-veille-states]"), /^Watched states/);
    const none = await mount(Stewards, props(1, { stewards: [] }));
    assert.equal(text(none.find, "[data-test=board-veille-none]"), "No watched state out of 2.");
    const ghost = await mount(Stewards, props(1, { stewards: [], board: board({ watch: null }) }));
    assert.equal(text(ghost.find, "[data-test=board-stewards-ghost]"), "No task steward Ask the steward for a guard");
    const watch = { keepers: [{ name: "task-1", cost_usd: 0.4, cards: [{ id: 3, title: "Garde", state: "doing", since: "2026-11-10T10:00:00Z", told_at: "", n: 0, tries: 2, asks: true }] }], unsaid: [4, 5] };
    const kept = await mount(Stewards, props(1, { watch }));
    assert.match(text(kept.find, "[data-test=board-watch-card]"), /doing · stopped since[\s\S]*not reported yet · the Director is being asked/);
    assert.equal(text(kept.find, "[data-test=board-watch-unsaid]"), "2 cards stopped, not reported yet");
  });
});

test("a steward's panel is in English: its title, its status, its rule and its queue, the brick's brief as it is", async () => {
  const card = (n: number, told: boolean) => ({ card: n, title: `Carte ${n}`, since: "2026-11-19T09:36:00Z", at: "2026-11-19T10:04:00Z", told, kept_by: "" });
  const task = entry("watch", { status: "running", cards: [card(57, false)] as never, next_card: 57, next_at: "2026-11-19T10:04:00Z" });
  const base = { open: true, view: "activity", message: "", reason: "", relievedKeeper: "", board: { id: "flux", name: "Flux" }, entry: task, routine: undefined, stateLabel: "", states: [], keeper: "", target: undefined, session: null, run: null, chat: null, draft: false, now: NOW, busy: false, failure: "", saying: false, sayFailure: "", asking: "", relief: null };
  await inLanguage("en", async () => {
    const panel = await mount(StewardsPanel, base);
    assert.equal(panel.find("[data-slideover]")!.getAttribute("data-slideover"), "Task Steward");
    assert.equal(panel.find("[data-description]")!.textContent, "Board Flux · task steward");
    assert.equal(text(panel.find, "[data-test=steward-view]").includes("Activity"), true);
    assert.match(text(panel.find, "[data-test=stewards-status]"), /running/);
    assert.match(text(panel.find, "[data-test=steward-line]"), /Its queue[\s\S]*Upcoming[\s\S]*no\. 57/);
    assert.match(text(panel.find, "[data-test=stewards-does]"), /^Told of every card stopped without a word for more than 15 min/);
    assert.match(text(panel.find, "[data-test=steward-rule]"), /Its rule/);
    const off = await mount(StewardsPanel, { ...base, entry: entry("watch", { status: "off" }) });
    assert.match(text(off.find, "[data-test=steward-now]"), /^Suspended since 09:05, on this machine/);
    const stage = await mount(StewardsPanel, { ...base, entry: entry("stage:landing", { archiving: true, status: "unborn" }), stateLabel: "Landing" });
    assert.equal(stage.find("[data-slideover]")!.getAttribute("data-slideover"), "Archivist · Landing");
    assert.match(text(stage.find, "[data-test=steward-now]"), /^Not born yet/);
  });
});

test("a state's mark says in English who is told, its state's name staying the board's", async () => {
  const stage = entry("stage:landing", { after: 240, in_charge: 2, status: "running" });
  await inLanguage("en", async () => {
    const { find } = await mount(StageMark, { state: { id: "landing", label: "Atterrissage" }, steward: stage });
    assert.equal(find("[data-test=board-stage-mark]")!.getAttribute("title"), "Stage Steward of the state “Atterrissage” (board-steward): told of every card that enters it and stays there 4 h. Open its panel.");
    assert.match(text(find, "[data-test=board-stage-mark]"), /after 4 h 2 in charge/);
    const off = await mount(StageMark, { state: { id: "landing", label: "A" }, steward: entry("stage:landing", { status: "off", archiving: true }) });
    assert.equal(off.find("[data-test=board-stage-mark]")!.getAttribute("title"), "Archivist of the state “A” (board-steward): suspended since 09:05. Open its panel.");
  });
});

test("the steward's pill says in English what a click does and its two counters in the tooltip, agreeing at 1 and 2", async () => {
  await inLanguage("en", async () => {
    const tally = async (open: number, yours: number) => (await mount(StewardPill, { board: board(), steward: null, tally: { open, yours } })).find;
    const title = async (open: number, yours: number, k: string) => (await tally(open, yours))(`[data-test=board-steward-${k}]`)!.getAttribute("title");
    assert.deepEqual([await title(1, 0, "open"), await title(2, 0, "open")], ["1 open conversation", "2 open conversations"]);
    assert.equal(await title(2, 2, "yours"), "2 conversations for you");
    assert.equal(text(await tally(2, 2), "[data-test=board-steward-yours] .sr-only"), "2 conversations for you");
    const find = await tally(0, 0);
    assert.equal(find("[data-test=board-steward-pill]")!.getAttribute("title"), "Start the board's Board Steward, Flux");
    assert.match(text(find, "[data-test=board-steward-pill]"), /Steward to start/);
  });
});

test("the conversations with the Steward are listed in English", async () => {
  const talk = (more = {}) => ({ name: "c-1", title: "Où en est-on ?", archived: false, due: true, cost_usd: 0.5, current: null, ...more });
  await inLanguage("en", async () => {
    const { find, findAll } = await mount(Talks, { tally: { open: 3, yours: 2 }, conversations: [talk(), talk({ name: "c-2", archived: true, due: false, outcome: "done" }), talk({ name: "c-3", archived: true, due: false, outcome: "dropped" }), talk({ name: "c-4", archived: true, due: false })], selected: "c-1", fresh: false, archived: true });
    assert.equal(find("[data-test=board-talks]")!.getAttribute("aria-label"), "Conversations with the Steward");
    assert.equal(text(find, "[data-test=board-talk-new]"), "New conversation");
    assert.match(text(find, ".board-talks__archived"), /Archived/);
    assert.equal(find("[data-test=board-talks-open]")!.getAttribute("title"), "3 open conversations");
    assert.equal(text(find, "[data-test=board-talks-yours] .sr-only"), "2 conversations for you");
    assert.equal(text(find, "[data-test=board-talk-full]"), "full");
    assert.equal(find("[data-test=board-talk-done]")!.getAttribute("aria-label"), "Done c-1");
    assert.equal(find("[data-test=board-talk-done]")!.getAttribute("title"), "Done");
    assert.equal(find("[data-test=board-talk-dropped]")!.getAttribute("title"), "Dropped");
    assert.equal(find("[data-test=board-talk-dropped]")!.getAttribute("aria-label"), "Dropped c-1");
    assert.deepEqual([1, 2, 3].map((i) => findAll("[data-test=board-talk-row]")[i]!.querySelector(".board-talks__tag")!.textContent!.trim()), ["Done", "Dropped", "Archived"]);
  });
});
