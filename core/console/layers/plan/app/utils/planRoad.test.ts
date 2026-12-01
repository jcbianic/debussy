import { test } from "node:test";
import assert from "node:assert/strict";
import { planAfter, planHorizonWord } from "./planRoad.ts";
import { tongueOf } from "../../../../test/i18n.ts";

const tile = (key: string) => ({ kind: "intake" as const, intake: { key } as never });
const columns = [{ key: "now", tiles: [tile("intake:1"), tile("intake:2")] }, { key: "next", tiles: [] }, { key: "", tiles: [tile("intake:3")] }];

test("an intake dropped on a column goes after its last one, and after the one it is dropped on when it is dropped on one", () => {
  assert.equal(planAfter(columns, "now", "intake:3"), "intake:2");
  assert.equal(planAfter(columns, "next", "intake:3"), "");
  assert.equal(planAfter(columns, "now", "intake:3", "intake:1"), "intake:1");
  assert.equal(planAfter(columns, "now", "intake:2"), "intake:1");   // it does not follow itself
  assert.equal(planAfter(columns, "now", "intake:2", "intake:2"), "intake:1");
});

test("an horizon is named from the catalogue when it is one of the three, else by its key, and none is « Sans horizon »", () => {
  const fr = tongueOf("fr");
  assert.deepEqual(["now", "next", "later", "", "q3"].map((k) => planHorizonWord(fr, k)), ["Maintenant", "Ensuite", "Plus tard", "Sans horizon", "q3"]);
});
