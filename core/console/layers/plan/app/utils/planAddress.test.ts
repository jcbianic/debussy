import { test } from "node:test";
import assert from "node:assert/strict";
import { planPath, planTab, planTabQuery, planTabs } from "./planAddress.ts";
import { PLAN_COMMANDS } from "./planCommands.ts";
import { CONSOLE_COMMANDS } from "../../../../app/utils/keys.ts";
import { tongueOf } from "../../../../test/i18n.ts";

test("the page is /plan, and its view is read from ?vue=, an odd value being the triage", () => {
  assert.equal(planPath(), "/plan");
  assert.equal(planTab({}), "tri");
  assert.equal(planTab({ vue: "route" }), "route");
  assert.equal(planTab({ vue: ["route", null] }), "route");
  assert.equal(planTab({ vue: "autre" }), "tri");
});

test("the triage has a plain address, the road its own", () => {
  assert.deepEqual(planTabQuery("tri"), {});
  assert.deepEqual(planTabQuery("route"), { vue: "route" });
});

test("the tabs are the triage then the road, each a link to its address", () => {
  assert.deepEqual(planTabs(tongueOf("fr")), [{ id: "tri", to: "/plan", label: "À trier" }, { id: "route", to: "/plan?vue=route", label: "Feuille de route" }]);
});

test("no key of the page meets a key of the global map, the console's gestures or another command of the page", () => {
  const taken = ["g h", "g o", "g s", "g c", "g k", "g p", "u", "c", "/", "?", "meta+k", "meta+b", "meta+shift+b"];
  const own = PLAN_COMMANDS.list.flatMap((c) => c.keys ?? []);
  assert.equal(new Set(own).size, own.length);
  for (const k of own) assert.ok(!taken.includes(k) && !k.startsWith("g "), `${k} is taken`);
  for (const c of Object.values(CONSOLE_COMMANDS)) for (const k of c.keys) assert.ok(!own.includes(k));
});

test("the page declares the keys of the sorting: rank, clarify, merge, drop, undo, next, previous, capture", () => {
  const keys = Object.fromEntries(PLAN_COMMANDS.list.map((c) => [c.id, c.keys]));
  assert.deepEqual(keys, {
    "plan.rank": ["r"], "plan.clarify": ["p"], "plan.merge": ["m"], "plan.drop": ["x"], "plan.undo": ["z"],
    "plan.next": ["j"], "plan.previous": ["k"], "plan.capture": ["n"],
  });
});
