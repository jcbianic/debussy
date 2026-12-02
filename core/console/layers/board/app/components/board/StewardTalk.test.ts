import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import type { BoardStewardState } from "../../utils/boardStewards.ts";
import StewardTalk from "./StewardTalk.vue";

startEach(import.meta.url);

const keeper = (name: string) => ({ name, session: name, status: "idle", cost_usd: 0, last_said: "", last_card: 0, cards: [] });
const entry = (kind: string, keepers = [keeper("task-1"), keeper("task-2")]) => ({ id: "watch", kind, keepers }) as unknown as BoardStewardState;
const base = { entry: entry("task"), target: "task-1", session: { id: "s1", name: "task-1" } };
const serve = () => {
  gateway.on("GET /api/sessions/s1", { session: { id: "s1", name: "task-1", status: "done", owner: "" }, runs: [], messages: [] });
  gateway.on("GET /api/sessions/s1/trace", { runs: [] });
  gateway.on("POST /api/sessions/s1/messages", { ok: true });
};
const shown = async (props: Record<string, unknown> = base) => { serve(); const m = await mount(StewardTalk, props); await settle(); return m; };
const text = (el: Element | null): string => { const out: string[] = []; const walk = (n: Node) => { if (n.nodeType === 3) out.push(n.textContent!.trim()); else n.childNodes.forEach(walk); }; walk(el!); return out.filter(Boolean).join(" ").replace(/ ([,.])/g, "$1"); };

test("a task steward with several keepers says who is talked to, and the choice of another is asked", async () => {
  const { find, findAll, emitted } = await shown();
  assert.deepEqual(findAll("[data-test=steward-talk-to] button").map(text), ["task-1", "task-2"]);
  assert.equal(find("[data-test=steward-talk-to] [aria-pressed=true]")!.textContent, "task-1");
  (findAll("[data-test=steward-talk-to] button")[1] as HTMLElement).click();
  assert.deepEqual(emitted.choose, [["task-2"]]);
});

test("a stage steward, or a task steward with one keeper, names its session alone", async () => {
  const { find, set } = await shown({ ...base, entry: entry("stage", [keeper("stage-1")]), session: { id: "s1", name: "stage-1" } });
  assert.equal(text(find("[data-test=steward-talk-to]")), "Avec stage-1");
  assert.equal(find("[data-test=steward-talk-to] button"), null);
  await set({ entry: entry("task", [keeper("task-1")]) });
  assert.equal(find("[data-test=steward-talk-to] button"), null);
});

test("what is written in the composer is said to the session of the keeper, by its id", async () => {
  const { find } = await shown();
  const area = find("[data-test=steward-talk-composer]") as HTMLTextAreaElement;
  area.value = "Où en es-tu ?";
  area.dispatchEvent(new Event("input"));
  await settle();
  find("form[data-test=composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
  assert.deepEqual(gateway.to("POST /api/sessions/s1/messages").map((c) => (c.body as { text: string }).text), ["Où en es-tu ?"]);
});

test("with nobody to talk to there is no composer and nothing is read", async () => {
  const { find } = await shown({ ...base, session: null });
  assert.match(text(find("[data-test=steward-talk]")), /Personne à qui parler : il n'est pas encore né\./);
  assert.equal(find("[data-test=steward-talk-composer]"), null);
  assert.equal(gateway.to("GET /api/sessions/s1").length, 0);
});

test("a file dropped on the composer is kept as a chip", async () => {
  const photo = new File(["x"], "photo.png", { type: "image/png" });
  const { find, findAll } = await shown();
  const e = new Event("drop", { bubbles: true, cancelable: true });
  Object.defineProperty(e, "dataTransfer", { value: { files: [photo] } });
  find("[data-test=composer]")!.dispatchEvent(e);
  await settle();   // the clock is the test's: no timer
  assert.deepEqual(findAll("[data-test=chip]").map((c) => c.textContent?.trim().split(" ")[0]), ["photo.png"]);
});
