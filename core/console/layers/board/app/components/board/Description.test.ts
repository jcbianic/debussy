import { test } from "node:test";
import { nextTick } from "vue";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Description from "./Description.vue";

const long = "Un board qui dit ce qu'il fait. ".repeat(10);

test("a long description is folded to a few lines, and the button unfolds it and folds it again", async () => {
  const { find } = await mount(Description, { text: long });
  const text = find("[data-test=board-description]")!;
  assert.equal(text.getAttribute("data-open"), null);
  assert.equal(text.textContent, long);
  const button = find("[data-test=board-description-toggle]") as HTMLButtonElement;
  assert.equal(button.textContent!.trim(), "Voir plus");
  button.click();
  await nextTick();
  assert.equal(find("[data-test=board-description]")!.getAttribute("data-open"), "true");
  assert.equal(find("[data-test=board-description-toggle]")!.textContent!.trim(), "Voir moins");
});

test("a short description has no button", async () => {
  const { find } = await mount(Description, { text: "Court." });
  assert.equal(find("[data-test=board-description]")!.textContent, "Court.");
  assert.equal(find("[data-test=board-description-toggle]"), null);
});

test("a board with no description draws nothing", async () => {
  const { find } = await mount(Description, { text: "" });
  assert.equal(find("[data-test=board-description]"), null);
});

test("in the header, one line, so a shorter text is already folded: it has the button, and is marked", async () => {
  const text = "Une description qui tiendrait sur deux lignes mais pas sur une : elle dépasse cent caractères, un peu.";
  assert.ok(text.length > 100 && text.length < 160);
  assert.equal((await mount(Description, { text })).find("[data-test=board-description-toggle]"), null);
  const line = await mount(Description, { text, line: true });
  assert.ok(line.find("[data-test=board-description-toggle]"));
  assert.equal(line.find(".board-description")!.getAttribute("data-line"), "true");
});

test("a `limit` lowers the length from which a description folds; without it the threshold stays 160", async () => {
  const text = "x".repeat(120);
  assert.ok((await mount(Description, { text, limit: 90 })).find("[data-test=board-description-toggle]"));
  assert.equal((await mount(Description, { text })).find("[data-test=board-description-toggle]"), null);
});
