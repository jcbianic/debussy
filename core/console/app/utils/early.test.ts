import { test } from "node:test";
import assert from "node:assert/strict";
import { answerEarly, earlyScript } from "./early.ts";

/** A page the server drew, before any of its scripts but the first byte's has run. `live`: its components hear, and its fields show what they hold, nothing. */
function drawn(html: string) {
  const root = document.createElement("div");
  root.innerHTML = html;
  document.body.append(root);
  new Function(earlyScript())();
  const heard: string[] = [];
  const at = <T extends HTMLElement>(selector: string) => root.querySelector<T>(selector)!;
  const press = (selector: string) => {
    const e = new MouseEvent("click", { bubbles: true, cancelable: true, ctrlKey: selector === "#icon" });
    at(selector).dispatchEvent(e);
    return e.defaultPrevented ? "held" : "the browser's";
  };
  const live = () => {
    for (const e of root.querySelectorAll<HTMLElement>("[id]")) e.addEventListener("click", (c) => { if (c.target === e || e.tagName === "BUTTON") heard.push(`${e.id}${c.ctrlKey ? " ctrl" : ""}`); });
    for (const f of root.querySelectorAll<HTMLInputElement>("[type=search]")) { f.value = ""; f.addEventListener("input", () => heard.push(`${f.id}=${f.value}`)); }
    answerEarly();
    return heard.splice(0);
  };
  return { at, press, live, heard, close: () => root.remove() };
}
const PAGE = '<button id="fold"><i id="icon"></i></button><button id="open"></button><a id="link" href="#x"><b id="word"></b></a><input id="q" type="search"><input id="box" type="checkbox"><p id="row"></p>';

test("the last press made before the page is live is heard once it is, with its keys, and only once", () => {
  const p = drawn(PAGE);
  assert.equal(p.press("#open"), "held", "a form's button would have the browser send it");
  assert.equal(p.press("#icon"), "held");
  assert.deepEqual(p.live(), ["icon ctrl", "fold ctrl"]);
  p.press("#open");
  assert.deepEqual(p.heard, ["open"], "live, a press is heard by the page alone");
  answerEarly();
  assert.deepEqual(p.heard, ["open"]);
  p.close();
});

test("a press on what is no button is heard too; the browser follows a link by itself, and what is gone since hears nothing", () => {
  const row = drawn(PAGE);
  row.press("#row");
  assert.deepEqual(row.live(), ["row"]);
  row.close();
  const link = drawn(PAGE);
  link.press("#open");
  assert.equal(link.press("#word"), "the browser's");
  assert.deepEqual(link.live(), []);
  link.close();
  const gone = drawn(PAGE);
  gone.press("#open");
  gone.at("#open").remove();
  assert.deepEqual(gone.live(), []);
  gone.close();
});

test("a box ticked before the page is live is ticked by it; what was typed is given back to its field before the press", () => {
  const p = drawn(PAGE);
  p.at<HTMLInputElement>("#q").value = "fact";
  p.at("#q").dispatchEvent(new Event("input", { bubbles: true }));
  assert.equal(p.press("#q"), "the browser's");
  p.press("#box");
  assert.equal(p.at<HTMLInputElement>("#box").checked, false);
  assert.deepEqual(p.live(), ["q=fact", "box"]);
  assert.equal(p.at<HTMLInputElement>("#box").checked, true);
  p.close();
});

test("what has the focus and what the pointer rests on are told once the page is live, before the press: a menu reached before opens from the keyboard; a finger rests on nothing", (t) => {
  for (const mouse of [true, false]) {
    const p = drawn(PAGE);
    t.mock.method(window, "matchMedia", () => ({ matches: mouse }));
    const all = document.querySelectorAll.bind(document);
    t.mock.method(document, "querySelectorAll", (asked: string) => (asked === ":hover" ? [p.at("#link"), p.at("#word")] : all(asked)));
    p.at<HTMLInputElement>("#q").focus();
    p.press("#open");
    const told: string[] = [];
    for (const type of ["focus", "focusin", "pointerover", "pointerenter"]) for (const id of ["q", "link", "word"]) p.at(`#${id}`).addEventListener(type, () => told.push(`${type} ${id}`));
    p.at("#open").addEventListener("click", () => told.push("press"));
    p.live();
    const under = ["pointerover word", "pointerover link", "pointerenter link", "pointerenter word"];
    assert.deepEqual(told, ["focus q", "focusin q", ...(mouse ? under : []), "press"]);
    p.close();
    t.mock.restoreAll();
  }
});
