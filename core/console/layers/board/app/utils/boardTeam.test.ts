import { test } from "node:test";
import assert from "node:assert/strict";
import type { BoardConversation, BoardWatch } from "./boardTeam.ts";
import { boardAgentPresence, boardConversationTitle, boardWatchByCard, boardRecentConversations, boardDrawnConversations, boardStewardTally, boardRecruitPills, boardHeadOf, boardRecruitText, boardTalkContext, boardTalkTitle, boardRecruitSub, boardWatchOf, boardPresence, boardFaceOf, BOARD_PRESENCE, boardPresenceText, boardPeekCards, BOARD_PEEK_CARDS, boardAgentTab } from "./boardTeam.ts";
import { tongueOf } from "../../../../test/i18n.ts";
import { BOARD } from "../../test/fixtures.ts";
const FR_TONGUE = tongueOf("fr");

const conversation = (name: string, born_at: string, archived = false) => ({ name, born_at, archived }) as BoardConversation;

test("the rail lists a board's three most recent conversations that are not archived, in the order the brick gave them", () => {
  const all = [conversation("a", "4"), conversation("b", "3", true), conversation("c", "2"), conversation("d", "1"), conversation("e", "0")];
  assert.deepEqual(boardRecentConversations(all).map((c) => c.name), ["a", "c", "d"]);
  assert.deepEqual(boardRecentConversations([]), []);
});

const recruit = (agent: string) => ({ agent, agent_name: agent.toUpperCase(), posts: ["P"], department: "", working: false, awaits: false, has_face: false, cards: 0, reliefs: 0 });

test("the header draws the steward apart, then five faces, and folds the rest into +N; without a steward, five faces", () => {
  const all = ["ravel", "satie", "lucie", "faure", "bizet", "cage", "debussy"].map((a) => recruit(a));
  const pills = boardRecruitPills(all, "ravel");
  assert.equal(pills.steward?.agent, "ravel");   // the steward is apart, first
  assert.deepEqual(pills.shown.map((r) => r.agent), ["satie", "lucie", "faure", "bizet", "cage"]);   // then five faces
  assert.deepEqual(pills.more.map((r) => r.agent), ["debussy"]);   // 7 recruits: N = 1
  assert.deepEqual(boardRecruitPills(all.slice(0, 6), "ravel").more, []);   // 6 recruits: the steward and five faces, no +N
  const none = boardRecruitPills(all, undefined);
  assert.equal(none.steward, undefined);
  assert.deepEqual(none.shown.map((r) => r.agent), ["ravel", "satie", "lucie", "faure", "bizet"]);
  const alone = boardRecruitPills([all[0]!], "ravel");
  assert.deepEqual([alone.steward, alone.shown, alone.more], [all[0], [], []]);   // the steward alone
});

test("an agent is at work when the board says so, quiet otherwise, and says nothing while the board cannot say (an unreadable definition)", () => {
  assert.equal(boardPresence(["ravel"], "ravel"), "working");
  assert.equal(boardPresence(["ravel"], "satie"), "quiet");
  assert.equal(boardPresence(null, "ravel"), undefined);
  assert.deepEqual(BOARD_PRESENCE, { working: "board.presence.working", quiet: "board.presence.quiet" });
  assert.equal(boardPresenceText("working", FR_TONGUE), "au travail");
  assert.equal(boardPresenceText(undefined, FR_TONGUE), "");
});

test("the head of a board is the holder of its steward's post, none without one; a recruit's face says whom a click talks to", () => {
  const held = (agent: string) => ({ function: "board-steward", agent, agent_name: agent, tunable: false });
  assert.equal(boardHeadOf({ ...BOARD, steward: held("ravel") }), "ravel");
  assert.equal(boardHeadOf({ ...BOARD, steward: undefined } as never), undefined);
  assert.equal(boardRecruitText(recruit("ravel"), undefined, FR_TONGUE), "Parler à RAVEL");
  assert.equal(boardRecruitText(recruit("ravel"), "quiet", FR_TONGUE), "Parler à RAVEL (au repos)");
  assert.equal(boardRecruitText({ ...recruit("ravel"), awaits: true }, "working", FR_TONGUE), "Parler à RAVEL (au travail) : vous attend");   // a conversation waits for the Director
});

test("393:C3 a recruit's face says its title after its name, and nothing more without one", () => {
  assert.equal(boardRecruitText({ ...recruit("ravel"), title: "Product Owner" }, "quiet", FR_TONGUE), "Parler à RAVEL, Product Owner (au repos)");
  assert.equal(boardRecruitText({ ...recruit("ravel"), title: "" }, "quiet", FR_TONGUE), "Parler à RAVEL (au repos)");
});

test("a recruit's subtitle is its posts, or its department when it holds none, or nothing; the brick's order is kept", () => {
  assert.equal(boardRecruitSub({ posts: ["A", "B"], department: "Tech" }), "A, B");
  assert.equal(boardRecruitSub({ posts: [], department: "Design" }), "Design");
  assert.equal(boardRecruitSub({ posts: [], department: "" }), "");
  const team = ["farrenc", "ravel", "chopin", "cage", "bach", "satie", "lucie", "faure"].map((a) => recruit(a));   // not alphabetical: no sort
  assert.deepEqual(boardRecruitPills(team, "farrenc").shown.map((r) => r.agent), ["ravel", "chopin", "cage", "bach", "satie"]);
  assert.deepEqual(boardRecruitPills(team, "farrenc").more.map((r) => r.agent), ["lucie", "faure"]);
});

test("a recruit's panel says who and where, and the rights in the brick's word", () => {
  assert.equal(boardTalkTitle("Farrenc", "debussy"), "Farrenc · debussy");
  assert.equal(boardTalkContext("declared", FR_TONGUE), "Voit les cartes et l'équipe du board · lecture seule déclarée");
  assert.equal(boardTalkContext("real", FR_TONGUE), "Voit les cartes et l'équipe du board · lecture seule");
});

test("the watch's cards are found by number, each with its keeper and its round", () => {
  const w: BoardWatch = { board: "flux", unsaid: [], stopped: 1, keepers: [
    { name: "task-flux-1", session: "", status: "", cost_usd: 0, last_said: "", last_card: 4, cards: [{ id: 4, title: "A", state: "build", since: "", told_at: "2026-11-19T14:52:00Z", n: 1, tries: 2, asks: false }] },
  ] };
  assert.deepEqual(boardWatchByCard(w), { 4: { keeper: "task-flux-1", told_at: "2026-11-19T14:52:00Z", n: 1, tries: 2 } });
  assert.deepEqual(boardWatchByCard(null), {});
});

test("the face of an agent is read from the recruits, none when it is no recruit", () => {
  const recruits = [{ agent: "ravel", agent_name: "Ravel", has_face: true }] as unknown as Parameters<typeof boardFaceOf>[0];
  assert.deepEqual(boardFaceOf(recruits, "ravel"), { id: "ravel", name: "Ravel", has_face: true });
  assert.equal(boardFaceOf(recruits, "satie"), undefined);
});

test("the watch is read from the stewards: the post `watch`, its keepers and the brick's figures, never counted from its cards", () => {
  const keepers = [{ name: "task-flux-1", session: "", status: "", cost_usd: 0, last_said: "", last_card: 0, cards: [] }];
  const stewards = { board: "flux", stewards: [
    { id: "stage:landing", keepers: [], cards: [{ card: 2, told: false }], unsaid: [], stopped: 0 },
    { id: "watch", keepers, cards: [{ card: 4, told: true }, { card: 9, told: false }, { card: 11, told: false }], unsaid: [9], stopped: 1 },
  ] } as unknown as Parameters<typeof boardWatchOf>[0];
  assert.deepEqual(boardWatchOf(stewards), { board: "flux", keepers, unsaid: [9], stopped: 1 });   // 11 is not due yet: the brick says so
  assert.equal(boardWatchOf({ board: "flux", stewards: [] }), null);
  assert.equal(boardWatchOf(null), null);
});

test("a conversation is shown by its current session's title, or by its own when the session is not read", () => {
  const talk = (title: string, current: { title: string } | null) => ({ title, current }) as unknown as BoardConversation;
  assert.equal(boardConversationTitle(talk("Steward du board X", { title: "Les cartes bloquées" })), "Les cartes bloquées");
  assert.equal(boardConversationTitle(talk("Steward du board X", { title: "" })), "Steward du board X");
  assert.equal(boardConversationTitle(talk("Steward du board X", null)), "Steward du board X");
});

test("the tally counts the open conversations and those for the Director: the archived never, one with no session only open", () => {
  const c = (archived: boolean, current: unknown) => ({ name: "x", archived, current }) as unknown as BoardConversation;
  const awaiting = { awaits: true };
  const all = [c(false, awaiting), c(false, awaiting), c(false, { awaits: false }), c(true, awaiting), c(false, null)];
  assert.deepEqual(boardStewardTally(all), { open: 4, yours: 2 });
  assert.deepEqual(boardStewardTally([]), { open: 0, yours: 0 });
});

test("the conversations drawn: the archived ones only when asked, the order kept", () => {
  const all = [{ name: "a", archived: false }, { name: "b", archived: true }, { name: "c", archived: false }] as never[];
  assert.deepEqual(boardDrawnConversations(all, false).map((c) => c.name), ["a", "c"]);
  assert.deepEqual(boardDrawnConversations(all, true).map((c) => c.name), ["a", "b", "c"]);
});

test("boardPeekCards: the peek shows at most five cards, then how many more", () => {
  const card = (id: number) => ({ id, title: `T${id}`, state: "todo", state_label: "À faire", working: false });
  const two = boardPeekCards([card(1), card(2)]);
  assert.deepEqual(two.shown.map((c) => c.id), [1, 2]);
  assert.equal(two.rest, 0);
  const seven = boardPeekCards([1, 2, 3, 4, 5, 6, 7].map(card));
  assert.deepEqual(seven.shown.map((c) => c.id), [1, 2, 3, 4, 5]);
  assert.equal(seven.rest, 2);
  assert.equal(BOARD_PEEK_CARDS, 5);
});

test("boardAgentTab: an agent a conversation waits on opens on « Conversation », any other on « En cours »", () => {
  assert.equal(boardAgentTab({ awaits: true }), "talk");
  assert.equal(boardAgentTab({ awaits: false }), "work");
});

test("a steward's state on the configuration page is read from the team: at work when it works, at rest when it does not, none while the team does not list it", () => {
  const team = [{ agent: "ravel", working: true }, { agent: "satie", working: false }];
  assert.equal(boardAgentPresence(team, "ravel"), "working");
  assert.equal(boardAgentPresence(team, "satie"), "quiet");
  assert.equal(boardAgentPresence(team, "faure"), undefined);
  assert.equal(boardAgentPresence([], "ravel"), undefined);
  assert.equal(boardAgentPresence(team, ""), undefined);
});
