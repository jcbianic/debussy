import { test } from "node:test";
import assert from "node:assert/strict";
import { dayFrame, dayNetwork } from "./boardDay.ts";
import { dayLine as line, dayCall as call, DAY, BOARDS } from "../test/day.ts";

const link = (url: string) => ({ role: "attaches" as const, file: { name: "x", label: "un lien", image: false, url, form: "link" } });
const file = (label: string, form = "file") => ({ role: "attaches" as const, file: { name: "x.md", label, image: false, url: "", form } });
const paths = (lines: ReturnType<typeof line>[]) => dayNetwork(DAY, lines, BOARDS).exchanges.map((e) => e.path);

test("a line goes from the agent who plays it to its card, grouped under its board", () => {
  const net = dayNetwork(DAY, [line(1)], BOARDS);
  assert.deepEqual(net.exchanges.map((e) => [e.path, e.kind, e.n, e.i]), [[["a:ada", "c:1"], "says", 1, 0]]);
  assert.deepEqual(net.nodes.map((n) => [n.id, n.group, n.name, n.from]), [["a:ada", "a", "Ada", "*"], ["c:1", "b:forge", "1", "a:ada"]]);
  assert.deepEqual(net.groups.map((g) => [g.id, g.name, g.hue]), [["b:forge", "Forge", "teal"]]);
  assert.deepEqual(net.minutes, ["09:00"]);
});

test("sessions of one agent are one node; with no player the author itself is, under its name; the engine is Debussy", () => {
  const net = dayNetwork(DAY, [
    line(1), line(2, { actor: "s2" }), line(3, { actor: "s9", actor_name: "libre.1", player: "", player_name: "" }),
    line(4, { actor: "engine:sweep", actor_name: "engine:sweep", player: "", player_name: "" }),
  ], BOARDS);
  assert.deepEqual(net.nodes.filter((n) => n.type === "a").map((n) => [n.id, n.name, n.director]), [["a:ada", "Ada", false], ["a:s9", "libre.1", false]]);
  assert.deepEqual(net.exchanges.at(-1)!.path, ["*", "c:1"]);
});

test("a Director is one, anonymous or named, and is no agent in the counts", () => {
  const net = dayNetwork(DAY, [line(1, { actor: "director:alice", actor_name: "alice", player: "" })], BOARDS);
  assert.equal(net.nodes[0]!.director, true);
  assert.equal(dayFrame(net, 0).facts.agents, 0);
});

test("a line of a board goes to the board's group", () => {
  const net = dayNetwork(DAY, [line(1, { owner: "board:forge", parent: "", owner_name: "Forge" })], BOARDS);
  assert.deepEqual(net.exchanges[0]!.path, ["a:ada", "b:forge"]);
  assert.deepEqual(net.groups.map((g) => g.id), ["b:forge"]);
});

test("a deposit goes on to the form of its artifact: every capture is one node, a plain file is named by its type", () => {
  assert.deepEqual(paths([line(1, file("la revue (détaillée)")), line(2, file("captures d'écran", "captures")), line(3, file("captures avant", "captures"))]),
    [["a:ada", "c:1", "f:revue"], ["a:ada", "c:1", "f:captures"]]);
  const net = dayNetwork(DAY, [line(1, file("la revue (détaillée)")), line(2, file("captures d'écran", "captures"))], BOARDS);
  assert.deepEqual(net.nodes.filter((n) => n.type === "f").map((n) => [n.name, n.from]), [["revue", "c:1"], ["captures d'écran", "c:1"]]);
});

test("a link to GitHub goes to its repository, a pull request among them; another site is a node of its own", () => {
  const net = dayNetwork(DAY, [
    line(1, link("https://github.com/acme/forge/pull/7")), line(2, link("https://github.com/acme/forge/issues/3")),
    line(3, link("https://www.notion.so/Plan-abc")),
  ], BOARDS);
  assert.deepEqual(net.exchanges.map((e) => [e.path.at(-1), e.kind]), [["r:acme/forge", "pr"], ["r:acme/forge", "attaches"], ["r:notion.so", "attaches"]]);
  assert.deepEqual(net.nodes.filter((n) => n.type === "r").map((n) => [n.name, n.title]), [["forge", "acme/forge"], ["Notion", "notion.so"]]);
  assert.deepEqual(dayFrame(net, 0).facts, { lines: 3, cards: 1, agents: 1, artifacts: 3, prs: 1, skills: 0, mcp: 0 });
});

test("lines of one minute, one author, one card and one shape are one exchange that keeps their number", () => {
  const net = dayNetwork(DAY, [line(1), line(2), line(3, { at: `${DAY}T09:01:00Z` })], BOARDS);
  assert.deepEqual(net.exchanges.map((e) => [e.i, e.n]), [[0, 2], [1, 1]]);
  assert.equal(dayFrame(net, 1).facts.lines, 3);
});

test("a delivered card is ticked, and loses its tick when it leaves again", () => {
  const net = dayNetwork(DAY, [
    line(1, { role: "moves", state_end: "success" }), line(2, { at: `${DAY}T09:05:00Z`, role: "moves" }),
  ], BOARDS);
  assert.deepEqual([...dayFrame(net, 0).done], ["c:1"]);
  assert.deepEqual([...dayFrame(net, 1).done], []);
});

test("a frame holds what happened up to its minute, and lights what that minute touched", () => {
  const net = dayNetwork(DAY, [line(1), line(2, { at: `${DAY}T10:00:00Z`, owner: "card:2" })], BOARDS);
  assert.deepEqual([...dayFrame(net, 0).lit], ["a:ada", "c:1"]);
  assert.deepEqual([...dayFrame(net, 1).lit], ["a:ada", "c:2"]);
  assert.deepEqual(dayFrame(net, 1).count, { "a:ada": 2, "c:1": 1, "c:2": 1 });
});

test("only the lines of the day are read, in the order of their times", () => {
  const net = dayNetwork(DAY, [line(2, { at: `${DAY}T11:00:00Z`, owner: "card:2" }), line(1), line(3, { at: "2027-01-01T00:00:00Z" })], BOARDS);
  assert.deepEqual(net.minutes, ["09:00", "11:00"]);
});

test("a board keeps its colour while it is free, else takes the first free one; past five they are shared", () => {
  const boards = ["violet", "violet", "pink", "", "red", "teal", "orange"].map((color, k) => ({ id: `b${k}`, name: "", color }));
  const net = dayNetwork(DAY, [...boards.map((b, k) => line(k + 1, { owner: `board:${b.id}` })), line(9, { owner: "board:removed" })], boards);
  assert.deepEqual(net.groups.map((g) => g.hue), ["violet", "teal", "orange", "green", "red", "teal", "orange", "gone"]);
});

test("with no MCP call there is no group of them; a server and its group are born at the minute of its first call", () => {
  const without = dayNetwork(DAY, [line(1)], BOARDS, [call({ skills: { tdd: 1 } })]);
  assert.deepEqual(without.groups.map((g) => g.id), ["b:forge", "s"]);
  const net = dayNetwork(DAY, [line(1)], BOARDS, [call({ at: `${DAY}T09:07:30Z`, servers: { github: 3 } })]);
  assert.deepEqual(net.minutes, ["09:00", "09:07"]);
  assert.deepEqual(net.groups.filter((g) => g.type === "m").map((g) => [g.hue, g.born]), [["ink3", 1]]);
  assert.deepEqual(net.nodes.filter((n) => n.type === "m").map((n) => [n.id, n.group, n.born, n.from]), [["m:github", "m", 1, "a:ada"]]);
});

test("a skill goes to the agent who loads it, an agent to the server they call; neither is a line of the journal", () => {
  const net = dayNetwork(DAY, [line(1)], BOARDS, [
    call({ skills: { "debussy:tdd": 2 }, servers: { github: 3 } }), call({ at: `${DAY}T09:00:40Z`, skills: { "debussy:tdd": 1 } }),
    call({ player: "bo", player_name: "Bo", at: "2027-01-01T00:00:00Z", skills: { tdd: 1 } }),
  ]);
  assert.deepEqual(net.exchanges.slice(1).map((e) => [e.path, e.kind, e.n, e.lines.length]), [[["s:debussy:tdd", "a:ada"], "skill", 3, 0], [["a:ada", "m:github"], "mcp", 3, 0]]);
  const f = dayFrame(net, 0);
  assert.deepEqual(f.facts, { lines: 1, cards: 1, agents: 1, artifacts: 0, prs: 0, skills: 1, mcp: 3 });
  assert.deepEqual([f.count["a:ada"], f.count["s:debussy:tdd"], f.count["m:github"]], [1, 3, 3]);
  assert.equal(f.lit.has("s:debussy:tdd") && f.lit.has("m:github"), true);
});
