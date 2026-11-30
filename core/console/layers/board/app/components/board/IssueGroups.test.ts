import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import IssueGroups from "./IssueGroups.vue";

const GROUPS = [
  { id: "backlog", label: "À cadrer", state: "open", assignee: "@me", milestone: "v5", status: "Todo", criteria: "ouvertes · assignées à vous (@me) · milestone « v5 »", repository: "app", connected: false },
  { id: "bugs", label: "Bugs", state: "all", assignee: "", milestone: "", status: "", criteria: "ouvertes ou fermées", repository: "app", connected: false },
];
const EMPTY = { id: "", label: "", state: "open", assignee: "@me", milestone: "", status: "", repository: "" };
const APP = { id: "app", repository: "acme/app", role: "", default: true, product: false };
const API = { id: "api", repository: "acme/api", role: "", default: false, product: false };
const props = (more = {}) => ({ groups: GROUPS, repositories: [APP], busy: false, failure: "", form: EMPTY, ...more });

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
  assert.deepEqual(forms.at(-1), { id: "bugs", label: "Bugs", state: "all", assignee: "", milestone: "", status: "", repository: "" });
  (find("[data-test=board-group-backlog] [data-test=board-group-remove]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.remove, [["backlog"]]);
  assert.match(find("[data-test=board-group-error]")!.textContent!, /un login GitHub/);
});

test("with several repositories each group says which it reads, and the form chooses one among them, the default one first", async () => {
  const forms: unknown[] = [];
  const groups = [GROUPS[0]!, { ...GROUPS[1]!, repository: "api", connected: true }];
  const { find, findAll } = await mount(IssueGroups, props({ groups, repositories: [APP, API], "onUpdate:form": (f: unknown) => forms.push(f) }));
  assert.match(find("[data-test=board-groups]")!.textContent!, /Les issues du dépôt choisi pour chaque groupe/);
  assert.deepEqual(findAll("[data-test=board-group-repository]").map((c) => c.textContent!.trim()), ["app", "api"]);
  const choose = find("[data-test=board-group-repository-choice]") as HTMLSelectElement;
  assert.deepEqual([...choose.options].map((o) => [o.value, o.textContent]), [["", "app (par défaut)"], ["api", "api"]]);
  choose.value = "api";
  choose.dispatchEvent(new Event("change"));
  assert.deepEqual(forms.at(-1), { ...EMPTY, repository: "api" });
  (find("[data-test=board-group-bugs] [data-test=board-group-edit]") as HTMLButtonElement).click();
  assert.equal((forms.at(-1) as { repository: string }).repository, "api");  // a group of a connected repository is edited on it
  (find("[data-test=board-group-backlog] [data-test=board-group-edit]") as HTMLButtonElement).click();
  assert.equal((forms.at(-1) as { repository: string }).repository, "");  // the default's stays « the default one »
});

test("with one repository the groups say nothing of it and the form does not ask", async () => {
  const { find, findAll } = await mount(IssueGroups, props());
  assert.equal(findAll("[data-test=board-group-repository]").length, 0);
  assert.equal(find("[data-test=board-group-repository-choice]"), null);
});

test("a board with no group says it arms no card from an issue yet", async () => {
  const { find } = await mount(IssueGroups, props({ groups: [] }));
  assert.match(find("[data-test=board-groups-none]")!.textContent!, /Aucun groupe/);
});

test("the form that adds a group is folded behind « Ajouter un groupe », and « Modifier » opens it on the group chosen", async () => {
  const { find } = await mount(IssueGroups, props({ "onUpdate:form": () => {} }));
  const fold = find("details[data-test=board-group-add-fold]") as HTMLDetailsElement;
  assert.equal(fold.open, false);
  assert.match(fold.querySelector("summary")!.textContent!, /Ajouter un groupe/);
  (find("[data-test=board-group-edit]") as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r));
  assert.equal(fold.open, true);
});
