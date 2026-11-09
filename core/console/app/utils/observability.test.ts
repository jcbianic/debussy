import { test } from "node:test";
import assert from "node:assert/strict";
import { observabilityTabs } from "./observability.ts";

test("the tabs are the routes that declare one, by their order then their label", () => {
  const routes = [
    { path: "/sessions", meta: {} },
    { path: "/observability/b", meta: { observability: { label: "Compte", order: 20 } } },
    { path: "/observability/a", meta: { observability: { label: "Machine", order: 10 } } },
    { path: "/observability/c", meta: { observability: { label: "Autre", order: 20 } } },
  ];
  assert.deepEqual(observabilityTabs(routes), [
    { to: "/observability/a", label: "Machine" }, { to: "/observability/c", label: "Autre" }, { to: "/observability/b", label: "Compte" },
  ]);
  assert.deepEqual(observabilityTabs([]), []);
});
