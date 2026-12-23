import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import ColumnTabs from "./ColumnTabs.vue";

const column = (id: string, label: string, count: number) => ({ id, label, states: [], count, groups: [], drain: false });

test("the tabs name each column and its cards, mark the one on screen, and ask for the one pressed", async () => {
  const { findAll, emitted } = await mount(ColumnTabs, { columns: [column("todo", "Cadrage", 3), column("build", "Construction", 5)], at: 0 });
  const tabs = findAll("[data-test=board-column-tab]") as HTMLButtonElement[];
  assert.deepEqual(tabs.map((b) => [b.textContent, b.getAttribute("aria-current")]), [["Cadrage 3", "true"], ["Construction 5", null]]);
  tabs[1]!.click();
  assert.deepEqual(emitted.go, [[1]]);
});
