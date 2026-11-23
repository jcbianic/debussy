import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardPreview } from "../../utils/boardLibrary.ts";
import Screen from "./Screen.vue";

const screen = {
  word: "release", source: "acme/s", version: "abc1234", text: 'name = "Release"\n', name: "Release", states: ["todo", "done"], types: ["feature"],
  posts: [{ place: "dev", agent: "critic", answer: "instance", source: "" }, { place: "qa", agent: "tester", answer: "générique", source: "" }],
  tests: [{ id: "unit", argv: ["pytest", "-q"], cwd: "core", heavy: true }],
  routines: [{ id: "nightly", label: "Nightly", every: 1440, title: "Audit" }],
} as BoardPreview;

const mounted = (more: Partial<BoardPreview> = {}) => mount(Screen, { open: true, screen: { ...screen, ...more }, error: "" });

test("the screen says the grammar read, each post's answer and what the board grants, as written, before the file whole", async () => {
  const { find, findAll } = await mounted();
  const text = find("[data-test=board-screen]")!.textContent!;
  assert.match(text, /release[\s\S]*acme\/s[\s\S]*abc1234/);
  assert.match(text, /Release[\s\S]*todo, done[\s\S]*feature/);
  assert.equal(findAll("[data-test=screen-post]").length, 2);
  assert.match(find("[data-test=screen-grants]")!.textContent!, /unit : pytest -q[\s\S]*core[\s\S]*nightly[\s\S]*Audit/);
  assert.match(find("[data-test=screen-text]")!.textContent!, /name = "Release"/);
});

test("with no agent missing, Pull is open and emits the pull", async () => {
  const { find, emitted } = await mounted();
  assert.equal(find("[data-test=screen-blocked]"), null);
  assert.equal((find("button[type=submit]") as HTMLButtonElement).disabled, false);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.pull, [[]]);
});

test("an agent to pull or unknown is marked with a way to the agents, and Pull is disabled", async () => {
  const { find, findAll } = await mounted({ posts: [...screen.posts, { place: "ux", agent: "designer", answer: "à tirer", source: "acme/s" }, { place: "ops", agent: "ghost", answer: "inconnu", source: "" }] });
  assert.equal(findAll("[data-test=screen-missing]").length, 2);
  assert.match(find("[data-test=screen-missing]")!.textContent!, /ux · designer[\s\S]*acme\/s/);
  assert.equal(find("[data-test=screen-agents-link]")!.getAttribute("href"), "/library?kind=agents");
  assert.equal((find("button[type=submit]") as HTMLButtonElement).disabled, true);
});
