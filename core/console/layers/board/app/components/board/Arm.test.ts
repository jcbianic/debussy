import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { h } from "vue";
import Arm from "./Arm.vue";

const group = (id: string, label: string, criteria: string, more = {}) => ({ id, label, criteria, state: "open", assignee: "", milestone: "", status: "", repository: "app", connected: false, ...more });
const GROUPS = [group("backlog", "À cadrer", "ouvertes · assignées à vous (@me)"), group("v5", "Le v5", "ouvertes · milestone « v5 »")];
const issue = (number: number, title: string, more = {}) => ({
  ref: `acme/app#${number}`, number, title, url: `https://github.com/acme/app/issues/${number}`, body: "", state: "open", assignees: [], milestone: "", labels: [], updated_at: "", projects: [], ...more,
});
const ARMABLE = {
  board: "p", repository: "acme/app", group: GROUPS[0]!, statuses: ["Todo", "In progress"],
  issues: [{ issue: issue(12, "Le tableau", { labels: ["ui"], assignees: ["octocat"], milestone: "v5", body: "Une page." }), card: null }, { issue: issue(7, "Une autre"), card: 3 }],
};
const props = (more = {}) => ({
  board: "p", pull: false, groups: GROUPS, armable: ARMABLE, reading: false, readFailure: "", busy: false, error: "", open: true, form: { group: "", issue: 0, query: "", status: null }, ...more,
});

test("a group's issues are listed, one already armed shows its card and cannot be chosen, and nothing is armed before one is chosen", async () => {
  const { find, findAll } = await mount(Arm, props());
  assert.match(find("[data-test=board-arm-criteria]")!.textContent!, /ouvertes · assignées à vous \(@me\) — acme\/app/);
  const [free, armed] = findAll("[data-test=board-arm-issue]") as HTMLButtonElement[];
  assert.match(free!.textContent!, /#12\s*Le tableau/);
  assert.equal(free!.disabled, false);
  assert.equal(armed!.disabled, true);
  assert.equal(find("[data-test=board-arm-card]")!.getAttribute("href"), "/cards/3");
  assert.equal(find("[data-test=board-arm-submit]"), null);   // nothing chosen: no button that arms
  assert.match(find("[data-test=board-arm-preview]")!.textContent!, /Choisissez une issue/);
});

test("the issue chosen goes into the page's form and is seen beside the list, with the one button that arms it", async () => {
  const forms: unknown[] = [];
  const { find, set, emitted } = await mount(Arm, props({ "onUpdate:form": (f: unknown) => forms.push(f) }));
  (find("[data-test=board-arm-issue]") as HTMLButtonElement).click();
  assert.deepEqual(forms.at(-1), { group: "", issue: 12, query: "", status: null });
  await set({ form: { group: "", issue: 12, query: "", status: null } });
  const preview = find("[data-test=board-arm-preview]")!.textContent!;
  assert.match(preview, /#12\s*Le tableau/);
  assert.match(preview, /ui · @octocat · milestone v5/);
  assert.equal(find("[data-test=board-arm-body]")!.textContent, "Une page.");
  assert.equal(find("[data-test=board-arm-submit]")!.textContent, "Armer #12");
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.submit, [[]]);
});

test("another group drops the issue chosen, and « Relire » asks the page to read the issues again", async () => {
  const forms: unknown[] = [];
  const { find, findAll, emitted } = await mount(Arm, props({ form: { group: "", issue: 12, query: "", status: null }, "onUpdate:form": (f: unknown) => forms.push(f) }));
  const tabs = findAll("[data-test=board-arm-group] button") as HTMLButtonElement[];
  assert.deepEqual(tabs.map((b) => [b.textContent, b.getAttribute("aria-pressed")]), [["À cadrer", "true"], ["Le v5", "false"]]);
  tabs[1]!.click();
  assert.deepEqual(forms.at(-1), { group: "v5", issue: 0, query: "", status: null });
  (find("[data-test=board-arm-read]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.read, [[]]);
});

test("one group is named without a choice; its issues being read, none, GitHub's refusal and the gateway's are said", async () => {
  const { find, set } = await mount(Arm, props({ groups: GROUPS.slice(0, 1), armable: null }));
  assert.equal(find("[data-test=board-arm-group]"), null);
  assert.match(find("[data-test=board-arm-criteria]")!.textContent!, /^\s*À cadrer : ouvertes/);
  assert.match(find(".board-arm__empty")!.textContent!, /Lecture des issues/);
  await set({ armable: { ...ARMABLE, issues: [] } });
  assert.match(find("[data-test=board-arm-none]")!.textContent!, /Aucune issue/);
  await set({ readFailure: "gh issue list --repo acme/app : gh auth login" });
  assert.equal(find("[data-test=board-arm-read-failure]")!.textContent, "gh issue list --repo acme/app : gh auth login");
  await set({ readFailure: "", armable: ARMABLE, form: { group: "", issue: 12, query: "", status: null }, error: "l'issue acme/app#12 a déjà sa carte : 3" });
  assert.equal(find("[data-test=board-arm-error]")!.textContent, "l'issue acme/app#12 a déjà sa carte : 3");
});

const WITH_STATUS = {
  ...ARMABLE,
  issues: [
    { issue: issue(12, "Le tableau", { labels: ["ui"], projects: [{ project: "Roadmap", status: "In progress" }] }), card: null },
    { issue: issue(7, "Une autre", { body: "recherche", projects: [{ project: "Roadmap", status: "Todo" }] }), card: null },
    { issue: issue(9, "Sans projet"), card: null },
  ],
};
const titles = (findAll: (s: string) => Element[]) => findAll("[data-test=board-arm-issue] .board-arm__title").map((e) => e.textContent);

test("each issue shows its status on its project, and the one chosen says it beside its facts", async () => {
  const { findAll, find } = await mount(Arm, props({ armable: WITH_STATUS, form: { group: "", issue: 12, query: "", status: "" } }));
  assert.deepEqual(findAll("[data-test=board-arm-issue-status]").map((e) => e.textContent), ["In progress", "Todo"]);   // none for the one on no project
  assert.match(find("[data-test=board-arm-chosen-status]")!.textContent!, /Statut : In progress/);
});

test("the list is searched by number, title, text or label, and the search goes into the page's form", async () => {
  const forms: unknown[] = [];
  const { findAll, find, set } = await mount(Arm, props({ armable: WITH_STATUS, "onUpdate:form": (f: unknown) => forms.push(f), form: { group: "", issue: 0, query: "", status: "" } }));
  const field = find("[data-test=board-arm-search]") as HTMLInputElement;
  field.value = "recherche";
  field.dispatchEvent(new Event("input"));
  assert.deepEqual(forms.at(-1), { group: "", issue: 0, query: "recherche", status: "" });
  await set({ form: { group: "", issue: 0, query: "recherche", status: "" } });
  assert.deepEqual(titles(findAll), ["Une autre"]);
  await set({ form: { group: "", issue: 0, query: "#12 ui", status: "" } });
  assert.deepEqual(titles(findAll), ["Le tableau"]);
  await set({ form: { group: "", issue: 0, query: "rien", status: "" } });
  assert.match(find("[data-test=board-arm-nomatch]")!.textContent!, /Aucune issue ne répond à cette recherche\./);
});

test("the list is filtered on a status: the group's own at first, another chosen in the dialog, or all", async () => {
  const groups = [{ ...GROUPS[0]!, status: "Todo" }];
  const forms: unknown[] = [];
  const { findAll, find, set } = await mount(Arm, props({ groups, armable: WITH_STATUS, "onUpdate:form": (f: unknown) => forms.push(f) }));
  assert.equal((find("[data-test=board-arm-status]") as HTMLSelectElement).value, "Todo");   // from the first, with no choice made
  assert.deepEqual(titles(findAll), ["Une autre"]);
  const select = find("[data-test=board-arm-status]") as HTMLSelectElement;
  select.value = "";
  select.dispatchEvent(new Event("change"));
  assert.deepEqual(forms.at(-1), { group: "", issue: 0, query: "", status: "" });
  await set({ form: { group: "", issue: 0, query: "", status: "" } });
  assert.deepEqual(titles(findAll), ["Le tableau", "Une autre", "Sans projet"]);
  await set({ form: { group: "", issue: 0, query: "", status: "In progress" } });
  assert.deepEqual(titles(findAll), ["Le tableau"]);
  await set({ armable: { ...WITH_STATUS, statuses: [] } });
  assert.equal(find("[data-test=board-arm-status]"), null);   // no project: no filter to offer
});

test("the tabs of groups that read a connected repository say which", async () => {
  const groups = [GROUPS[0]!, group("back", "Le back", "ouvertes", { repository: "api", connected: true })];
  const { find } = await mount(Arm, props({ groups }));
  const tabs = find("[data-test=board-arm-group]")!.textContent!;
  assert.match(tabs, /À cadrer/);
  assert.match(tabs, /Le back · api/);
  assert.doesNotMatch(tabs, /À cadrer · /);
});

const pullSlot = { pull: () => h("p", { "data-test": "pull-slot" }, "onglet PR") };

test("442:C9 a board with issue groups opens on the issues and offers the pull request tab beside them", async () => {
  const { find, findAll } = await mount(Arm, props({ pull: true }), pullSlot);
  assert.deepEqual((findAll("[data-test=board-arm-tab] button") as HTMLButtonElement[]).map((b) => [b.textContent, b.getAttribute("aria-pressed")]), [["Depuis une issue", "true"], ["Depuis une PR", "false"]]);
  assert.ok(find("[data-test=board-arm-issues]"));
  assert.equal(find("[data-test=pull-slot]"), null);
  (findAll("[data-test=board-arm-tab] button")[1] as HTMLButtonElement).click();
  await new Promise((r) => setTimeout(r, 10));
  assert.ok(find("[data-test=pull-slot]"));
  assert.equal(find("[data-test=board-arm-issues]"), null);
});

test("442:C9 a board without issue group opens on the pull request tab, alone", async () => {
  const { find } = await mount(Arm, props({ pull: true, groups: [], armable: null }), pullSlot);
  assert.ok(find("[data-test=pull-slot]"));
  assert.equal(find("[data-test=board-arm-tab]"), null);   // one tab: nothing to choose
  assert.equal(find("[data-test=board-arm-preview]"), null);
});

test("442:C9 without the pull request tab, the dialog is the issues' as before", async () => {
  const { find } = await mount(Arm, props(), pullSlot);
  assert.equal(find("[data-test=board-arm-tab]"), null);
  assert.ok(find("[data-test=board-arm-issues]"));
});
