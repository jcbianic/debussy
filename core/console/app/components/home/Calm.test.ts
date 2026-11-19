import { test } from "node:test";
import assert from "node:assert/strict";
import { inLanguage } from "../../../test/i18n.ts";
import { mount } from "../../../test/mount.ts";
import Calm from "./Calm.vue";

test("nothing awaits: a plain sentence and the way back to the board", async () => {
  const { find } = await mount(Calm, { resume: { id: "debussy", name: "Debussy" } });
  assert.match(find("[data-test=home-calm]")!.textContent!, /Rien n'attend votre décision/);
  const go = find("[data-test=home-resume]")!;
  assert.equal(go.getAttribute("href"), "/boards/debussy");
  assert.match(go.textContent!, /Reprendre le board Debussy/);
});

test("without a board, it leads to the instance to define one", async () => {
  const { find } = await mount(Calm, { resume: null });
  assert.equal(find("[data-test=home-resume]"), null);
  assert.equal(find("[data-test=home-no-board]")!.getAttribute("href"), "/instance");
});

test("in English, the sentence and the way back are in English", async () => {
  await inLanguage("en", async () => {
    const { find } = await mount(Calm, { resume: { id: "debussy", name: "Debussy" } });
    assert.match(find("[data-test=home-calm]")!.textContent!, /Nothing waits for your decision/);
    assert.match(find("[data-test=home-resume]")!.textContent!, /Resume the board Debussy/);
  });
});
