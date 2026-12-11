// The logins region's read, on the fake gateway (card 449): read as the page opens and after its acts, never on a period.
import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, startEach } from "../../../../test/composable.ts";
import { useInstanceLogins } from "./useInstanceLogins.ts";

startEach(import.meta.url);

const logins = {
  logins: [
    { login: "jc", name: "Jean-Claude", state: "active", last: true },
    { login: "bob", name: "Bob", state: "invited", last: false },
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

test("449:C3 revoking posts to the login's route and reads the list again; the gateway's refusal is thrown", async () => {
  gateway.on("GET /api/director/logins", logins);
  gateway.on("POST /api/director/logins/bob/revoke", { ...logins, logins: [logins.logins[0], { ...logins.logins[1], state: "revoked" }] });
  const { result, unmount } = await mountComposable(() => useInstanceLogins());
  await result.revoke("bob");
  assert.equal(gateway.to("POST /api/director/logins/bob/revoke").length, 1);
  assert.equal(gateway.to("GET /api/director/logins").length, 2);
  gateway.on("POST /api/director/logins/jc/revoke", () => { throw gateway.failure(409, "dernier", "LAST_LOGIN"); });
  await assert.rejects(() => result.revoke("jc"));
  await unmount();
});
