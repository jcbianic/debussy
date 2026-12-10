// The logins region on the fake gateway (card 449): the logins and their state, and the notice away from the hub.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import Region from "./LoginsRegion.vue";

startEach(import.meta.url);

const logins = (manages: boolean) => ({
  logins: [
    { login: "jc", name: "Jean-Claude", state: "active" },
    { login: "bob", name: "Bob", state: "invited" },
    { login: "eve", name: "Eve", state: "revoked" },
  ],
  manages,
  you: "jc",
});
const shown = async (body: object) => {
  gateway.on("GET /api/director/logins", body);
  const m = await mount(Region, {});
  await settle();
  return m;
};

test("449:C1 each login is listed with its state, and « vous » marks the badge's", async () => {
  const { find, findAll } = await shown(logins(true));
  assert.deepEqual(findAll("[data-test^=logins-row-]").map((r) => r.getAttribute("data-test")), ["logins-row-jc", "logins-row-bob", "logins-row-eve"]);
  assert.deepEqual(findAll("[data-test^=logins-row-]").map((r) => r.getAttribute("data-state")), ["active", "invited", "revoked"]);
  assert.match(find("[data-test=logins-row-jc]")!.textContent!, /Jean-Claude/);
  assert.match(find("[data-test=logins-row-bob]")!.textContent!, /Invité/);
  assert.match(find("[data-test=logins-row-eve]")!.textContent!, /Révoqué/);
  assert.ok(find("[data-test=logins-row-jc] [data-test=logins-you]"));
  assert.equal(find("[data-test=logins-row-bob] [data-test=logins-you]"), null);
  assert.equal(find("[data-test=logins-count]")!.textContent, "3 logins");
  assert.equal(find("[data-test=logins-away]"), null);
});

test("449:C6 away from the hub's machine the list stays and the region says where logins are managed", async () => {
  const { find, findAll } = await shown(logins(false));
  assert.equal(findAll("[data-test^=logins-row-]").length, 3);
  assert.equal(find("[data-test=logins-away]")!.textContent!.trim(), "Les logins se gèrent depuis le poste du siège");
});

test("a login list that cannot be read says so and reads again on demand", async () => {
  gateway.on("GET /api/director/logins", () => { throw gateway.failure(500, "boom"); });
  const m = await mount(Region, {});
  await settle();
  assert.ok(m.find("[data-test=logins-error]"));
  gateway.on("GET /api/director/logins", logins(true));
  (m.find("[data-test=logins-retry]") as HTMLElement).click();
  await settle();
  assert.equal(m.find("[data-test=logins-error]"), null);
  assert.equal(m.findAll("[data-test^=logins-row-]").length, 3);
});
