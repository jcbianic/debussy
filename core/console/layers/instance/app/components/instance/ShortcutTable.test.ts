import { test } from "node:test";
import assert from "node:assert/strict";
import { idling } from "../../../../../test/idle.ts";
import { mount } from "../../../../../test/mount.ts";
import { listsDrawnTo } from "../../../../../app/utils/fromTop.ts";
import ShortcutTable from "./ShortcutTable.vue";

const entry = (id: string, o: Record<string, unknown> = {}) =>
  ({ id, label: id, icon: "i-lucide-radar", group: "go", page: "", own: ["g s"], keys: ["g s"], chosen: false, pages: "", differs: "", ...o });
const SECTIONS = [
  { title: "Aller à", entries: [entry("go.sessions"), entry("go.instance", { own: ["g i"], keys: ["g d", "meta+i"], chosen: true }), entry("go.account", { own: [], keys: [] })] },
  { title: "Page Session", entries: [entry("session.tree", { group: "page", page: "Session", own: ["a"], keys: ["a"] })] },
];

test("each section lists its commands: the keys that act, key by key, the instance's marked, « aucun » when none act", async () => {
  const { findAll, find } = await mount(ShortcutTable, { sections: SECTIONS, draft: {} });
  assert.deepEqual(findAll(".shortcuts__title").map((h) => h.textContent), ["Aller à", "Page Session"]);
  const keys = (id: string) => find(`[data-test="shortcut-${id}"] [data-test=shortcut-keys]`)!;
  assert.deepEqual([...keys("go.instance").querySelectorAll(".shortcuts__key")].map((k) => k.textContent), ["GD", "metaI"]);
  assert.match(keys("go.instance").textContent!, /instance/);
  assert.doesNotMatch(keys("go.sessions").textContent!, /instance/);
  assert.equal(keys("go.account").textContent!.trim(), "aucun");
});

test("a field holds the instance's choice and shows the command's own keys while empty; its buttons say none, or its own", async () => {
  const { find, emitted, set } = await mount(ShortcutTable, { sections: SECTIONS, draft: { "go.instance": "g d, meta+i" } });
  const field = (id: string) => find(`[data-test="shortcut-field-${id}"]`) as HTMLInputElement;
  assert.equal(field("go.instance").value, "g d, meta+i");
  assert.equal(field("go.sessions").value, "");
  assert.equal(field("go.sessions").getAttribute("placeholder"), "g s");
  assert.equal(field("go.account").getAttribute("placeholder"), "aucun");
  field("go.sessions").value = "g x";
  field("go.sessions").dispatchEvent(new Event("input"));
  assert.deepEqual(emitted["update:draft"]!.at(-1), [{ "go.instance": "g d, meta+i", "go.sessions": "g x" }]);
  await set({ draft: emitted["update:draft"]!.at(-1)![0] });
  (find('[data-test="shortcut-none-session.tree"]') as HTMLElement).click();
  assert.deepEqual(emitted["update:draft"]!.at(-1), [{ "go.instance": "g d, meta+i", "go.sessions": "g x", "session.tree": "aucun" }]);
  (find('[data-test="shortcut-own-go.instance"]') as HTMLElement).click();
  assert.equal((emitted["update:draft"]!.at(-1)![0] as Record<string, string>)["go.instance"], "");
});

test("UX 95: a command is read by its label, a board's by the board's name, never by its id, which is copied", async () => {
  const board = entry("go.boards.kvpd7v", { label: "Boutique" });
  const { find, emitted } = await mount(ShortcutTable, { sections: [{ title: "Aller à", entries: [board] }], draft: {} });
  const what = find('[data-test="shortcut-go.boards.kvpd7v"] .shortcuts__what')!;
  assert.equal(what.textContent!.trim(), "Boutique");
  assert.doesNotMatch(find("[data-test=shortcuts]")!.textContent!, /kvpd7v/);
  (what.querySelector("[data-test=copy-id]") as HTMLElement).click();
  assert.deepEqual(emitted.copy, [["go.boards.kvpd7v"]]);
});

test("UX 95: a command several pages declare says which, and where its key is another's", async () => {
  const shared = entry("card.focus", { pages: "Page Carte, Page Artefact", differs: "F sur la page Carte, prise par Plein écran sur la page Artefact" });
  const { find } = await mount(ShortcutTable, { sections: [{ title: "Page Carte", entries: [shared, entry("session.tree")] }], draft: {} });
  assert.equal(find("[data-test=shortcut-pages]")!.textContent, "Page Carte, Page Artefact");
  assert.match(find("[data-test=shortcut-differs]")!.textContent!, /prise par Plein écran/);
  assert.equal(find('[data-test="shortcut-session.tree"] small'), null);
});

test("a long table is drawn from its top, its sections as they come; what is typed in a field draws its row again alone", async (t) => {
  idling(t);
  const sections = [{ title: "Aller à", entries: Array.from({ length: 28 }, (_, i) => entry(`go.${i}`)) }, { title: "Page Carte", entries: Array.from({ length: 12 }, (_, i) => entry(`card.${i}`)) }, { title: "Page Session", entries: [entry("session.tree")] }];
  const { findAll, set, updates } = await mount(ShortcutTable, { sections, draft: {} });
  const drawn = () => [findAll(".shortcuts__row").length, findAll(".shortcuts__title").map((h) => h.textContent)];
  assert.deepEqual(drawn(), [30, ["Aller à", "Page Carte"]]);
  await listsDrawnTo();
  assert.deepEqual(drawn(), [41, ["Aller à", "Page Carte", "Page Session"]]);
  updates();
  await set({ draft: { "go.3": "g x" } });
  assert.equal(updates().ShortcutRow, 1);
});
