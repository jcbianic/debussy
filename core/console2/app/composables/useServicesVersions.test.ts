// Le rythme de relecture de /api/services ne descend pas sous la durée de vie de la pointe gardée par la passerelle (10 min).
import assert from "node:assert/strict";
import test from "node:test";
import { SERVICES_VERSIONS_POLL_MS } from "./useServicesVersions.ts";

test("la relecture de /api/services n'est pas plus fréquente que le TTL de la passerelle", () => {
  assert.ok(SERVICES_VERSIONS_POLL_MS >= 600_000);
});
