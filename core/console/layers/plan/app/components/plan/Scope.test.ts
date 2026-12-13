// The scope selector: a presenter. It offers the options, shows the one the boards are, and emits the boards of the one chosen.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { startEach } from "../../../../../test/composable.ts";
import Scope from "./Scope.vue";

startEach(import.meta.url);

const options = [
  { id: "all", kind: "all", name: "", boards: [] },
  { id: "group:Debussy", kind: "group", name: "Debussy", boards: ["p", "q"] },
  { id: "board:p", kind: "board", name: "P", boards: ["p"] },
];

test("491:C1 it says « Tous les boards » when nothing limits the page, and offers every option", async () => {
  const { find, findAll } = await mount(Scope, { modelValue: [], options });
  assert.equal((find("[data-test=plan-scope]") as HTMLSelectElement).value, "all");
  assert.deepEqual(findAll("option").map((o) => o.textContent), ["Tous les boards", "Groupe Debussy", "P"]);
});

test("491:C2 choosing a group emits its boards; the group in force is shown as chosen, in any order", async () => {
  const { find, emitted } = await mount(Scope, { modelValue: ["q", "p"], options });
  const select = find("[data-test=plan-scope]") as HTMLSelectElement;
  assert.equal(select.value, "group:Debussy");
  select.value = "board:p";
  select.dispatchEvent(new Event("change"));
  assert.deepEqual(emitted["update:modelValue"], [[["p"]]]);
});

test("boards no option is (an address written by hand) are counted, not hidden", async () => {
  const { find } = await mount(Scope, { modelValue: ["p", "z"], options });
  assert.match(find("[data-test=plan-scope]")!.textContent ?? "", /2 boards/);
});
