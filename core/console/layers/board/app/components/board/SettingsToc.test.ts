import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardFamily } from "../../utils/boardSettings.ts";
import SettingsToc from "./SettingsToc.vue";

const family = (id: BoardFamily["id"], status: BoardFamily["status"]): BoardFamily => ({ id, tables: [], status, count: 0, line: 0, entries: [], alerts: [] });

test("the contents link to each section, each with its status said in words", async () => {
  const { find, findAll, emitted } = await mount(SettingsToc, { families: [family("board", "set"), family("targets", "default")] });
  assert.equal(find("[data-test=board-toc]")!.getAttribute("aria-label"), "Sommaire des réglages");
  assert.deepEqual(findAll("a").map((a) => a.getAttribute("href")), ["#board-settings-board", "#board-settings-targets"]);
  assert.equal(find("[data-test=board-toc-targets] [role=img]")!.getAttribute("aria-label"), "par défaut");
  (find("[data-test=board-toc-targets]") as HTMLElement).click();
  assert.deepEqual(emitted.goto, [["targets"]]);
});
