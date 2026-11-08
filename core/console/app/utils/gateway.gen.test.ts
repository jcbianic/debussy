// Les types de la passerelle sont ceux de son OpenAPI : gateway.gen.ts est ce que scripts/gateway-types.mjs rend de gateway.openapi.json.
// (L'autre moitié, que ce document est bien celui de la passerelle, est core/tests/test_console_types.py.)
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { DOCUMENT, TYPES, render } from "../../scripts/gateway-types.mjs";

test("gateway.gen.ts is generated from the gateway's OpenAPI, as it is now", async () => {
  const fresh = await render(JSON.parse(readFileSync(DOCUMENT, "utf-8")));
  assert.equal(readFileSync(TYPES, "utf-8"), fresh, "run `pnpm gen:gateway` in core/console");
});
