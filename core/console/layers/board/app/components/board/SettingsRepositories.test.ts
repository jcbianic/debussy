import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardView } from "../../utils/boards.ts";
import SettingsRepositories from "./SettingsRepositories.vue";

type Repo = BoardView["repositories"][number];
const text = (el: Element) => el.textContent!.replace(/\s+/g, " ").trim();
const repo = (id: string, repository: string, more: Partial<Repo> = {}): Repo => ({ id, repository, role: "", default: false, product: false, ...more });
const APP = repo("app", "acme/app", { default: true, role: "l'app" });
const API = repo("api", "acme/api");
const PLACES = { "repositories[0]": 63, "repositories[0].id": 64, "repositories[0].repository": 65, "repositories[0].role": 66, "repositories[0].default": 67, "repositories[1]": 70, "repositories[1].id": 71, "repositories[1].repository": 72 };
const mounted = (props = {}) => mount(SettingsRepositories, { repositories: [APP, API], places: PLACES, linked: true, ...props });
const item = (find: (s: string) => Element | null, id: string) => find(`[data-test=board-settings-repository-${id}]`)!;
const cell = (r: Element, key: string) => text(r.querySelector(`[data-key='repositories.${key}']`)!);

test("each repository says its id, its repository, its role and whether it is the default one, as the view says them", async () => {
  const { find } = await mounted();
  const r = item(find, "app");
  assert.match(cell(r, "id"), /app/);
  assert.match(cell(r, "repository"), /acme\/app/);
  assert.match(cell(r, "role"), /l'app/);
  assert.match(cell(r, "default"), /oui/);
  assert.match(cell(item(find, "api"), "default"), /non/);
});

test("a key the file does not write says its default", async () => {
  const { find } = await mounted();
  assert.match(cell(item(find, "api"), "role"), /par défaut/);
  assert.match(cell(item(find, "api"), "default"), /par défaut/);
});

test("the Product of the instance, which no file names, is one repository by default, with no line to reveal", async () => {
  const { find } = await mounted({ repositories: [repo("product", "acme/p", { default: true, product: true })], places: {} });
  const r = item(find, "product");
  assert.match(cell(r, "repository"), /acme\/p.*Product de l'instance/);
  assert.equal(r.querySelector("[data-test=board-setting-reveal]"), null);
  assert.match(cell(r, "id"), /par défaut/);
});

test("the line of a key reveals it while the editor shows this file", async () => {
  const { find, set, emitted } = await mounted();
  (item(find, "api").querySelector("[data-key='repositories.repository'] [data-test=board-setting-reveal]") as HTMLElement).click();
  assert.deepEqual(emitted.reveal, [[72]]);
  await set({ linked: false });
  assert.equal(find("[data-test=board-setting-reveal]"), null);
});
