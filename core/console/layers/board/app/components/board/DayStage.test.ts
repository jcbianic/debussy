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
  const s = await stage({ net: dayNetwork(DAY, lines, BOARDS), director: { key: "director:jc", name: "jc", avatar: "jc-1" } });
  assert.equal(node(s, "a:director").querySelector("image")!.getAttribute("href"), "/api/director/avatar?v=jc-1");
  assert.equal(node(s, "a:director:jc").querySelector("image")!.getAttribute("href"), "/api/director/avatar?v=jc-1");
  assert.equal(node(s, "a:director:alice").querySelector("image"), null);
  assert.equal(node(s, "a:director:alice").querySelector("[data-test=day-initial]")!.textContent, "A");
  assert.equal(node(s, "a:director").hasAttribute("data-director"), true);
  assert.match(node(s, "a:director").getAttribute("aria-label")!, /^Directeur écrit/);
});

test("a day without a line says so with its date, and draws no network", async (t) => {
  held(t);
  const s = await stage({ net: dayNetwork(DAY, [], BOARDS) });
  assert.match(s.find("[data-test=day-empty]")!.textContent!, /mardi 1 décembre/);
  assert.equal(s.find("svg"), null);
});

const event = (el: Element, name: string, more: Record<string, unknown> = {}) => el.dispatchEvent(Object.assign(new (name === "keydown" ? KeyboardEvent : MouseEvent)(name, { bubbles: true, ...more })));
/** The stage, the choice held as the page holds it. */
const chosen = async (props: Record<string, unknown> = {}) => {
  const s = await stage({ net: net(2), i: 1, reduced: true, ...props });
  const say = async () => { await s.set({ selected: s.emitted.select!.at(-1)![0] }); };
  return { s, say };
};
const click = (s: Awaited<ReturnType<typeof stage>>, id: string) => { const [x, y] = place(node(s, id)); event(node(s, id), "click", { clientX: x + 3, clientY: y }); };

test("a click near a node chooses it and isolates its links; a second one, or Escape, lets go", async (t) => {
  held(t);
  const { s, say } = await chosen();
  click(s, "c:2");
  await say();
  assert.equal(node(s, "c:2").getAttribute("aria-pressed"), "true");
  assert.deepEqual(s.findAll("[data-near]").map((e) => e.getAttribute("data-node")).sort(), ["a:bo", "c:2"]);
  assert.ok(s.find("svg")!.hasAttribute("data-iso"));
  click(s, "c:2");
  await say();
  assert.equal(s.find("svg")!.hasAttribute("data-iso"), false);
  click(s, "a:bo");
  await say();
  event(node(s, "a:bo"), "keydown", { key: "Escape" });
  await say();
  assert.equal(s.findAll("[data-near]").length, 0);
});

test("one tab stop: the arrows walk a group and go from one group to the next, Enter chooses", async (t) => {
  held(t);
  const { s, say } = await chosen();
  const stop = () => s.findAll("[data-node][tabindex='0']").map((e) => e.getAttribute("data-node"));
  assert.equal(stop().length, 1);
  const press = async (key: string) => { event(node(s, stop()[0]!), "keydown", { key }); await s.set({}); };
  const first = stop()[0];
  await press("ArrowRight");
  assert.notEqual(stop()[0], first);
  assert.equal(stop()[0]!.startsWith("a:"), true);
  await press("ArrowDown");
  assert.equal(stop()[0]!.startsWith("c:"), true);
  await press("Enter");
  await say();
  assert.equal(node(s, stop()[0]!).getAttribute("aria-pressed"), "true");
});

test("the Director who acts is enlarged and says what they do, over every agent, under reduced motion too", async (t) => {
  const { waiting } = held(t);
  const lines = [line(1, { actor: "director", actor_name: "director", player: "", player_name: "", role: "judges" }), line(2, { actor: "s2", player: "bo", player_name: "Bo" })];
  const s = await stage({ net: dayNetwork(DAY, lines, BOARDS), reduced: true });
  assert.equal(node(s, "a:director").hasAttribute("data-act"), true);
  const say = s.find("[data-test=day-say]")!;
  assert.equal(say.textContent, "décide");
  assert.ok(s.findAll("[data-type=a]").every((a) => a.compareDocumentPosition(say) & Node.DOCUMENT_POSITION_FOLLOWING));
  assert.equal(waiting.length, 0);
});

test("the pill of the Director who acts carries the icon of the verb", async (t) => {
  held(t);
  const lines = [line(1, { actor: "director", actor_name: "director", player: "", player_name: "", role: "judges" })];
  const s = await stage({ net: dayNetwork(DAY, lines, BOARDS), reduced: true });
  assert.equal(s.find("[data-test=day-say] [data-icon]")!.getAttribute("data-icon"), "i-lucide-gavel");
});

test("an empty day offers the last one that has lines", async (t) => {
  held(t);
  const s = await stage({ net: dayNetwork(DAY, [], BOARDS), latest: "2026-11-27" });
  const go = s.find("[data-test=day-empty] button") as HTMLButtonElement;
  assert.match(go.textContent!, /vendredi 27 novembre/);
  go.click();
  assert.deepEqual(s.emitted.day, [["2026-11-27"]]);
});

test("after a jump by the hand the nodes are in their place within .2 s (ADR 0126)", async (t) => {
  const { waiting } = held(t);
  let now = 0;
  const s = await stage({ reduced: false });
  await s.set({ quick: true, net: net(2), i: 1 });
  const run = () => { now += 16; for (const f of waiting.splice(0)) f(now); };
  for (let k = 0; k < 13; k++) run();   // 208 ms
  const at = place(node(s, "c:2"));
  for (let k = 0; k < 500 && waiting.length; k++) run();
  const end = place(node(s, "c:2"));
  assert.ok(Math.hypot(end[0] - at[0], end[1] - at[1]) < 8, `still ${Math.hypot(end[0] - at[0], end[1] - at[1])} px to go`);
});
