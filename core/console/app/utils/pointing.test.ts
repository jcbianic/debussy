import { test } from "node:test";
import assert from "node:assert/strict";
import { askedAhead, pointing, sparingData } from "./pointing.ts";
import { startEach, tick } from "../../test/composable.ts";

startEach(import.meta.url);

/** A page of links, and what is told of the reader on it. */
function page(html: string) {
  const root = document.createElement("div");
  root.innerHTML = html;
  document.body.append(root);
  const told: string[] = [];
  const stop = pointing(root, (link, how) => told.push(`${link.id} ${how}`));
  const on = (selector: string, type: string, init: PointerEventInit = {}) => root.querySelector(selector)!.dispatchEvent(new PointerEvent(type, { bubbles: true, ...init }));
  return { on, told: () => told.splice(0), close: () => { stop(); root.remove(); } };
}

const LINKS = '<a id="card" href="/cards/1"><i id="icon"></i><b id="title"></b></a><a id="board" href="/boards/a?view=team"></a><p id="text"></p>';

test("a link the pointer or the focus comes to is told at once, then again when it rests there, whatever part of it is under it; one it crosses is reached alone", async () => {
  const p = page(LINKS);
  p.on("#card", "pointerover");
  await tick(50);
  p.on("#board", "pointerover");
  await tick(50);
  assert.deepEqual(p.told(), ["card reached", "board reached"], "a pointer that crosses a list rests on none of its links");
  await tick(10);
  p.on("#text", "pointerover");
  p.on("#icon", "pointerover");
  await tick(40);
  p.on("#title", "pointerover");
  await tick(20);
  assert.deepEqual(p.told(), ["board rested", "card reached", "card rested"]);
  p.on("#card", "focusin");
  p.on("#board", "focusin");
  await tick(60);
  assert.deepEqual(p.told(), ["board reached", "board rested"], "the keyboard's too");
  p.on("#card", "pointerover");
  p.close();
  await tick(60);
  p.on("#board", "pointerdown");
  assert.deepEqual(p.told(), ["card reached"], "stopped, it tells nothing more");
});

test("a press that leads there in this tab is told at once: not a menu, another tab, nor a finger that may only scroll", async () => {
  const p = page(LINKS);
  p.on("#title", "pointerdown", { pointerType: "mouse" });
  assert.deepEqual(p.told(), ["card pressed"]);
  p.on("#card", "pointerdown", { button: 2 });
  for (const key of ["metaKey", "ctrlKey", "shiftKey", "altKey"]) p.on("#card", "pointerdown", { [key]: true });
  p.on("#text", "pointerdown");
  assert.deepEqual(p.told(), []);
  p.on("#board", "pointerover", { pointerType: "touch" });
  p.on("#board", "pointerdown", { pointerType: "touch" });
  await tick(60);
  assert.deepEqual(p.told(), ["board reached", "board rested"]);
  p.close();
});

test("a page's code is asked for once its link is reached, what it reads once the reader rests on it, and what costs a process only once he goes", () => {
  const board = { key: "board", outside: false }, diff = { key: "diff", outside: true };
  let asked = 0;
  const reads = () => { asked += 1; return [board, diff]; };
  assert.deepEqual(askedAhead("reached", false, reads), { code: true, reads: [] });
  assert.equal(asked, 0, "what the page reads is not even worked out");
  assert.deepEqual(askedAhead("rested", false, reads), { code: false, reads: [board] });
  for (const how of ["pressed", "gone"] as const) assert.deepEqual(askedAhead(how, false, reads), { code: false, reads: [board, diff] });
});

test("on a connection that spares its data, nothing is asked on a guess; what the page reads still is once he goes", () => {
  const reads = () => [{ key: "board", outside: false }];
  for (const how of ["reached", "rested"] as const) assert.deepEqual(askedAhead(how, true, reads), { code: false, reads: [] });
  for (const how of ["pressed", "gone"] as const) assert.deepEqual(askedAhead(how, true, reads).reads, reads());
  assert.deepEqual([undefined, {}, { saveData: true }, { effectiveType: "slow-2g" }, { effectiveType: "4g" }].map(sparingData), [false, false, true, true, false]);
});
