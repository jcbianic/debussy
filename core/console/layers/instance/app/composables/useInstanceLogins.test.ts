// The logins region's read, on the fake gateway (card 449): read as the page opens and after its acts, never on a period.
import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, startEach } from "../../../../test/composable.ts";
import { useInstanceLogins } from "./useInstanceLogins.ts";

startEach(import.meta.url);

const logins = {
  logins: [
    { login: "jc", name: "Jean-Claude", state: "active" },
    { login: "bob", name: "Bob", state: "invited" },
  ],
  manages: true,
  you: "jc",
};

test("449:C1 the logins are read when the page opens, once", async () => {
  gateway.on("GET /api/director/logins", logins);
  const { result, unmount } = await mountComposable(() => useInstanceLogins());
  assert.deepEqual(result.logins.value, logins);
  assert.equal(gateway.to("GET /api/director/logins").length, 1);
  await unmount();
});

test("449:C1 a read that fails is said, and read again on demand", async () => {
  gateway.on("GET /api/director/logins", () => { throw gateway.failure(500, "boom"); });
  const { result, unmount } = await mountComposable(() => useInstanceLogins());
  assert.equal(result.logins.value, null);
  assert.ok(result.error.value);
  gateway.on("GET /api/director/logins", logins);
  await result.refresh();
  assert.deepEqual(result.logins.value, logins);
  await unmount();
});
