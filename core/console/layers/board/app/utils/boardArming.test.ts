import { test } from "node:test";
import assert from "node:assert/strict";
import { boardArmingGroup, boardArmingStatus, boardIssueStatus, boardArmableIssues, boardChosenIssue, boardGroupForm, boardIssueStateText, emptyBoardGroup, boardIssueFacts, emptyBoardArming, toBoardArmRequest, toBoardGroupRequest } from "./boardArming.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

test("an issue says, besides its title, whether it is closed, its labels, whom it is assigned to and its milestone", () => {
  const issue = { ref: "a/b#1", number: 1, title: "t", url: "", body: "", state: "open", assignees: [] as string[], milestone: "", labels: [] as string[], updated_at: "", projects: [] };
  assert.equal(boardIssueFacts(issue, FR_TONGUE), "");
  assert.equal(boardIssueFacts({ ...issue, state: "closed", labels: ["ui", "bug"], assignees: ["octocat", "jc"], milestone: "v5" }, FR_TONGUE), "fermée · ui, bug · @octocat @jc · milestone v5");
});

test("the arming form names its group, the board's first by default, its issue chosen among those read, and is sent with its board", () => {
  const groups = ["backlog", "v5"].map((id) => ({ id, label: id, state: "open", assignee: "", milestone: "", status: "Todo", criteria: "ouvertes", repository: "app", connected: false, kind: "issues", labels: [] }));
  assert.equal(boardArmingGroup(groups, emptyBoardArming())?.id, "backlog");
  assert.equal(boardArmingGroup(groups, { group: "v5", issue: 0, query: "", status: null })?.id, "v5");
  assert.equal(boardArmingGroup([], emptyBoardArming()), undefined);
  assert.deepEqual(toBoardArmRequest("p", { group: "v5", issue: 12, query: "tab", status: "" }), { board: "p", group: "v5", issue: 12 });
  const issue = { ref: "a/b#12", number: 12, title: "t", url: "", body: "", state: "open", assignees: [], milestone: "", labels: [], updated_at: "", projects: [{ project: "Roadmap", status: "Todo" }] };
  const armable = { board: "p", repository: "a/b", group: groups[0]!, statuses: ["Todo"], issues: [{ issue, card: null }] };
  assert.equal(boardChosenIssue(armable, { group: "", issue: 12, query: "", status: null }), issue);
  assert.equal(boardChosenIssue(armable, { group: "", issue: 7, query: "", status: null }), null);
  assert.equal(boardArmingStatus(groups, emptyBoardArming()), "Todo");   // the group's own, while none is chosen
  assert.equal(boardArmingStatus(groups, { group: "", issue: 0, query: "", status: "" }), "");   // all, chosen
  assert.equal(boardIssueStatus(issue), "Todo");
  assert.deepEqual(boardArmableIssues(armable, { group: "", issue: 0, query: "#12", status: "Todo" }, "Todo"), armable.issues);
  assert.deepEqual(boardArmableIssues(armable, emptyBoardArming(), "Done"), []);
  assert.equal(boardChosenIssue(null, { group: "", issue: 12, query: "", status: null }), null);
});

test("an issue group's form starts on open issues assigned to @me, is filled from a group, and says its state in words", () => {
  assert.deepEqual(emptyBoardGroup(), { id: "", label: "", kind: "issues", labels: "", state: "open", assignee: "@me", milestone: "", status: "", repository: "" });
  const g = { id: "bugs", label: "Bugs", state: "all", assignee: "", milestone: "v5", status: "Todo", criteria: "ouvertes ou fermées · milestone « v5 »", repository: "app", connected: false, kind: "issues", labels: [] as string[] };
  assert.deepEqual(boardGroupForm(g), { id: "bugs", label: "Bugs", kind: "issues", labels: "", state: "all", assignee: "", milestone: "v5", status: "Todo", repository: "" });
  assert.equal(boardGroupForm({ ...g, repository: "api", connected: true }).repository, "api");
  assert.deepEqual(["open", "closed", "all", "odd"].map((s) => boardIssueStateText(s, FR_TONGUE)), ["ouvertes", "fermées", "ouvertes ou fermées", "odd"]);
});

test("442:C9 a pull request group's form starts with no assignee and no label, is filled from a group, and sends its labels as a list without milestone nor status", () => {
  assert.deepEqual(emptyBoardGroup("pulls"), { id: "", label: "", kind: "pulls", labels: "", state: "open", assignee: "", milestone: "", status: "", repository: "" });
  const g = { id: "remises", label: "Remises", state: "open", assignee: "", milestone: "", status: "", criteria: "", repository: "app", connected: false, kind: "pulls", labels: ["remise:backend", "api"] };
  const form = boardGroupForm(g);
  assert.deepEqual(form, { id: "remises", label: "Remises", kind: "pulls", labels: "remise:backend, api", state: "open", assignee: "", milestone: "", status: "", repository: "" });
  assert.deepEqual(toBoardGroupRequest({ ...form, id: " remises ", labels: " remise:backend , api,, ", milestone: "v2", status: "Todo" }),
    { id: "remises", label: "Remises", kind: "pulls", labels: ["remise:backend", "api"], state: "open", assignee: "", milestone: "", status: "", repository: "" });
  assert.deepEqual(toBoardGroupRequest({ ...emptyBoardGroup(), id: "todo", label: " À faire ", labels: "ignored", milestone: "v2" }),
    { id: "todo", label: "À faire", kind: "issues", labels: [], state: "open", assignee: "@me", milestone: "v2", status: "", repository: "" });
});
