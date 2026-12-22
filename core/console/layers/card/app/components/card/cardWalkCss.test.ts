// The visit holds two columns (story left, diff right) at 1400px with the card's frieze open (the content area is then under 940px), and its sticky bar is opaque (the diff's code never shows through). A browser measures it in the demo; here the stylesheet is held to the rule.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const css = readFileSync(fileURLToPath(new URL("../../../../../app/assets/css/components/card-walk.css", import.meta.url)), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");

test("458: the step goes to two columns from a container of 720px at most, and stays one column under", () => {
  const query = css.match(/@container card-walk \(min-width:\s*(\d+)px\)\s*\{[^{}]*\.card-walk__step\s*\{[^}]*grid-template-columns:\s*minmax\(\d+px,\s*5fr\)\s+minmax\(0,\s*9fr\)/);
  assert.ok(query, "a container query puts the step in two columns");
  assert.ok(Number(query![1]) <= 720, `threshold ${query![1]}px is above 720px`);
  assert.match(css.match(/\.card-walk__step\s*\{([^}]*)\}/)![1]!, /grid-template-columns:\s*minmax\(0,\s*1fr\)/);
});

test("458: the sticky bar has an opaque ground under the surface", () => {
  const bar = css.match(/\.card-walk__bar\s*\{([^}]*)\}/)![1]!;
  assert.match(bar, /background:[^;]*var\(--sk-ground\)/);
});

test("527:C1 the bar sticks at the walk's dock with no offset, which is the panel's own top where the panel scrolls, and a step or an anchor keeps clear of the bar's own height", () => {
  assert.match(css.match(/\.card-walk__bar\s*\{([^}]*)\}/)![1]!, /top:\s*var\(--sk-walk-top\)\s*;/);
  assert.match(css.match(/\.card-walk\s*\{([^}]*)\}/)![1]!, /--sk-walk-top:\s*var\(--sk-head-bottom,\s*var\(--sk-dock-compact,\s*0px\)\)/);
  const card = readFileSync(new URL("../../../../../app/assets/css/components/card.css", import.meta.url), "utf8");
  assert.match(card, /\.card-split\[data-fill\]:not\(\[data-talk\]\)\s+\.card-panel\s+\.card-walk\s*\{\s*--sk-walk-top:\s*0px;/);
  assert.doesNotMatch(css, /\.card-walk__bar > button/, "the arrows have their own class: the basket is a button too and must not be squeezed to 28 px");
  assert.match(css, /\.card-walk__nav \{[^}]*width: 28px/);
  assert.match(css, /--sk-walk-bar:\s*44px/);
  for (const sel of [".card-walk__step", ".card-walk__anchor"]) assert.match(css.match(new RegExp(`${sel}\\s*\\{([^}]*)\\}`))![1]!, /scroll-margin-top:[^;]*var\(--sk-walk-bar\)/);
});

test("527:C3 the header of an anchor sticks under the bar, and the file read and the file hovered are lit", () => {
  const file = css.match(/\.card-walk__file\s*\{([^}]*)\}/)![1]!;
  assert.match(file, /position:\s*sticky/);
  assert.match(file, /top:\s*calc\(var\(--sk-walk-top\)\s*\+\s*var\(--sk-walk-bar\)\)/);
  assert.match(css, /\[data-reading\]/);
  assert.match(css, /\[data-linked\]/);
});

const story = css.match(/@container card-walk \(min-width:\s*720px\)\s*\{([\s\S]*?)\n\}/)![1]!;

test("549:C1 in two columns, the story sticks under the bar with a gap", () => {
  const rule = story.match(/\.card-walk__story\s*\{([^}]*)\}/)![1]!;
  assert.match(rule, /position:\s*sticky/);
  assert.match(rule, /top:\s*calc\(var\(--sk-walk-top\)\s*\+\s*var\(--sk-walk-bar\)\s*\+\s*\d+px\)/);
  assert.ok(story.indexOf(".card-walk__story") > story.indexOf(".card-walk__step"), "after the step rule (the 458 test reads up to it)");
});

test("549:C4 it never exceeds the scroller's height under the bar, and scrolls by itself", () => {
  const rule = story.match(/\.card-walk__story\s*\{([^}]*)\}/)![1]!;
  assert.match(rule, /max-height:\s*calc\(100cqh\s*-\s*var\(--sk-walk-top\)\s*-\s*var\(--sk-walk-bar\)[^;]*\)/);
  assert.match(rule, /overflow-y:\s*auto/);
});

test("549:C5 in the panel, the story is measured against the panel", () => {
  const card = readFileSync(new URL("../../../../../app/assets/css/components/card.css", import.meta.url), "utf8");
  assert.match(card, /\.card-split\[data-fill\]:not\(\[data-talk\]\)\s+\.card-panel:has\(\.card-walk\)\s*\{\s*container-type:\s*size;?\s*\}/);
});

test("549:C6/C7 outside the query the story does not stick, and the step keeps align-items: start", () => {
  const outside = css.replace(/@container card-walk[^{]*\{[\s\S]*?\n\}/, "");
  assert.match(outside, /\.card-walk__story\s*\{/);
  assert.doesNotMatch(outside.match(/\.card-walk__story\s*\{([^}]*)\}/)![1]!, /sticky/);
  assert.match(css.match(/\.card-walk__step\s*\{([^}]*)\}/)![1]!, /align-items:\s*start/);
});

test("548:C1 the question panel is a side panel of its own width, not the talk panels': 28rem, the whole window when narrower", () => {
  const panel = css.match(/\.card-walk-ask\s*\{([^}]*)\}/)![1]!;
  assert.match(panel, /width:\s*min\(28rem,\s*100vw\)/);
  assert.match(panel, /max-width:\s*100vw/);
  assert.doesNotMatch(panel, /sk-talk-width/);
});

test("548:C2 the panel's head puts « À », the select and its mention on one centred line that wraps whole, the mention in secondary text", () => {
  const head = css.match(/\.card-walk-ask__to\s*\{([^}]*)\}/)![1]!;
  assert.match(head, /display:\s*flex/);
  assert.match(head, /flex-wrap:\s*wrap/);
  assert.match(head, /align-items:\s*center/);
  assert.match(css.match(/\.card-walk-ask__to label\s*\{([^}]*)\}/)![1]!, /display:\s*flex[^}]*align-items:\s*center/);
  assert.match(css.match(/\.card-walk-ask__to \.select\s*\{([^}]*)\}/)![1]!, /width:\s*auto/, "the select is not stretched over its line");
  assert.match(css.match(/\.card-walk-ask__to small\s*\{([^}]*)\}/)![1]!, /color:\s*var\(--sk-ink3\)/);
});

test("548:C1 the line's question button sits to the right, under the field's actions", () => {
  assert.match(css.match(/\.card-walk__ask-line\s*\{([^}]*)\}/)![1]!, /align-items:\s*flex-end/);
});

test("624:C2 where the page scrolls, a jump takes off the page's own scroll padding, which the panel does not have", () => {
  const sheet = (name: string) => readFileSync(new URL(`../../../../../app/assets/css/components/${name}.css`, import.meta.url), "utf8");
  const padding = sheet("page").match(/html\s*\{\s*scroll-padding-top:\s*([^;]+);/)![1]!;
  assert.match(css.match(/\.card-walk\s*\{([^}]*)\}/)![1]!, new RegExp(`--sk-walk-padded:\\s*${padding.replace(/[()+]/g, "\\$&")}\\s*;`), "the page's padding, as page.css says it");
  for (const sel of [".card-walk__step", ".card-walk__anchor"]) assert.match(css.match(new RegExp(`${sel}\\s*\\{([^}]*)\\}`))![1]!, /scroll-margin-top:[^;]*-\s*var\(--sk-walk-padded\)/);
  assert.match(sheet("card"), /\.card-split\[data-fill\]:not\(\[data-talk\]\)\s+\.card-panel\s+\.card-walk\s*\{[^}]*--sk-walk-padded:\s*0px;/);
});

test("624 the place is a text from 720px, a button back to the list under it; a long path gives way by its folder", () => {
  const narrow = css.match(/@container card-walk \(max-width:\s*719\.98px\)\s*\{([\s\S]*?)\n\}/)![1]!;
  const wide = css.replace(narrow, "");
  assert.match(wide, /button\.card-walk__at\s*\{\s*display:\s*none/);
  assert.match(narrow, /span\.card-walk__at\s*\{\s*display:\s*none/);
  assert.match(narrow, /button\.card-walk__at\s*\{[^}]*display:\s*inline-flex/);
  assert.match(css, /\.card-walk__file > b\.mono > span:first-child\s*\{\s*flex-shrink:\s*1000/);
});

test("624 a loaded step: the list alone gives way, bounded and scrolling, in two columns and on a panel tall enough only", () => {
  const tall = css.match(/@container card-walk \(min-width:\s*720px\)\s*\{\s*@container \(min-height:\s*520px\)\s*\{([\s\S]*?)\n {2}\}\n\}/)?.[1];
  assert.ok(tall, "both conditions");
  assert.doesNotMatch(tall!, /overflow(-y)?:\s*hidden/, "what does not fit is scrolled to, never cut");
  assert.match(tall!, /\.card-walk__story > \*\s*\{\s*flex:\s*none/, "the why and the point of attention never shrink");
  assert.match(tall!, /\.card-walk__files\s*\{[^}]*flex:\s*0 1 auto;[^}]*max-height:\s*48cqh;[^}]*overflow-y:\s*auto/, "the list gives way first");
  assert.match(tall!, /\.card-walk__files\s*\{[^}]*min-height:\s*var\(--sk-walk-list-min,\s*0px\)/);
  assert.equal(css.match(/--sk-walk-list-min/g)!.length, 1, "no minimum where the list does not scroll: it would spill over the buttons");
  assert.equal(css.match(/48cqh/g)!.length, 1, "nowhere else");
  for (const fade of ["start", "end", "both"]) assert.match(tall!, new RegExp(`\\[data-fade="${fade}"\\]\\s*\\{\\s*mask-image`));
});
