// The instance's boards pages' presenters in English: the words are the catalogue's, the data stays as the instance wrote it.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import IssueGroups from "./IssueGroups.vue";
import SettingsRepositories from "./SettingsRepositories.vue";
import Repository from "./Repository.vue";
import WorkflowFacts from "./WorkflowFacts.vue";

const text = (find: (s: string) => Element | null, s: string) => find(s)!.textContent!.replace(/\s+/g, " ").trim();

test("the issue groups say their words in English: none yet, then a group with its filters", async () => {
  const form = { id: "", label: "", kind: "issues", labels: "", state: "open", assignee: "@me", milestone: "", status: "", repository: "" };
  const repositories = [{ id: "app", repository: "acme/app", product: false, default: true, role: "" }];
  await inLanguage("en", async () => {
    const none = await mount(IssueGroups, { groups: [], repositories, busy: false, failure: "", form });
    assert.equal(text(none.find, "[data-test=board-groups-none]"), "No group: the board does not arm a card from an issue or a PR yet.");
    assert.equal(none.find("[data-test=board-group-set]")!.textContent!.trim(), "Set");
    const group = { id: "bugs", label: "Bugs", state: "all", assignee: "", milestone: "", status: "", repository: "app", connected: true, criteria: "", repositories: [], kind: "issues", labels: [] };
    const some = await mount(IssueGroups, { groups: [group], repositories, busy: false, failure: "", form });
    assert.match(text(some.find, "[data-test=board-group-bugs]"), /open or closed.*anyone.*any.*any/);
  });
});

test("the repositories' table says the clone's state, and the fold the way to designate another path, in English", async () => {
  await inLanguage("en", async () => {
    const clones = [{ repository: "app", path: "/srv/app", designated: true, present: false }];
    const table = await mount(SettingsRepositories, { repositories: [{ id: "app", repository: "acme/app", role: "", default: true, product: false }], clones, places: {}, linked: false });
    assert.equal(text(table.find, "[data-test=board-clone]"), "missing");
    assert.match(text(table.find, "[data-test=board-settings-repository-app]"), /path designated — not cloned yet.*\/srv\/app|\/srv\/app.*path designated — not cloned yet/);
    const { find } = await mount(Repository, { clones, busy: false, failure: "", paths: {} });
    assert.equal(text(find, "[data-test=board-clone-block] summary"), "Designate another path");
    assert.equal(find("[data-test=board-clone-designate]")!.textContent!.trim(), "Designate");
  });
});

test("what the workflow's selection requires is said in English, and says what to click before any is selected", async () => {
  const flow = { states: [{ id: "todo", label: "To do", line: 2, start: true, end: "", anywhere: false, entry: [], types: [], steward: "", recruits: [], produces: [] }], edges: [], types: [], steward: "", watch: null, agents: [], unplaced: [] } as unknown;
  const facts = { type: "", director: { name: "Jean", face: null } };
  await inLanguage("en", async () => {
    const empty = await mount(WorkflowFacts, { flow, selected: "", ...facts });
    assert.equal(text(empty.find, ".board-none"), "Click a state or a link of the drawing to read what it requires.");
    const one = await mount(WorkflowFacts, { flow, selected: "todo", ...facts });
    assert.match(text(one.find, "[data-test=board-flow-facts]"), /A card is born there\..*Show it in the text/);
  });
});
