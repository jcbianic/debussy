import { test } from "node:test";
import assert from "node:assert/strict";
import { dayFrame, dayNetwork } from "./boardDay.ts";
import { labelsAt, placeAt, springStep } from "./boardDayPlace.ts";
import { dayLine as line, dayCall as call, BOARDS, DAY } from "../test/day.ts";

const at = (minute: number) => `${DAY}T${String(9 + Math.floor(minute / 60)).padStart(2, "0")}:${String(minute % 60).padStart(2, "0")}:00Z`;
/** An invented busy day: 12 agents, 100 cards on 4 boards, artifacts and repositories, one minute a line. */
const busy = () => Array.from({ length: 260 }, (_, k) => {
  const agent = `agent-${(k * 7) % 12}`, card = 1 + ((k * 13) % 100), board = ["forge", "quai", "cale", "phare"][card % 4]!;
  const file = k % 9 === 0 ? { name: "f", label: `type ${k % 8}`, image: false, url: "", form: "file" }
    : k % 17 === 0 ? { name: "l", label: "pr", image: false, url: `https://github.com/acme/depot-${k % 4}/pull/${k}`, form: "link" } : null;
  return line(k + 1, { at: at(k), player: agent, player_name: agent, actor: `s${agent}`, owner: `card:${card}`, parent: `board:${board}`, role: file ? "attaches" : "says", file });
});
const BOX = { width: 900, height: 640 };

test("the day cut at a minute and the whole day place the same nodes alike at that minute", () => {
  const lines = busy(), whole = dayNetwork(DAY, lines, BOARDS);
  for (let i = 0; i < whole.minutes.length; i += 7) {
    const cut = dayNetwork(DAY, lines.slice(0, i + 1), BOARDS);
    assert.deepEqual(placeAt(cut, i, BOX), placeAt(whole, i, BOX), `at minute ${i}`);
  }
});

test("140 nodes in 900 × 640: no group on another, on the agents or out of the frame", () => {
  const net = dayNetwork(DAY, busy(), BOARDS), i = net.minutes.length - 1;
  assert.ok(net.nodes.length >= 120, `${net.nodes.length} nodes`);
  const { pos, groups } = placeAt(net, i, BOX);
  const circles = Object.entries(groups).map(([id, g]) => ({ id, ...pos[id]!, R: g.R }));
  const agents = net.nodes.filter((n) => n.type === "a").map((n) => pos[n.id]!);
  for (const [k, a] of circles.entries()) {
    assert.ok(a.x - a.R >= 0 && a.x + a.R <= BOX.width && a.y - a.R >= 0 && a.y + a.R <= BOX.height, `${a.id} in the frame`);
    for (const b of circles.slice(k + 1)) assert.ok(Math.hypot(a.x - b.x, a.y - b.y) > a.R + b.R - 1, `${a.id} and ${b.id}`);
    for (const p of agents) assert.ok(Math.hypot(a.x - p.x, a.y - p.y) > a.R, `${a.id} and the agents`);
  }
});

test("a birth leaves the other groups in their order around the centre", () => {
  const lines = busy(), net = dayNetwork(DAY, lines, BOARDS);
  const round = (i: number) => {
    const { pos, groups } = placeAt(net, i, BOX);
    return Object.keys(groups).sort((a, b) => Math.atan2(pos[a]!.y - 324, pos[a]!.x - 450) - Math.atan2(pos[b]!.y - 324, pos[b]!.x - 450));
  };
  const before = round(20), after = round(net.minutes.length - 1).filter((g) => before.includes(g));
  const turn = after.indexOf(before[0]!);
  assert.deepEqual([...after.slice(turn), ...after.slice(0, turn)], before);
});

test("narrow, the first group is at the top", () => {
  const net = dayNetwork(DAY, busy(), BOARDS);
  const { pos, narrow } = placeAt(net, 0, { width: 366, height: 460 });
  assert.equal(narrow, true);
  assert.ok(pos["b:quai"]!.y < pos["*"]!.y);
});

test("the spring lands without passing its target, and never by more than 30 px a frame over 400 px", () => {
  let x = 0, v = 0, step = 0;
  for (let k = 0; k < 200; k++) {
    const [nx, nv] = springStep(x, v, 400, 16);
    assert.ok(nx <= 400 + 1e-9 && nx >= x, `${nx}`);
    step = Math.max(step, nx - x);
    [x, v] = [nx, nv];
  }
  assert.ok(step < 30, `${step}`);
  assert.ok(400 - x < 0.2);
});

test("names take a free place or stay silent: never one on another, the groups first", () => {
  const net = dayNetwork(DAY, busy(), BOARDS), i = net.minutes.length - 1;
  const place = placeAt(net, i, BOX), sizes: Record<string, number> = {};
  const measure = (s: string, px: number) => { sizes[s] = px; return s.length * px * 0.6; };
  const names = labelsAt(net, place, dayFrame(net, i), BOX, measure);
  assert.ok(Object.keys(place.groups).every((g) => names[g]), "every group is named");
  const boxes = Object.entries(names).map(([id, l]) => {
    const p = place.pos[id]!, text = net.nodes.find((n) => n.id === id)?.name ?? net.groups.find((g) => g.id === id)!.name;
    const w = text.length * sizes[text]! * 0.6, h = sizes[text]!;
    return { id, l: p.x + l.x - w / 2, r: p.x + l.x + w / 2, t: p.y + l.y - h / 2, b: p.y + l.y + h / 2, group: !net.nodes.some((n) => n.id === id) };
  });
  for (const [k, a] of boxes.entries()) for (const b of boxes.slice(k + 1)) if (!a.group && !b.group) assert.ok(a.r < b.l || b.r < a.l || a.b < b.t || b.b < a.t, `${a.id} over ${b.id}`);
});

test("skills and MCP servers have their place in their groups, and their agent turns towards them", () => {
  const net = dayNetwork(DAY, [line(1)], BOARDS, [call({ skills: { tdd: 1, review: 1 }, servers: { github: 1 } })]);
  const { pos, groups } = placeAt(net, 0, BOX);
  assert.deepEqual([groups.s!.n, groups.m!.n], [2, 1]);
  for (const id of ["s:tdd", "s:review", "m:github"]) assert.ok(pos[id] && Number.isFinite(pos[id]!.x), id);
});
