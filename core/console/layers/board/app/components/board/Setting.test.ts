import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Setting from "./Setting.vue";

const props = (more = {}) => ({ label: "Nom", value: "Flux", source: "file", line: 12, linked: true, ...more });
const text = (el: Element) => el.textContent!.replace(/\s+/g, " ").trim();

test("a setting the file writes says its value, its source and its line, and the link reveals it", async () => {
  const { find, emitted } = await mount(Setting, props({ dataKey: "board.name" }));
  const row = find("[data-key='board.name']")!;
  assert.match(text(row), /Nom\s*Flux/);
  assert.match(text(find("[data-test=board-setting-source]")!), /fichier/);
  (find("[data-test=board-setting-reveal]") as HTMLElement).click();
  assert.deepEqual(emitted.reveal, [[12]]);
});

test("a setting with no place says « par défaut », with what the default does, and no link", async () => {
  const { find } = await mount(Setting, props({ line: 0, fallback: "une icône du moteur" }));
  assert.match(text(find("[data-test=board-setting]")!), /par défaut : une icône du moteur/);
  assert.equal(find("[data-test=board-setting-reveal]"), null);
});

test("while the editor does not show this file, the line is said but not linked", async () => {
  const { find } = await mount(Setting, props({ linked: false }));
  assert.equal(find("[data-test=board-setting-reveal]"), null);
  assert.match(text(find("[data-test=board-setting]")!), /ligne 12/);
});

test("a setting of this machine says so and leads to the board's page, where it is set; it has no line", async () => {
  const { find } = await mount(Setting, props({ source: "machine", line: 0, to: "/boards/flux" }));
  assert.match(text(find("[data-test=board-setting-source]")!), /cette machine/);
  assert.equal(find("[data-test=board-setting-machine]")!.getAttribute("href"), "/boards/flux");
  assert.equal(find("[data-test=board-setting-reveal]"), null);
  assert.doesNotMatch(text(find("[data-test=board-setting]")!), /par défaut/);
});

test("the link to the board's page can say what is done there", async () => {
  const { find } = await mount(Setting, props({ source: "machine", line: 0, to: "/boards/flux", action: "se coupe sur la page du board" }));
  assert.match(text(find("[data-test=board-setting-machine]")!), /se coupe sur la page du board/);
});
test("a setting says its source, a space, a dot, a space, then « par défaut »: never « fichier· par défaut »", async () => {
  const { find } = await mount(Setting, { label: "Nom", value: "x", source: "file", line: 0 });
  assert.match(find("[data-test=board-setting]")!.textContent!, /fichier · par défaut/);
});

test("a setting written in the file says its source, a dot and its line, apart", async () => {
  const { find } = await mount(Setting, { label: "Nom", value: "x", source: "file", line: 4 });
  assert.match(find("[data-test=board-setting]")!.textContent!, /fichier · ligne 4/);
});
