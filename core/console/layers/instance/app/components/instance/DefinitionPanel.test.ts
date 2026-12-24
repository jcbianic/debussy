import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { Instance } from "../../utils/instance.ts";
import DefinitionPanel from "./DefinitionPanel.vue";

const running: Instance = { folder: "/d", id: "demo", name: "Démo", version: "0.3.0", icon: null, language: "fr", product: "acme/demo", ports: { gateway: 3151, console: 3150 } };
const props = (o: Record<string, unknown> = {}) => ({ running, defined: running, changes: [], problem: "", busy: false, restarting: false, sending: false, ...o });
const changedValues = (findAll: (s: string) => Element[]) => findAll("dd[data-changed]").map((d) => d.textContent);

test("as it runs: the file applied, nothing marked", async () => {
  const { find, findAll } = await mount(DefinitionPanel, props());
  assert.equal(find("[data-test=definition-state]")!.textContent, "appliquée");
  assert.equal(find("[data-test=definition-state]")!.getAttribute("data-tone"), "ok");
  assert.deepEqual(changedValues(findAll), []);
  assert.equal(findAll("dd")[4]!.textContent, "—");
});

test("a changed file: its fields shown as they are now, those a restart would change marked", async () => {
  const defined = { ...running, name: "Démo II", icon: "logo.svg" };
  const changes = [{ field: "name", running: "Démo", defined: "Démo II" }, { field: "icon", running: null, defined: "logo.svg" }];
  const { find, findAll } = await mount(DefinitionPanel, props({ defined, changes }));
  assert.equal(find("[data-test=definition-state]")!.textContent, "modifiée");
  assert.deepEqual(changedValues(findAll), ["Démo II", "logo.svg"]);
});

test("the ports are shown, and marked when the file now says others", async () => {
  const shown = await mount(DefinitionPanel, props());
  const label = shown.findAll("dt").find((dt) => dt.textContent === "Ports (debussy.toml)")!;
  assert.equal(label.nextElementSibling!.textContent, "gateway 3151 · console 3150");
  const defined = { ...running, ports: { gateway: 3251, console: 3250 } };
  const changes = [{ field: "ports", running: "gateway 3151 · console 3150", defined: "gateway 3251 · console 3250" }];
  const moved = await mount(DefinitionPanel, props({ defined, changes }));
  assert.deepEqual(changedValues(moved.findAll), ["gateway 3251 · console 3250"]);
});

test("a file that does not read: what runs is shown, and said; no icon is written in it", async () => {
  const { find, findAll } = await mount(DefinitionPanel, props({ defined: null, problem: "BAD_INSTANCE: x" }));
  assert.equal(find("[data-test=definition-state]")!.textContent, "illisible");
  assert.equal(findAll("dd")[0]!.textContent, "Démo");
  assert.match(find(".instance-panel__hint")!.textContent!, /ne se lit pas/);
  assert.ok((find("[data-test=instance-icon-change]") as HTMLButtonElement).disabled);
});

test("an image picked is emitted as the new icon, and the picker emptied for the next one", async () => {
  const { find, emitted, set } = await mount(DefinitionPanel, props());
  const input = find("[data-test=instance-icon-file]") as HTMLInputElement;
  assert.match(input.accept, /image\/png/);
  const image = new File(["<svg/>"], "logo.svg", { type: "image/svg+xml" });
  Object.defineProperty(input, "files", { value: [image], configurable: true });
  input.dispatchEvent(new Event("change"));
  assert.deepEqual(emitted.icon, [[image]]);
  Object.defineProperty(input, "files", { value: [], configurable: true });
  input.dispatchEvent(new Event("change"));
  assert.equal(emitted.icon!.length, 1);
  await set({ sending: true });
  assert.ok((find("[data-test=instance-icon-change]") as HTMLButtonElement).disabled);
});

test("the restart is confirmed, then asked", async () => {
  const { find, emitted } = await mount(DefinitionPanel, props());
  (find("[data-test=instance-restart]") as HTMLButtonElement).click();
  await Promise.resolve();
  (find("[data-test=instance-restart-confirm]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.restart, [[]]);
});

test("whether the file changed is not read yet: it is said neither applied nor changed", async () => {
  const { find, findAll } = await mount(DefinitionPanel, props({ defined: null, changes: undefined }));
  assert.equal(find("[data-test=definition-state]")!.textContent, "…");
  assert.equal(find("[data-test=definition-state]")!.getAttribute("data-tone"), "neutral");
  assert.equal(find(".instance-panel__hint")!.textContent!.trim(), "…");
  assert.equal(findAll("dd")[0]!.textContent, "Démo", "what runs is known");
});
