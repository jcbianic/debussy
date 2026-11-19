import { test } from "node:test";
import assert from "node:assert/strict";
import { observabilityTabs } from "./observability.ts";
import { tk } from "./i18n.ts";
import { tongueOf } from "../../test/i18n.ts";

const tab = (label: Parameters<typeof tk>[0], order?: number, more: object = {}) => ({ observability: { label, order, ...more } });

test("the tabs are the routes that declare one, by their order then their label, said in the reader's language", () => {
  const routes = [
    { path: "/observability/sessions/x", meta: {} },
    { path: "/observability/sessions", meta: tab(tk("shell.home.parts.capacity"), 0, { command: "go.sessions", keys: ["g s"] }) },
    { path: "/observability/b", meta: tab(tk("shell.home.parts.quota"), 20) },
    { path: "/observability/a", meta: tab(tk("shell.home.parts.host"), 10) },
    { path: "/observability/c", meta: tab(tk("shell.home.parts.queue"), 20) },
  ];
  assert.deepEqual(observabilityTabs(routes, tongueOf("fr")), [
    { to: "/observability/sessions", label: "Sessions", command: "go.sessions", keys: ["g s"] },
    { to: "/observability/a", label: "Machine", command: undefined, keys: undefined },
    { to: "/observability/c", label: "File", command: undefined, keys: undefined },
    { to: "/observability/b", label: "Quota", command: undefined, keys: undefined },
  ]);
  assert.deepEqual(observabilityTabs(routes, tongueOf("en")).map((t) => t.label), ["Sessions", "Machine", "Queue", "Quota"]);
  assert.deepEqual(observabilityTabs([], tongueOf("fr")), []);
});
