import { test } from "node:test";
import assert from "node:assert/strict";
import { observabilityTabs } from "./observability.ts";

test("the tabs are the routes that declare one, by their order then their label", () => {
  const routes = [
    { path: "/observability/sessions/x", meta: {} },
    { path: "/observability/sessions", meta: { observability: { label: "Sessions", order: 0, command: "go.sessions", keys: ["g s"] } } },
    { path: "/observability/b", meta: { observability: { label: "Compte", order: 20 } } },
    { path: "/observability/a", meta: { observability: { label: "Machine", order: 10 } } },
    { path: "/observability/c", meta: { observability: { label: "Autre", order: 20 } } },
  ];
  assert.deepEqual(observabilityTabs(routes), [
    { to: "/observability/sessions", label: "Sessions", command: "go.sessions", keys: ["g s"] },
    { to: "/observability/a", label: "Machine", command: undefined, keys: undefined },
    { to: "/observability/c", label: "Autre", command: undefined, keys: undefined },
    { to: "/observability/b", label: "Compte", command: undefined, keys: undefined },
  ]);
  assert.deepEqual(observabilityTabs([]), []);
});
