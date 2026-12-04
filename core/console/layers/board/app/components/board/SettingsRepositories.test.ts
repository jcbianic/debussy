import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardClone, BoardView } from "../../utils/boards.ts";
import SettingsRepositories from "./SettingsRepositories.vue";

type Repo = BoardView["repositories"][number];
const text = (el: Element) => el.textContent!.replace(/\s+/g, " ").trim();
const repo = (id: string, repository: string, more: Partial<Repo> = {}): Repo => ({ id, repository, role: "", default: false, product: false, outgoing: false, ...more });
const clone = (repository: string, more: Partial<BoardClone> = {}): BoardClone => ({ repository, path: `/r/${repository}`, present: true, designated: false, ...more });
const APP = repo("app", "acme/app", { default: true, role: "l'app" });
const API = repo("api", "acme/api");
const PLACES = { "repositories[0]": 63, "repositories[0].id": 64, "repositories[1]": 70, "repositories[1].id": 71 };
const mounted = (props = {}) => mount(SettingsRepositories, { repositories: [APP, API], clones: [clone("app"), clone("api", { present: false })], places: PLACES, linked: true, ...props });
const row = (find: (s: string) => Element | null, id: string) => find(`[data-test=board-settings-repository-${id}]`)!;
const cell = (r: Element, key: string) => text(r.querySelector(`[data-key='repositories.${key}']`)!);

test("a row per repository: its id, its owner/name, its role, and the mark of the default one", async () => {
  const { find, findAll } = await mounted();
  assert.deepEqual(findAll("thead th").map((th) => th.textContent), ["Dépôt", "Rôle", "Clone sur cette machine", "Ligne"]);
  const r = row(find, "app");
  assert.equal(cell(r, "id"), "app");
  assert.match(cell(r, "repository"), /acme\/app/);
  assert.match(cell(r, "role"), /l'app/);
  assert.match(cell(r, "default"), /par défaut/);
  assert.equal(row(find, "api").querySelector("[data-key='repositories.default']"), null, "only the default one wears the mark");
});

test("a repository its file marks outgoing wears the mark, the others none", async () => {
  const { find } = await mounted({ repositories: [repo("app", "acme/app", { default: true, outgoing: true }), API] });
  assert.match(cell(row(find, "app"), "outgoing"), /partant/);
  assert.equal(row(find, "api").querySelector("[data-key='repositories.outgoing']"), null);
});

test("the clone says whether it is there, in words and in a mark, and where it is; an absent one makes its row warn", async () => {
  const { find } = await mounted();
  assert.match(text(row(find, "app").querySelector("[data-test=board-clone]")!), /présent/);
  assert.equal(row(find, "app").querySelector("[data-test=board-clone]")!.getAttribute("data-tone"), "ok");
  assert.match(text(row(find, "api").querySelector("[data-test=board-clone]")!), /absent/);
  assert.equal(row(find, "api").getAttribute("data-tone"), "warn");
  assert.equal(text(row(find, "app").querySelector("[data-test=board-clone-path-shown]")!), "/r/app");
  assert.equal(row(find, "app").getAttribute("data-tone"), null);
});

test("a repository with no clone listed says nothing of one", async () => {
  const { find } = await mounted({ clones: [] });
  assert.equal(find("[data-test=board-clone]"), null);
});

test("the Product of the instance, which no file names, is the default repository with no line to reveal, said by default", async () => {
  const { find } = await mounted({ repositories: [repo("product", "acme/p", { default: true, product: true })], clones: [], places: {} });
  const r = row(find, "product");
  assert.match(cell(r, "repository"), /acme\/p.*Product de l'instance/);
  assert.equal(r.querySelector("[data-test=board-setting-reveal]"), null);
  assert.match(text(r), /défaut/);
});

test("the line of a repository is a chip that reveals it while the editor shows this file", async () => {
  const { find, set, emitted } = await mounted();
  const chip = row(find, "api").querySelector("[data-test=board-setting-reveal]") as HTMLElement;
  assert.equal(text(chip), "L70");
  chip.click();
  assert.deepEqual(emitted.reveal, [[70]]);
  await set({ linked: false });
  assert.equal(find("[data-test=board-setting-reveal]"), null);
});

test("each cell is one block and carries its column's label, for the stacked rows of a narrow screen", async () => {
  const { find } = await mounted();
  const cells = [...row(find, "app").querySelectorAll("td")];
  assert.ok(cells.every((td) => td.children.length === 1 && td.children[0]!.tagName === "DIV"));
  assert.equal(cells[2]!.getAttribute("data-l"), "Clone sur cette machine");
});
