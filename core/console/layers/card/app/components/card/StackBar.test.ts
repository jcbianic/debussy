import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import StackBar from "./StackBar.vue";

const parts = [{ part: "a", label: "Un", value: "$6.00", grow: 60, title: "Un $6.00" }, { part: "b", label: "Deux", value: "$4.00", grow: 40, title: "Deux $4.00" }];

test("a bar a part wide as its grow, a legend with each value, and a label for the reader", async () => {
  const { find, findAll } = await mount(StackBar, { parts, aria: "Un 60 %, Deux 40 %", name: "x" });
  assert.equal(find(".rail-bar")!.getAttribute("aria-label"), "Un 60 %, Deux 40 %");
  assert.deepEqual(findAll("[data-test=x-part]").map((p) => [p.getAttribute("data-part"), (p as HTMLElement).style.flexGrow, p.getAttribute("title")]), [["a", "60", "Un $6.00"], ["b", "40", "Deux $4.00"]]);
  assert.match(find(".rail-legend")!.textContent!, /Deux\s*\$4\.00/);
});
