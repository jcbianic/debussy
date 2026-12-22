// The lot's panel hides the run navigation of a single run (card 635): the stylesheet's rule, tried on the real RunNav, whose `end` slot follows the « next » button.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { h } from "vue";
import { mount } from "./mount.ts";
import RunNav from "../layers/session/app/components/session/RunNav.vue";

const css = readFileSync(fileURLToPath(new URL("../app/assets/css/components/board.css", import.meta.url)), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const hidden = [...css.matchAll(/([^{}]+)\{\s*display:\s*none;?\s*\}/g)].map((m) => m[1]!.trim()).filter((s) => s.startsWith(".lot-talk .runnav"));

const run = (n: number) => ({ id: `r${n}`, n, asked: [], cost: 0, live: false, start: "2026-01-01T00:00:00Z", end: "2026-01-01T00:00:01Z" });
const hides = async (runs: number, current: number) => {
  const panel = document.createElement("section");
  panel.className = "lot-talk";
  const { find } = await mount(RunNav, { runs: Array.from({ length: runs }, (_, i) => run(i + 1)), current, now: 0 }, { end: () => h("span", "en vigueur") });
  const nav = find("[data-test=runnav]")!;
  document.body.append(panel);
  panel.append(nav.parentElement!);
  const is = hidden.some((s) => nav.matches(s));
  panel.remove();
  return is;
};

test("635: the lot's panel hides the navigation of a single run, and keeps it from the second on, whatever the run read", async () => {
  assert.equal(await hides(1, 1), true);
  for (const current of [1, 2]) assert.equal(await hides(2, current), false);
  assert.equal(await hides(3, 2), false);
});
