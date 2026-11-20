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
const post = (agent: string) => ({ function: "f", agents: [{ agent, weight: 1, share: 100 }] });
const entry = (id: string, more: Partial<BoardStewardState> = {}) => ({
  id, kind: id === "watch" ? "task" : "stage", state: id === "watch" ? "" : id.slice(6), post: post("board-steward"), brief: "Tu es le task steward.", after: 0, archiving: false, stalled: 15, pool: 5,
  agents: [], status: "idle", in_charge: 2, cards: [], next_card: 0, next_at: "", off_since: "2026-11-19T09:05:30Z", ...more,
}) as unknown as BoardStewardState;
const board = (more = {}) => ({ id: "flux", name: "Flux", problem: "", steward: post("lead"), watch: { pool: 5, stalled: 15 }, ...more }) as unknown as BoardView;
const flat = (el: Element): string => { const out: string[] = []; const walk = (n: Node) => { if (n.nodeType === 3) out.push(n.textContent!.trim()); else n.childNodes.forEach(walk); }; walk(el); return out.filter(Boolean).join(" "); };
const text = (find: (s: string) => Element | null, s: string) => flat(find(s)!);

test("the Veille band says in English its task steward, its stage stewards' summary and its routines, the cards agreeing at 0, 1 and 2", async () => {
  const routine = { routine: { id: "hygiene", label: "Hygiène d'architecture", every: 360, title: "T", type: "", brief: "", quota: "", places: 0 }, on: false, card: 0, last_at: "", next_at: "2026-11-19T10:12:00Z", held: "waiting", why: "" };
  const props = (n: number, more = {}) => ({ board: board(), steward: null, persona: null, waiting: 0, stewards: [entry("watch", { in_charge: n, status: "running" }), entry("stage:b")], states: [{ id: "a", label: "A" }, { id: "b", label: "B" }], routines: [routine], now: NOW, ...more });
  await inLanguage("en", async () => {
    const said = async (n: number) => text((await mount(Stewards, props(n))).find, "[data-test=board-stewards-task]");
    assert.deepEqual([await said(0), await said(1), await said(2)], ["Task Steward 0 cards in charge · threshold 15 min 0", "Task Steward 1 card in charge · threshold 15 min 1", "Task Steward 2 cards in charge · threshold 15 min 2"]);
    const { find } = await mount(Stewards, props(1));
    assert.equal(text(find, "[data-test=board-stewards-states]"), "Stage Stewards 1 state watched out of 2 1");
    assert.equal(text(find, "[data-test=board-stewards-routine-hygiene]"), "Hygiène d'architecture every 6 h · next in 12 min");
    assert.equal(find("[data-test=board-stewards-routine-hygiene] [role=img]")!.getAttribute("aria-label"), "off");
    assert.equal(find("[data-test=board-stewards]")!.getAttribute("aria-label"), "Board watch");
    const ghost = await mount(Stewards, props(1, { stewards: [], board: board({ watch: null }) }));
    assert.equal(text(ghost.find, "[data-test=board-stewards-ghost]"), "No task steward Ask the steward for a guard");
  });
});

test("a task steward's panel is in English: its title, its facts, its cards told and to tell, the brick's brief as it is", async () => {
  const seat = { id: 1, name: "task-flux-1", owner: "x", current: { id: "id-1", name: "task-flux-1", status: "running", archived: false, pending: 0 } };
  const card = (n: number, told: boolean, more = {}) => ({ card: n, title: `Carte ${n}`, since: "2026-11-19T09:36:00Z", at: "", told, kept_by: "", ...more });
  const task = entry("watch", { status: "running", agents: [seat] as never, cards: [card(53, true, { kept_by: "task-flux-1" }), card(57, false)] as never, next_card: 57, next_at: "2026-11-19T10:04:00Z" });
  const base = { open: true, board: { id: "flux", name: "Flux" }, entry: task, routine: undefined, stateLabel: "", tab: "overview", highlight: 0, now: NOW, busy: false, failure: "" };
  await inLanguage("en", async () => {
    const overview = await mount(StewardsPanel, base);
    assert.equal(overview.find("[data-slideover]")!.getAttribute("data-slideover"), "Task Steward");
    assert.equal(overview.find("[data-description]")!.textContent, "Board Flux · keeper of cards");
    assert.match(text(overview.find, "[data-test=stewards-does]"), /^Told of every card stopped without a word for more than 15 min/);
    assert.match(text(overview.find, "[data-test=stewards-holders]"), /board-steward 100%/);
    assert.match(text(overview.find, "[data-test=stewards-overview]"), /Trigger A stopped card Threshold · pool 15 min · 5 cards Status running Next due no\. 57 in 4 min In charge 2/);
    assert.match(text(overview.find, "[data-test=stewards-banner]"), /At work: task-flux-1/);
    const cards = await mount(StewardsPanel, { ...base, tab: "cards" });
    assert.match(text(cards.find, "[data-test=stewards-told]"), /no\. 53 Carte 53 stopped for 24 min · kept by task-flux-1 told/);
    assert.match(text(cards.find, "[data-test=stewards-due]"), /no\. 57 Carte 57 stopped for 24 min not told yet no\. 57 in 4 min/);
    const brief = await mount(StewardsPanel, { ...base, tab: "brief" });
    assert.equal(text(brief.find, "[data-test=stewards-brief]"), "Tu es le task steward.");   // what the brick wrote is not translated
    assert.match(text(brief.find, ".stewards-panel__brief"), /The board's file is written by its steward\. Ask the steward for a change/);
    const off = await mount(StewardsPanel, { ...base, entry: entry("watch", { status: "off" }) });
    assert.match(text(off.find, "[data-test=board-stewards-off]"), /^Suspended on this machine since 09:05/);
    assert.equal(text(off.find, "[data-test=board-stewards-switch]"), "Resume");
    const stage = await mount(StewardsPanel, { ...base, entry: entry("stage:landing", { archiving: true, status: "unborn" }), stateLabel: "Landing" });
    assert.equal(stage.find("[data-slideover]")!.getAttribute("data-slideover"), "Archivist · Landing");
    assert.match(text(stage.find, "[data-test=stewards-banner]"), /^Not born yet:/);
  });
});

test("a state's mark says in English who is told, its state's name staying the board's", async () => {
  const stage = entry("stage:landing", { after: 240, in_charge: 2, status: "running" });
  await inLanguage("en", async () => {
    const { find } = await mount(StageMark, { state: { id: "landing", label: "Atterrissage" }, steward: stage });
    assert.equal(find("[data-test=board-stage-mark]")!.getAttribute("title"), "Stage Steward of the state “Atterrissage”: told of every card that enters it and stays there 4 h. Open its panel.");
    assert.match(text(find, "[data-test=board-stage-mark]"), /after 4 h 2 in charge/);
    assert.equal(text((await mount(StageMark, { state: { id: "landing", label: "A" }, steward: undefined })).find, "[data-test=board-stage-none]"), "no watch");
    const off = await mount(StageMark, { state: { id: "landing", label: "A" }, steward: entry("stage:landing", { status: "off", archiving: true }) });
    assert.equal(off.find("[data-test=board-stage-mark]")!.getAttribute("title"), "Archivist of the state “A”: suspended since 09:05. Open its panel.");
  });
});

test("the steward's pill says in English what a click does and how many are waiting, agreeing at 1 and 2", async () => {
  await inLanguage("en", async () => {
    const waiting = async (n: number) => text((await mount(StewardPill, { board: board(), steward: null, waiting: n })).find, "[data-test=board-steward-waiting]");
    assert.deepEqual([await waiting(1), await waiting(2)], ["1 is waiting", "2 are waiting"]);
    const { find } = await mount(StewardPill, { board: board(), steward: null, waiting: 0 });
    assert.equal(find("[data-test=board-steward-pill]")!.getAttribute("title"), "Start the Steward of the board Flux");
    assert.match(text(find, "[data-test=board-steward-pill]"), /Steward to start/);
  });
});

test("the conversations with the Steward are listed in English", async () => {
  const talk = (more = {}) => ({ name: "c-1", title: "Où en est-on ?", archived: false, due: true, cost_usd: 0.5, current: null, ...more });
  await inLanguage("en", async () => {
    const { find, findAll } = await mount(Talks, { conversations: [talk(), talk({ name: "c-2", archived: true, due: false })], selected: "c-1", fresh: false, archived: true });
    assert.equal(find("[data-test=board-talks]")!.getAttribute("aria-label"), "Conversations with the Steward");
    assert.equal(text(find, "[data-test=board-talk-new]"), "New conversation");
    assert.match(text(find, ".board-talks__archived"), /Archived/);
    assert.equal(text(find, "[data-test=board-talk-full]"), "full");
    assert.equal(find("[data-test=board-talk-archive]")!.getAttribute("aria-label"), "Archive c-1");
    assert.match(findAll("[data-test=board-talk-row]")[1]!.textContent!, /archived/);
  });
});
