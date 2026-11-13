import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import type { BoardClone, BoardView } from "../../utils/boards.ts";
import Repository from "./Repository.vue";

const board = (repositories: BoardView["repositories"], migration = ""): BoardView => ({
  id: "b", name: "B", description: "", routines: [], presets: [], preset: "", modified: false, watch: null, created_at: "", updated_at: "", requester: "director", requester_name: "director", start: "todo",
  states: [{ id: "todo", label: "todo", start: true, sources: null, when: "", end: "", fold: false, master: null, demandable: [] }], columns: [], types: [], issues: [],
  master: { function: "board-master", agents: [{ agent: "board-master", weight: 1, share: 100 }] }, activity: { first: "awaits", late: 0 },
  repositories, migration, problem: "", icon: "kanban", color: "", is_self: false, group: "", group_rank: 0, capacity: 0, state_capacity: {}, state_pause: {}, paused: false, model: "", post: false,
});
const repo = (id: string, repository: string, isDefault = false, role = "", product = false) => ({ id, repository, role, default: isDefault, product });
const clone = (path: string, present = false, designated = false, repository = "product"): BoardClone => ({ path, present, designated, repository });
const props = (more = {}) => ({ board: board([repo("product", "acme/p", true, "", true)]), clones: [clone("/r/clones/b")], busy: false, failure: "", paths: {}, ...more });

test("the repository and the clone are said in words, and a clone not made yet can be made", async () => {
  const { find, emitted } = await mount(Repository, props());
  assert.match(find("[data-test=board-repository]")!.textContent!, /Dépôtacme\/p \(le Product de l'instance\)/);
  assert.equal(find("[data-test=board-clone]")!.textContent, "celui de Debussy, dans le runtime de l'instance — pas encore cloné");
  (find("[data-test=board-clone-make]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.clone, [["product"]]);
});

test("several repositories are a line each, the default one marked; one to migrate says what to write", async () => {
  const many = board([repo("app", "acme/app", true, "l'app"), repo("api", "acme/api"), repo("doc", "acme/doc")], '[[repositories]]\nid = "app"\n');
  const { find, findAll, set } = await mount(Repository, props({ board: many }));
  assert.equal(findAll("[data-test=board-repository] dt").length, 4);  // three repositories and the clone
  assert.match(find("[data-test=board-repository]")!.textContent!, /Dépôt appacme\/app \(par défaut\) — l'app/);
  assert.match(find("[data-test=board-migration]")!.textContent!, /à migrer[\s\S]*\[\[repositories\]\]/);
  await set({ board: board([repo("app", "acme/app", true)]) });
  assert.equal(find("[data-test=board-migration]"), null);
});

test("each repository has its clone, its path to designate and its button, acting on its own repository", async () => {
  const many = board([repo("app", "acme/app", true), repo("api", "acme/api")]);
  const two = [clone("/r/clones/b", true, false, "app"), clone("/r/clones/b+api", false, true, "api")];
  const paths: unknown[] = [];
  const { find, findAll, emitted } = await mount(Repository, props({ board: many, clones: two, paths: { app: "/a" }, "onUpdate:paths": (p: unknown) => paths.push(p) }));
  assert.equal(findAll("[data-test=board-clone-block]").length, 2);
  assert.match(find("[data-test=board-repository]")!.textContent!, /Clone app\/r\/clones\/b.*Clone api\/r\/clones\/b\+api/);
  const api = find("[data-test=board-clone-block][data-repository=api]")!;
  assert.equal(api.querySelectorAll("[data-test=board-clone-make]").length, 1);  // only the clone not made yet has its button
  assert.equal(find("[data-test=board-clone-block][data-repository=app] [data-test=board-clone-make]"), null);
  (api.querySelector("[data-test=board-clone-make]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.clone, [["api"]]);
  const input = api.querySelector("[data-test=board-clone-path]") as HTMLInputElement;
  input.value = "/srv/api";
  input.dispatchEvent(new Event("input"));
  await nextTick();
  assert.deepEqual(paths, [{ app: "/a", api: "/srv/api" }]);  // the others' typing is kept
  api.querySelector("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.designate, [["api"]]);
});

test("no way to clone what is there, nowhere, or with no repository", async () => {
  const { find, set } = await mount(Repository, props({ clones: [clone("/r/clones/b", true)] }));
  assert.equal(find("[data-test=board-clone-make]"), null);
  await set({ clones: [clone("")] });
  assert.equal(find("[data-test=board-clone-make]"), null);
  await set({ clones: [clone("/r/clones/b")], board: board([]) });
  assert.equal(find("[data-test=board-clone-make]"), null);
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

test("a post's board has no repository section: the core refuses it one", async () => {
  const { find } = await mount(Repository, props({ board: { ...board([]), model: "poste", post: true, master: null } }));
  assert.equal(find("[data-test=board-repository]"), null);
  assert.equal(find("[data-test=board-clone-path]"), null);
});
