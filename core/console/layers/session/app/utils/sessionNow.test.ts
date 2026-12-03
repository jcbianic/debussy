import { test } from "node:test";
import assert from "node:assert/strict";
import { sessionRunOf } from "./sessionNow.ts";

const NOW = Date.parse("2026-11-19T10:00:00Z");

test("the run is its duration and the last step of its trace; none without a run", () => {
  const detail = { session: { failure: "" }, runs: [{ started_at: "2026-11-19T09:57:20Z", result: "API Error 529" }], steps: [{ kind: "Lit", text: "a" }, { kind: "Read", text: "b" }] } as never;
  assert.deepEqual(sessionRunOf(detail, NOW), { duration: "2 min 40 s", step: { kind: "Read", text: "b" }, error: "API Error 529" });
  assert.equal(sessionRunOf({ ...(detail as object), session: { failure: "Outil manquant" } } as never, NOW)!.error, "Outil manquant");
  assert.equal(sessionRunOf({ runs: [], steps: [] } as never, NOW), null);
  assert.equal(sessionRunOf(null, NOW), null);
});
