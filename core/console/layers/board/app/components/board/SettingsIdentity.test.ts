import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import SettingsIdentity from "./SettingsIdentity.vue";

const board = (more = {}) => ({ id: "flux", name: "Flux", description: "Le flux", icon: "kanban", color: "", is_self: false, group: "", model: "", bounded: false, steward: { function: "board-steward", agent: "a1", agent_name: "Lead" }, ...more });
const props = (more = {}) => ({ board: board(), places: { board: 1, "board.name": 2, "board.description": 3 }, linked: true, team: 3, ...more });
const row = (find: (s: string) => Element | null, key: string) => find(`[data-key='board.${key}']`)!;
const text = (el: Element) => el.textContent!.replace(/\s+/g, " ").trim();

test("the identity says each key of [board], its value read in the view, with the line the file gives it", async () => {
  const { find, emitted } = await mount(SettingsIdentity, props());
  assert.match(text(row(find, "name")), /Nom\s*Flux/);
  assert.match(text(row(find, "description")), /Le flux/);
  (row(find, "name").querySelector("[data-test=board-setting-reveal]") as HTMLElement).click();
  assert.deepEqual(emitted.reveal, [[2]]);
});

test("a key the file does not write is by default, with the view's own value", async () => {
  const { find } = await mount(SettingsIdentity, props({ board: board({ icon: "rocket" }) }));
  assert.match(text(row(find, "icon")), /rocket.*par défaut/);
  assert.equal(row(find, "icon").querySelector("[data-test=board-setting-reveal]"), null);
});

test("what is shown is what the view says: the steward's post follows the holder's name", async () => {
  const { find, set } = await mount(SettingsIdentity, props());
  assert.match(text(row(find, "steward")), /Lead/);
  await set({ board: board({ steward: { function: "board-steward", agent: "a1", agent_name: "Chef" } }) });
  assert.match(text(row(find, "steward")), /Chef/);
  assert.doesNotMatch(text(row(find, "steward")), /Lead/);
  await set({ board: board({ steward: null }) });
  assert.match(text(row(find, "steward")), /aucun/);
});

test("the team is bounded or not, and the board of the instance, its group and its model are said", async () => {
  const { find, set } = await mount(SettingsIdentity, props());
  assert.match(text(row(find, "recruits")), /non bornée/);
  assert.match(text(row(find, "self")), /non/);
  await set({ board: board({ bounded: true, is_self: true, model: "poste", group: "Équipe" }) });
  assert.match(text(row(find, "recruits")), /bornée : 3/);
  assert.match(text(row(find, "self")), /oui/);
  assert.match(text(row(find, "model")), /poste/);
  assert.match(text(find("[data-test=board-setting-group]")!), /Équipe.*instance/);
});

test("without a link while the editor shows another text", async () => {
  const { find } = await mount(SettingsIdentity, props({ linked: false }));
  assert.equal(find("[data-test=board-setting-reveal]"), null);
});
