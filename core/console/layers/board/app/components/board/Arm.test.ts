import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Arm from "./Arm.vue";

const group = (id: string, label: string, criteria: string) => ({ id, label, criteria, state: "open", assignee: "", milestone: "" });
const GROUPS = [group("backlog", "À cadrer", "ouvertes · assignées à vous (@me)"), group("v5", "Le v5", "ouvertes · milestone « v5 »")];
const issue = (number: number, title: string, more = {}) => ({
  ref: `acme/app#${number}`, number, title, url: `https://github.com/acme/app/issues/${number}`, body: "", state: "open", assignees: [], milestone: "", labels: [], updated_at: "", ...more,
});
const ARMABLE = {
  board: "p", repository: "acme/app", group: GROUPS[0]!,
  issues: [{ issue: issue(12, "Le tableau", { labels: ["ui"], assignees: ["octocat"], milestone: "v5", body: "Une page." }), card: null }, { issue: issue(7, "Une autre"), card: 3 }],
};
const props = (more = {}) => ({
  board: "p", groups: GROUPS, armable: ARMABLE, reading: false, readFailure: "", busy: false, error: "", open: true, form: { group: "", issue: 0 }, ...more,
});

test("a group's issues are listed, one already armed shows its card and cannot be chosen, and nothing is armed before one is chosen", async () => {
  const { find, findAll } = await mount(Arm, props());
  assert.match(find("[data-test=board-arm-criteria]")!.textContent!, /ouvertes · assignées à vous \(@me\) — acme\/app/);
  const [free, armed] = findAll("[data-test=board-arm-issue]") as HTMLButtonElement[];
  assert.match(free!.textContent!, /#12\s*Le tableau/);
  assert.equal(free!.disabled, false);
  assert.equal(armed!.disabled, true);
  assert.equal(find("[data-test=board-arm-card]")!.getAttribute("href"), "/boards/p/cards/3");
  assert.equal(find("[data-test=board-arm-submit]"), null);   // nothing chosen: no button that arms
  assert.match(find("[data-test=board-arm-preview]")!.textContent!, /Choisissez une issue/);
});

test("the issue chosen goes into the page's form and is seen beside the list, with the one button that arms it", async () => {
  const forms: unknown[] = [];
  const { find, set, emitted } = await mount(Arm, props({ "onUpdate:form": (f: unknown) => forms.push(f) }));
  (find("[data-test=board-arm-issue]") as HTMLButtonElement).click();
  assert.deepEqual(forms.at(-1), { group: "", issue: 12 });
  await set({ form: { group: "", issue: 12 } });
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
  const { find, findAll, emitted } = await mount(Arm, props({ form: { group: "", issue: 12 }, "onUpdate:form": (f: unknown) => forms.push(f) }));
  const tabs = findAll("[data-test=board-arm-group] button") as HTMLButtonElement[];
  assert.deepEqual(tabs.map((b) => [b.textContent, b.getAttribute("aria-pressed")]), [["À cadrer", "true"], ["Le v5", "false"]]);
  tabs[1]!.click();
  assert.deepEqual(forms.at(-1), { group: "v5", issue: 0 });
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
  await set({ readFailure: "", armable: ARMABLE, form: { group: "", issue: 12 }, error: "l'issue acme/app#12 a déjà sa carte : 3" });
  assert.equal(find("[data-test=board-arm-error]")!.textContent, "l'issue acme/app#12 a déjà sa carte : 3");
});
