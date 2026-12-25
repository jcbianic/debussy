import { test, type TestContext } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { dayNetwork } from "../../utils/boardDay.ts";
import { dayLine as line, BOARDS, DAY } from "../../test/day.ts";
import DayStage from "./DayStage.vue";

/* The frames, held for the test to give, and a scene 900 px wide. For its own time only (`t.mock` restores): the tests of every file share one process, where a hook of this file would run at each of them. */
function held(t: TestContext) {
  const waiting: ((now: number) => void)[] = [];
  let now = 0;
  t.mock.method(globalThis, "requestAnimationFrame", (f: (now: number) => void) => waiting.push(f));
  t.mock.method(globalThis, "cancelAnimationFrame", () => {});
  t.mock.property(globalThis, "ResizeObserver", class {
    tell: (e: unknown[]) => void;
    constructor(tell: (e: unknown[]) => void) { this.tell = tell; }
    observe() { this.tell([{ contentRect: { width: 900 } }]); }
    disconnect() {}
  } as never);
  const frame = () => { now += 16; for (const f of waiting.splice(0)) f(now); };
  const rest = () => { for (let k = 0; k < 500 && waiting.length; k++) frame(); };
  return { waiting, rest };
}
const place = (el: Element) => el.getAttribute("transform")!.match(/-?[\d.]+/g)!.map(Number) as [number, number, number];

const net = (n: number) => dayNetwork(DAY, [line(1), line(2, { at: `${DAY}T10:00:00Z`, owner: "card:2", actor: "s2", player: "bo", player_name: "Bo", has_face: true })].slice(0, n), BOARDS);
const stage = async (props: Record<string, unknown>) => {
  const s = await mount(DayStage, { net: net(1), i: 0, day: DAY, director: null, ...props });
  await s.set({});
  return s;
};
const node = (s: Awaited<ReturnType<typeof stage>>, id: string) => s.find(`[data-node="${id}"]`)!;

test("a node is born where its creator stands, glides to its place, then the loop stops", async (t) => {
  const { waiting, rest } = held(t);
  const s = await stage({ reduced: false });
  rest();
  assert.equal(s.findAll("[data-node]").length, 2);
  await s.set({ net: net(2), i: 1 });
  const [ax, ay] = place(node(s, "a:bo"));
  const [x, y, scale] = place(node(s, "c:2"));
  assert.ok(scale < 0.1, "born small");
  assert.ok(Math.hypot(x - ax, y - ay) < 20, "born at its creator");
  rest();
  const [x1, y1, grown] = place(node(s, "c:2"));
  assert.equal(grown, 1);
  assert.ok(Math.hypot(x1 - x, y1 - y) > 20, "it glided away");
  assert.equal(waiting.length, 0, "at rest, no frame is asked for");
});

test("under reduced motion every node is put in its place at once", async (t) => {
  const { waiting } = held(t);
  const s = await stage({ reduced: true });
  await s.set({ net: net(2), i: 1 });
  assert.equal(place(node(s, "c:2"))[2], 1);
  assert.equal(waiting.length, 0);
});

test("an agent shows its face, or else its initial; the nodes of the minute are lit and the groups are named with their count", async (t) => {
  held(t);
  const s = await stage({ net: net(2), i: 1 });
  assert.equal(node(s, "a:bo").querySelector("image")!.getAttribute("href"), "/api/agents/bo/face");
  assert.equal(node(s, "a:ada").querySelector("image"), null);
  assert.equal(node(s, "a:ada").querySelector("[data-test=day-initial]")!.textContent, "A");
  assert.equal(node(s, "c:2").hasAttribute("data-lit"), true);
  assert.equal(node(s, "c:1").hasAttribute("data-lit"), false);
  assert.equal(s.find("[data-group='b:forge']")!.textContent, "Forge2");
});

test("the Director wears the reader's image on their own lines and on the anonymous ones, else their initial", async (t) => {
  held(t);
  const lines = ["director", "director:jc", "director:alice"].map((actor, k) => line(k + 1, { actor, actor_name: actor.split(":").at(-1)!, player: "", player_name: "" }));
  const s = await stage({ net: dayNetwork(DAY, lines, BOARDS), director: { key: "director:jc", name: "jc", has_avatar: true } });
  assert.equal(node(s, "a:director").querySelector("image")!.getAttribute("href"), "/api/director/avatar");
  assert.equal(node(s, "a:director:jc").querySelector("image")!.getAttribute("href"), "/api/director/avatar");
  assert.equal(node(s, "a:director:alice").querySelector("image"), null);
  assert.equal(node(s, "a:director:alice").querySelector("[data-test=day-initial]")!.textContent, "A");
  assert.equal(node(s, "a:director").hasAttribute("data-director"), true);
  assert.match(node(s, "a:director").querySelector("[data-test=day-label]")!.textContent!, /Directeur/);
});

test("a day without a line says so with its date, and draws no network", async (t) => {
  held(t);
  const s = await stage({ net: dayNetwork(DAY, [], BOARDS) });
  assert.match(s.find("[data-test=day-empty]")!.textContent!, /mardi 1 décembre/);
  assert.equal(s.find("svg"), null);
});
