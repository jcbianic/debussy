import { test } from "node:test";
import assert from "node:assert/strict";
import { focusSearch } from "./search.ts";

test("a search field in view takes the focus without scrolling the page: the scroll would turn the header compact, which hides the field being typed in", () => {
  document.body.innerHTML = `<div id="main"><input data-search></div>`;
  const field = document.querySelector<HTMLInputElement>("#main [data-search]")!;
  Object.defineProperty(field, "offsetParent", { value: document.body });
  const seen: (FocusOptions | undefined)[] = [];
  const focus = field.focus.bind(field);
  field.focus = (options?: FocusOptions) => { seen.push(options); focus(options); };
  focusSearch();
  assert.deepEqual(seen, [{ preventScroll: true }]);
});

test("the field of a header that turns compact takes it at the page's top: one that has just scrolled turns its header at the next frame, which would hide the field under the words being typed", () => {
  document.body.innerHTML = `<div id="main"><header data-tools=""><input data-search></header></div>`;
  const field = document.querySelector<HTMLInputElement>("#main [data-search]")!, header = document.querySelector("header")!;
  Object.defineProperty(field, "offsetParent", { value: document.body });
  const did: unknown[] = [];
  field.addEventListener("focus", () => did.push("focus"));
  const { scrollTo } = window;
  window.scrollTo = ((to: unknown) => { did.push(to); }) as typeof window.scrollTo;
  try {
    focusSearch();
    assert.deepEqual(did.splice(0), [{ top: 0 }, "focus"]);
    field.blur();
    header.dataset.tools = "kept";
    focusSearch();
    assert.deepEqual(did, ["focus"], "a header that keeps its tools hides no field: the page stays where it is");
  } finally { window.scrollTo = scrollTo; }
});

test("a field a compact header hides takes it as soon as the header, back at the page's top, shows it", () => {
  document.body.innerHTML = `<div id="main"><input data-search></div>`;
  const field = document.querySelector<HTMLInputElement>("#main [data-search]")!;
  let shown = false;
  Object.defineProperty(field, "offsetParent", { get: () => (shown ? document.body : null) });
  const frames: FrameRequestCallback[] = [], scrolls: unknown[] = [];
  const { requestAnimationFrame: raf, scrollTo } = window;
  Object.assign(globalThis, { requestAnimationFrame: (f: FrameRequestCallback) => frames.push(f) });
  window.scrollTo = ((to: unknown) => { scrolls.push(to); }) as typeof window.scrollTo;
  try {
    focusSearch();
    frames.shift()!(0);
    assert.notEqual(document.activeElement?.tagName, "INPUT");
    shown = true;
    frames.shift()!(16);
    assert.equal(document.activeElement?.tagName, "INPUT");
    assert.deepEqual([scrolls, frames.length], [[{ top: 0 }], 0], "back at the top once, and nothing left to wait for");

    document.body.innerHTML = `<div id="main"></div>`;
    focusSearch();
    let waited = 0;
    while (frames.length && waited < 100) { frames.shift()!(0); waited++; }
    assert.equal(waited, 31, "a page without a field is given up");
  } finally {
    Object.assign(globalThis, { requestAnimationFrame: raf });
    window.scrollTo = scrollTo;
  }
});
