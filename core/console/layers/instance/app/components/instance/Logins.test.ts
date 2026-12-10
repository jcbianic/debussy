// The logins presenter (card 449): what it draws from what it is given, with no gateway.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { startEach } from "../../../../../test/composable.ts";
import Logins from "./Logins.vue";

startEach(import.meta.url);

const given = (manages: boolean, you = "jc") => ({
  logins: { logins: [{ login: "jc", name: "Jean-Claude", state: "active" }, { login: "bob", name: "Bob", state: "invited" }], manages, you },
});

test("449:C1 a row shows the initial, the name, the login and the state; « vous » is on the badge's alone", async () => {
  const { find } = await mount(Logins, given(true));
  assert.match(find("[data-test=logins-row-bob]")!.textContent!, /B\s*Bob\s*bob\s*Invité/);
  assert.ok(find("[data-test=logins-row-jc] [data-test=logins-you]"));
  assert.equal(find("[data-test=logins-row-bob] [data-test=logins-you]"), null);
  assert.equal(find("[data-test=logins-count]")!.textContent, "2 logins");
});

test("449:C6 the notice shows away from the hub, and not at it", async () => {
  assert.ok((await mount(Logins, given(false))).find("[data-test=logins-away]"));
  assert.equal((await mount(Logins, given(true))).find("[data-test=logins-away]"), null);
});
