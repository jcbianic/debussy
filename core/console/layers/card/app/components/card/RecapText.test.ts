import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardRecap } from "../../utils/cards.ts";
import RecapText from "./RecapText.vue";

const recap = (text: string): CardRecap => ({ card: 1, text, at: "2026-11-09T10:00:00Z", by: "id-1", by_name: "archiviste" });

test("the recap draws the archivist's words and Debussy's figures as markdown, and says who wrote it", async () => {
  const { find, findAll } = await mount(RecapText, { recap: recap("Ce qui a été fait.\n\n## Chiffres\n\n- coût : 1,50 $\n- runs : 3\n") });
  assert.match(find("[data-test=card-recap-by]")!.textContent!, /archiviste/);
  assert.match(find("[data-test=card-recap-text]")!.textContent!, /Ce qui a été fait\./);
  assert.deepEqual(findAll("[data-test=card-recap-text] li").map((li) => li.textContent), ["coût : 1,50 $", "runs : 3"]);
});

test("the title is the component's own, not another's", async () => {
  const { find } = await mount(RecapText, { recap: recap("x") });
  assert.ok(find(".card-kept__title"));
  assert.equal(find(".timeline__title"), null);
});

test("what the recap says cannot run: a script in it is text", async () => {
  const { find } = await mount(RecapText, { recap: recap("<script>alert(1)</script>") });
  assert.equal(find("[data-test=card-recap-text] script"), null);
});
