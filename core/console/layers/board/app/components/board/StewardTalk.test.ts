import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardStewardState } from "../../utils/boardStewards.ts";
import StewardTalk from "./StewardTalk.vue";

const keeper = (name: string) => ({ name, session: name, status: "idle", cost_usd: 0, last_said: "", last_card: 0, cards: [] });
const entry = (kind: string, keepers = [keeper("task-1"), keeper("task-2")]) => ({ id: "watch", kind, keepers }) as unknown as BoardStewardState;
const base = { entry: entry("task"), target: "task-1", session: { id: "s1", name: "task-1" }, chat: null, message: "", files: [], busy: false, failure: "", now: 0 };
const text = (el: Element | null): string => { const out: string[] = []; const walk = (n: Node) => { if (n.nodeType === 3) out.push(n.textContent!.trim()); else n.childNodes.forEach(walk); }; walk(el!); return out.filter(Boolean).join(" ").replace(/ ([,.])/g, "$1"); };

test("a task steward with several keepers says who is talked to, and the choice of another is asked", async () => {
  const { find, findAll, emitted } = await mount(StewardTalk, base);
  assert.deepEqual(findAll("[data-test=steward-talk-to] button").map(text), ["task-1", "task-2"]);
  assert.equal(find("[data-test=steward-talk-to] [aria-pressed=true]")!.textContent, "task-1");
  (findAll("[data-test=steward-talk-to] button")[1] as HTMLElement).click();
  assert.deepEqual(emitted.choose, [["task-2"]]);
});

test("a stage steward, or a task steward with one keeper, names its session alone", async () => {
  const { find, set } = await mount(StewardTalk, { ...base, entry: entry("stage", [keeper("stage-1")]), session: { id: "s9", name: "stage-1" } });
  assert.equal(text(find("[data-test=steward-talk-to]")), "Avec stage-1");
  assert.equal(find("[data-test=steward-talk-to] button"), null);
  await set({ entry: entry("task", [keeper("task-1")]) });
  assert.equal(find("[data-test=steward-talk-to] button"), null);
});

test("while the conversation is read, the composer is there; the message typed is the page's, and sending asks to tell it", async () => {
  const { find, emitted } = await mount(StewardTalk, { ...base, message: "Où en es-tu ?" });
  assert.match(text(find("[data-test=steward-talk]")), /La conversation se lit/);
  const area = find("[data-test=steward-talk-composer]") as HTMLTextAreaElement;
  assert.equal(area.value, "Où en es-tu ?");
  area.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", ctrlKey: true, bubbles: true }));
  assert.equal(emitted.tell?.length, 1);
});

test("with nobody to talk to there is no composer", async () => {
  const { find } = await mount(StewardTalk, { ...base, session: null });
  assert.match(text(find("[data-test=steward-talk]")), /Personne à qui parler : il n'est pas encore né\./);
  assert.equal(find("[data-test=steward-talk-composer]"), null);
});

test("a file dropped on the composer is the page's, as a chip that can be taken off", async () => {
  const photo = new File(["x"], "photo.png", { type: "image/png" });
  const { find, emitted } = await mount(StewardTalk, base);
  const e = new Event("drop", { bubbles: true, cancelable: true });
  Object.defineProperty(e, "dataTransfer", { value: { files: [photo] } });
  find("[data-test=composer]")!.dispatchEvent(e);
  await new Promise((r) => setTimeout(r, 0));
  assert.deepEqual(emitted["update:files"]?.at(-1), [[photo]]);
});
