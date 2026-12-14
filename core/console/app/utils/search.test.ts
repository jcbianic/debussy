import { test } from "node:test";
import assert from "node:assert/strict";
import { focusSearch } from "./search.ts";

test("a search field in view takes the focus without scrolling the page: the scroll would turn the header compact, which hides the field being typed in", () => {
  document.body.innerHTML = `<div id="main"><input data-search></div>`;
  const field = document.querySelector<HTMLInputElement>("#main [data-search]")!;
  Object.defineProperty(field, "offsetParent", { value: document.body });   // drawn: the header is not compact
  const seen: (FocusOptions | undefined)[] = [];
  const focus = field.focus.bind(field);
  field.focus = (options?: FocusOptions) => { seen.push(options); focus(options); };
  focusSearch();
  assert.deepEqual(seen, [{ preventScroll: true }]);
});
