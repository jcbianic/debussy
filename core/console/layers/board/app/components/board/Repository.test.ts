import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import type { BoardClone } from "../../utils/boards.ts";
import Repository from "./Repository.vue";

const clone = (path: string, present = false, designated = false, repository = "product"): BoardClone => ({ path, present, designated, repository });
const props = (more = {}) => ({ clones: [clone("/r/clones/b")], busy: false, failure: "", paths: {}, ...more });

test("the form to designate another path is folded: the clone itself is said by the table of the repositories, not by this block", async () => {
  const { find } = await mount(Repository, props());
  assert.equal(find("[data-test=board-clone]"), null);
  assert.equal(find("[data-test=board-clone-path-shown]"), null);
  assert.equal(find("[data-test=board-clone-make]"), null);
  const folded = find("details[data-test=board-clone-designate-fold]")!;
  assert.equal(folded.hasAttribute("open"), false);
  assert.match(folded.querySelector("summary")!.textContent!, /Désigner un autre chemin/);
});

test("the facts of the repositories are the section's, no longer this block's: it keeps the form", async () => {
  const { find } = await mount(Repository, props());
  assert.equal(find("[data-test=board-repository]"), null);
  assert.equal(find("[data-test=board-migration]"), null);
});

test("each repository has its clone and its path to designate, acting on its own repository", async () => {
  const two = [clone("/r/clones/b", true, false, "app"), clone("/r/clones/b+api", false, true, "api")];
  const paths: unknown[] = [];
  const { find, findAll, emitted } = await mount(Repository, props({ clones: two, paths: { app: "/a" }, "onUpdate:paths": (p: unknown) => paths.push(p) }));
  assert.equal(findAll("[data-test=board-clone-block]").length, 2);
  assert.match(findAll("[data-test=board-clone-block]")[0]!.textContent!, /app/);
  assert.match(findAll("[data-test=board-clone-block]")[1]!.textContent!, /api/);
  const api = find("[data-test=board-clone-block][data-repository=api]")!;
  const input = api.querySelector("[data-test=board-clone-path]") as HTMLInputElement;
  input.value = "/srv/api";
  input.dispatchEvent(new Event("input"));
  await nextTick();
  assert.deepEqual(paths, [{ app: "/a", api: "/srv/api" }]);  // the others' typing is kept
  api.querySelector("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.designate, [["api"]]);
});

test("a path is designated through the page's model, and a refusal is shown", async () => {
  const paths: unknown[] = [];
  const { find, emitted } = await mount(Repository, props({ failure: "le chemin d'un clone est absolu", "onUpdate:paths": (p: unknown) => paths.push(p) }));
  const input = find("[data-test=board-clone-path]") as HTMLInputElement;
  input.value = "/srv/b";
  input.dispatchEvent(new Event("input"));
  await nextTick();
  assert.deepEqual(paths, [{ product: "/srv/b" }]);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.designate, [["product"]]);
  assert.match(find("[data-test=board-clone-error]")!.textContent!, /absolu/);
});

test("a board with no clone says nothing and offers nothing", async () => {
  const { find } = await mount(Repository, props({ clones: [] }));
  assert.equal(find("[data-test=board-clone-path]"), null);
});
