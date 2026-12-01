import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Setting from "./Setting.vue";

const props = (more = {}) => ({ label: "Nom", value: "Flux", source: "file", line: 12, linked: true, ...more });
const text = (el: Element) => el.textContent!.replace(/\s+/g, " ").trim();

test("a setting the file writes says its value and its line as a short chip, which reveals it: no source text, no « ligne »", async () => {
  const { find, emitted } = await mount(Setting, props({ dataKey: "board.name" }));
  const row = find("[data-key='board.name']")!;
  assert.match(text(row), /Nom\s*Flux\s*L12/);
  assert.doesNotMatch(text(row), /fichier|ligne/);
  (find("[data-test=board-setting-reveal]") as HTMLElement).click();
  assert.deepEqual(emitted.reveal, [[12]]);
});

test("a setting with no place wears a discreet tag « défaut », the phrase of the default in its title, and no link", async () => {
  const { find } = await mount(Setting, props({ line: 0, fallback: "une icône du moteur" }));
  const tag = find("[data-test=board-setting-default]")!;
  assert.equal(text(tag), "défaut");
  assert.equal(tag.getAttribute("title"), "une icône du moteur");
  assert.doesNotMatch(text(find("[data-test=board-setting]")!), /une icône du moteur/);
  assert.equal(find("[data-test=board-setting-reveal]"), null);
});

test("while the editor does not show this file, the line is said but not linked", async () => {
  const { find } = await mount(Setting, props({ linked: false }));
  assert.equal(find("[data-test=board-setting-reveal]"), null);
  assert.match(text(find("[data-test=board-setting]")!), /L12/);
});

test("a setting of this machine says so, with a short link to the board's page, where it is set; it has no line and no tag of default", async () => {
  const { find } = await mount(Setting, props({ source: "machine", line: 0, to: "/boards/flux" }));
  assert.match(text(find("[data-test=board-setting-source]")!), /cette machine/);
  assert.equal(find("[data-test=board-setting-machine]")!.getAttribute("href"), "/boards/flux");
  assert.equal(find("[data-test=board-setting-reveal]"), null);
  assert.equal(find("[data-test=board-setting-default]"), null);
});

test("the link to the board's page can say what is done there", async () => {
  const { find } = await mount(Setting, props({ source: "machine", line: 0, to: "/boards/flux", action: "se coupe sur la page du board" }));
  assert.match(text(find("[data-test=board-setting-machine]")!), /se coupe sur la page du board/);
});

test("a setting of the instance says its source", async () => {
  const { find } = await mount(Setting, props({ source: "instance", line: 0 }));
  assert.match(text(find("[data-test=board-setting-source]")!), /instance/);
});
