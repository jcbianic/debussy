// The instance's boards pages' presenters in English: the words are the catalogue's, the data stays as the instance wrote it.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import type { BoardView } from "../../utils/boards.ts";
import IssueGroups from "./IssueGroups.vue";
import Repository from "./Repository.vue";
import WorkflowFacts from "./WorkflowFacts.vue";

const text = (find: (s: string) => Element | null, s: string) => find(s)!.textContent!.replace(/\s+/g, " ").trim();

test("the issue groups say their words in English: none yet, then a group with its filters", async () => {
  const form = { id: "", label: "", state: "open", assignee: "@me", milestone: "", status: "", repository: "" };
  const repositories = [{ id: "app", repository: "acme/app", product: false, default: true, role: "" }];
  await inLanguage("en", async () => {
    const none = await mount(IssueGroups, { groups: [], repositories, busy: false, failure: "", form });
    assert.equal(text(none.find, "[data-test=board-groups-none]"), "No group: the board does not arm a card from an issue yet.");
    assert.equal(none.find("[data-test=board-group-set]")!.textContent!.trim(), "Set");
    const group = { id: "bugs", label: "Bugs", state: "all", assignee: "", milestone: "", status: "", repository: "app", connected: true, criteria: "", repositories: [] };
    const some = await mount(IssueGroups, { groups: [group], repositories, busy: false, failure: "", form });
    assert.match(text(some.find, "[data-test=board-group-bugs]"), /open or closed.*anyone.*any.*any/);
  });
});

test("the repository fold says the clone's state and the way to designate another path in English", async () => {
  const board = { id: "flux", post: false, migration: "", repositories: [{ id: "app", repository: "acme/app", product: true, default: true, role: "" }] } as unknown as BoardView;
  await inLanguage("en", async () => {
    const { find } = await mount(Repository, { board, clones: [{ repository: "app", path: "/srv/app", designated: true, present: false }], busy: false, failure: "", paths: {} });
    assert.equal(text(find, "[data-test=board-clone]"), "path designated — not cloned yet");
    assert.match(text(find, "[data-test=board-repository]"), /Repository.*acme\/app \(the instance's Product\).*Clone.*\/srv\/app/);
    assert.equal(find("[data-test=board-clone-designate]")!.textContent!.trim(), "Designate");
  });
});

test("what the workflow's selection requires is said in English, and says what to click before any is selected", async () => {
  const flow = { states: [{ id: "todo", label: "To do", line: 2, start: true, end: "", anywhere: false, needs: [], types: [] }], edges: [] } as unknown as NonNullable<Parameters<typeof mount>[1]>["flow"];
  await inLanguage("en", async () => {
    const empty = await mount(WorkflowFacts, { flow, selected: "" });
    assert.equal(text(empty.find, ".board-none"), "Click a state or a link of the drawing to read what it requires.");
    const one = await mount(WorkflowFacts, { flow, selected: "todo" });
    assert.match(text(one.find, "[data-test=board-flow-facts]"), /A card is born there\..*Show it in the text/);
  });
});
