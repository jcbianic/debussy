import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import IssueGroups from "./IssueGroups.vue";

const GROUPS = [
  { id: "backlog", label: "À cadrer", state: "open", assignee: "@me", milestone: "v5", status: "Todo", criteria: "ouvertes · assignées à vous (@me) · milestone « v5 »" },
  { id: "bugs", label: "Bugs", state: "all", assignee: "", milestone: "", status: "", criteria: "ouvertes ou fermées" },
];
const EMPTY = { id: "", label: "", state: "open", assignee: "@me", milestone: "", status: "" };
const props = (more = {}) => ({ groups: GROUPS, repository: "acme/app", busy: false, failure: "", form: EMPTY, ...more });

test("the groups are a table of their filters, in the board's repository", async () => {
  const { find, findAll } = await mount(IssueGroups, props());
  assert.match(find("[data-test=board-groups]")!.textContent!, /Les issues de acme\/app/);
  const cells = (id: string) => [...find(`[data-test=board-group-${id}]`)!.querySelectorAll("td")].slice(0, 5).map((td) => td.textContent!.trim());
  assert.deepEqual(cells("backlog"), ["À cadrer backlog", "ouvertes", "@me", "v5", "Todo"]);
  assert.deepEqual(cells("bugs"), ["Bugs bugs", "ouvertes ou fermées", "n'importe qui", "n'importe lequel", "n'importe lequel"]);
  assert.equal(findAll("[data-test=board-groups-none]").length, 0);
});

test("a group is set from the form, field by field, once it has an id", async () => {
  const forms: unknown[] = [];
  const { find, set, emitted } = await mount(IssueGroups, props({ "onUpdate:form": (f: unknown) => forms.push(f) }));
  const send = find("[data-test=board-group-set]") as HTMLButtonElement;
  assert.equal(send.disabled, true);   // no id, nothing to set
  const id = find("[data-test=board-group-id]") as HTMLInputElement;
  id.value = "mine";
  id.dispatchEvent(new Event("input"));
  await nextTick();
  assert.deepEqual(forms.at(-1), { ...EMPTY, id: "mine" });
  const state = find("[data-test=board-group-state]") as HTMLSelectElement;
  assert.deepEqual([...state.options].map((o) => [o.value, o.textContent]), [["open", "ouvertes"], ["closed", "fermées"], ["all", "ouvertes ou fermées"]]);
  state.value = "closed";
  state.dispatchEvent(new Event("change"));
  assert.deepEqual(forms.at(-1), { ...EMPTY, state: "closed" });
  await set({ form: { ...EMPTY, id: "mine" } });
  assert.equal(send.disabled, false);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.set, [[]]);
});

test("« Modifier » fills the form with a group, « Retirer » removes it, and a refusal is shown", async () => {
  const forms: unknown[] = [];
  const { find, emitted } = await mount(IssueGroups, props({ failure: "un login GitHub, ou @me", "onUpdate:form": (f: unknown) => forms.push(f) }));
  (find("[data-test=board-group-bugs] [data-test=board-group-edit]") as HTMLButtonElement).click();
  assert.deepEqual(forms.at(-1), { id: "bugs", label: "Bugs", state: "all", assignee: "", milestone: "", status: "" });
  (find("[data-test=board-group-backlog] [data-test=board-group-remove]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.remove, [["backlog"]]);
  assert.match(find("[data-test=board-group-error]")!.textContent!, /un login GitHub/);
});

test("a board with no group says it arms no card from an issue yet", async () => {
  const { find } = await mount(IssueGroups, props({ groups: [] }));
  assert.match(find("[data-test=board-groups-none]")!.textContent!, /Aucun groupe/);
});
