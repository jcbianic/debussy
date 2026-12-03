import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import ContractTally from "./ContractTally.vue";

const FULL = { verified: 5, to_see: 1, contested: 1, unproven: 1, unmeasured: 2, promised: 3, off: 2 };

test("309:C5 each state reads by an icon and a word, a zero is omitted, the singular and the plural agree", async () => {
  const { find, findAll } = await mount(ContractTally, { tally: FULL });
  const said = findAll("[data-test=card-tally-item]").map((i) => i.textContent?.replace(/\s+/g, " ").trim());
  assert.deepEqual(said, ["5 vérifiés", "1 à voir", "1 contesté", "1 sans preuve", "2 non mesurés", "3 promis", "2 hors contrat"]);
  for (const i of findAll("[data-test=card-tally-item]")) assert.ok(i.querySelector(".icon-s"), "an icon");
  assert.match(find("[data-test=card-tally]")!.textContent ?? "", /^\s*Contrat :/);
  const few = await mount(ContractTally, { tally: { verified: 1, unproven: 2 } });
  assert.deepEqual(few.findAll("[data-test=card-tally-item]").map((i) => i.textContent?.replace(/\s+/g, " ").trim()), ["1 vérifié", "2 sans preuve"]);
});

test("309:C5 contested and without proof take the alert tone, off contract stays neutral", async () => {
  const { find } = await mount(ContractTally, { tally: FULL });
  const tone = (s: string) => find(`[data-state=${s}]`)!.getAttribute("data-tone");
  assert.equal(tone("contested"), "alert");
  assert.equal(tone("unproven"), "alert");
  assert.equal(tone("off"), "neutral");
  assert.equal(tone("verified"), null);
});
