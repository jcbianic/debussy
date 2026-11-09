import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { Instance } from "../../utils/instance.ts";
import DefinitionPanel from "./DefinitionPanel.vue";

const running: Instance = { folder: "/d", id: "demo", name: "Démo", version: "0.3.0", icon: null, product: "acme/demo", dev: false };
const props = (o: Record<string, unknown> = {}) => ({ running, defined: running, changes: [], problem: "", busy: false, restarting: false, ...o });
const changedValues = (findAll: (s: string) => Element[]) => findAll("dd[data-changed]").map((d) => d.textContent);

test("as it runs: the file applied, nothing marked", async () => {
  const { find, findAll } = await mount(DefinitionPanel, props());
  assert.equal(find("[data-test=definition-state]")!.textContent, "appliquée");
  assert.equal(find("[data-test=definition-state]")!.getAttribute("data-tone"), "ok");
  assert.deepEqual(changedValues(findAll), []);
  assert.equal(findAll("dd")[4]!.textContent, "—");   // no icon
});

test("a changed file: its fields shown as they are now, those a restart would change marked", async () => {
  const defined = { ...running, name: "Démo II", icon: "logo.svg" };
  const changes = [{ field: "name", running: "Démo", defined: "Démo II" }, { field: "icon", running: null, defined: "logo.svg" }];
  const { find, findAll } = await mount(DefinitionPanel, props({ defined, changes }));
  assert.equal(find("[data-test=definition-state]")!.textContent, "modifiée");
  assert.deepEqual(changedValues(findAll), ["Démo II", "logo.svg"]);
});

test("a file that does not read: what runs is shown, and said", async () => {
  const { find, findAll } = await mount(DefinitionPanel, props({ defined: null, problem: "BAD_INSTANCE: x" }));
  assert.equal(find("[data-test=definition-state]")!.textContent, "illisible");
  assert.equal(findAll("dd")[0]!.textContent, "Démo");
  assert.match(find(".instance-panel__hint")!.textContent!, /ne se lit pas/);
});

test("the restart is confirmed, then asked", async () => {
  const { find, emitted } = await mount(DefinitionPanel, props());
  (find("[data-test=instance-restart]") as HTMLButtonElement).click();
  await Promise.resolve();
  (find("[data-test=instance-restart-confirm]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.restart, [[]]);
});
