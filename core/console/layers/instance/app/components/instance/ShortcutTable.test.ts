import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import ShortcutTable from "./ShortcutTable.vue";

const entry = (id: string, o: Record<string, unknown> = {}) =>
  ({ id, label: id, icon: "i-lucide-radar", group: "go", page: "", own: ["g s"], keys: ["g s"], chosen: false, ...o });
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
