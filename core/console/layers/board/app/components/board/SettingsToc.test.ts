import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardFamily } from "../../utils/boardSettings.ts";
import SettingsToc from "./SettingsToc.vue";

const family = (id: BoardFamily["id"], status: BoardFamily["status"], more: Partial<BoardFamily> = {}): BoardFamily => ({ id, tables: id === "posts" || id === "groups" ? [] : [`[${id}]`], status, count: 0, line: 0, entries: [], alerts: [], figure: { value: "—" }, facts: [], ...more });
const list = [family("board", "set", { figure: { value: "self" } }), family("states", "warn", { figure: { value: 7 } }), family("targets", "default"), family("posts", "set", { figure: { value: 5 } })];

test("the dock is a navigation of its own: a chip per family, each leading to its section", async () => {
  const { find, findAll, emitted } = await mount(SettingsToc, { families: list });
  assert.equal(find("[data-test=board-toc]")!.getAttribute("aria-label"), "Sommaire des réglages");
  assert.equal(find("[data-test=board-toc]")!.tagName, "NAV");
  assert.deepEqual(findAll("a").map((a) => a.getAttribute("href")), ["#board-settings-board", "#board-settings-states", "#board-settings-targets", "#board-settings-posts"]);
  (find("[data-test=board-toc-targets]") as HTMLElement).click();
  assert.deepEqual(emitted.goto, [["targets"]]);
});

test("a chip is an icon and a number, named by its family and its status, which it says in its title and its label", async () => {
  const { find } = await mount(SettingsToc, { families: list });
  const chip = find("[data-test=board-toc-states]")!;
  assert.equal(chip.getAttribute("title"), "États — à surveiller");
  assert.equal(chip.getAttribute("aria-label"), "États, à surveiller");
  assert.equal(chip.querySelector(".board-chip__n")!.textContent, "7");
  assert.equal(find("[data-test=board-toc-board] .board-chip__n")!.textContent, "", "a figure that is no number is not said");
  assert.equal(find("[data-test=board-toc-states] .board-chip__label"), null, "only the current chip says its name");
});

test("a family to look at or in error wears a dot on its chip, the others none", async () => {
  const { find } = await mount(SettingsToc, { families: [...list, family("types", "bad")] });
  assert.ok(find("[data-test=board-toc-states] .board-chip__dot"));
  assert.ok(find("[data-test=board-toc-types] .board-chip__dot"));
  assert.equal(find("[data-test=board-toc-targets] .board-chip__dot"), null);
});

test("the chip of the section on screen is the current one, and says its name", async () => {
  const { find, findAll, set } = await mount(SettingsToc, { families: list, current: "states" });
  assert.deepEqual(findAll("[aria-current]").map((c) => c.getAttribute("data-test")), ["board-toc-states"]);
  assert.equal(find("[data-test=board-toc-states] .board-chip__label")!.textContent, "États");
  await set({ current: "targets" });
  assert.deepEqual(findAll("[aria-current]").map((c) => c.getAttribute("data-test")), ["board-toc-targets"]);
});

test("a separator sets the families read across apart from the file's", async () => {
  const { findAll } = await mount(SettingsToc, { families: list });
  assert.equal(findAll(".board-toc__sep").length, 1);
  const nodes = [...findAll(".board-toc__sep")[0]!.parentElement!.children].map((n) => n.getAttribute("data-test") ?? "sep");
  assert.deepEqual(nodes, ["board-toc-board", "board-toc-states", "board-toc-targets", "sep", "board-toc-posts"]);
});

test("the dock is shown, or not, by what the page says of the grids' scroll", async () => {
  const { find, set } = await mount(SettingsToc, { families: list });
  assert.equal(find("[data-test=board-toc]")!.hasAttribute("data-shown"), false);
  await set({ shown: true });
  assert.equal(find("[data-test=board-toc]")!.hasAttribute("data-shown"), true);
});
