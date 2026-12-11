// The logins region on the fake gateway (card 449): the logins and their state, and the notice away from the hub.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import Region from "./LoginsRegion.vue";

startEach(import.meta.url);

const logins = (manages: boolean) => ({
  logins: [
    { login: "jc", name: "Jean-Claude", state: "active", last: true },
    { login: "bob", name: "Bob", state: "invited", last: false },
    { login: "eve", name: "Eve", state: "revoked", last: false },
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

const typed = async (find: (s: string) => Element | null, login: string, name = "") => {
  for (const [s, v] of [["invite-login", login], ["invite-name", name]] as const) {
    const i = find(`[data-test=${s}]`) as HTMLInputElement; i.value = v; i.dispatchEvent(new Event("input"));
  }
  await settle();
};

test("449:C2 inviting sends the login and the name, shows the link from the page's origin, and reads the list again", async () => {
  gateway.on("POST /api/director/logins/carl/invite", { login: "carl", secret: "s3cret" });
  const { find } = await shown(logins(true));
  await typed(find, "carl", "Carl");
  (find("[data-test=invite-submit]") as HTMLElement).click();
  await settle();
  assert.deepEqual(gateway.to("POST /api/director/logins/carl/invite").map((c) => c.body), [{ name: "Carl" }]);
  assert.equal((find("[data-test=invite-link]") as HTMLInputElement).value, `${location.origin}/welcome#s3cret`);
  assert.equal(gateway.to("GET /api/director/logins").length, 2);
});

test("449:C2 « Nouveau lien » on an invited row makes its link again; an active or revoked row has none", async () => {
  gateway.on("POST /api/director/logins/bob/invite", { login: "bob", secret: "again" });
  const { find } = await shown(logins(true));
  assert.equal(find("[data-test=logins-row-jc] [data-test=logins-renew]"), null);
  assert.equal(find("[data-test=logins-row-eve] [data-test=logins-renew]"), null);
  (find("[data-test=logins-row-bob] [data-test=logins-renew]") as HTMLElement).click();
  await settle();
  assert.deepEqual(gateway.to("POST /api/director/logins/bob/invite").map((c) => c.body), [{ name: "" }]);
  assert.match((find("[data-test=invite-link]") as HTMLInputElement).value, /\/welcome#again$/);
});

test("449:C2 a refusal of the gateway is shown under the form and no link is", async () => {
  gateway.on("POST /api/director/logins/jc/invite", () => { throw gateway.failure(409, "le login jc est actif", "ACTIVE"); });
  const { find } = await shown(logins(true));
  await typed(find, "jc");
  (find("[data-test=invite-submit]") as HTMLElement).click();
  await settle();
  assert.equal(find("[data-test=invite-refused]")!.textContent!.trim(), "le login jc est actif");
  assert.equal(find("[data-test=invite-link]"), null);
});

test("449:C6 away from the hub's machine there is no form and no « Nouveau lien »", async () => {
  const { find } = await shown(logins(false));
  assert.equal(find("[data-test=invite-submit]"), null);
  assert.equal(find("[data-test=logins-renew]"), null);
});

const after = (bob: string) => ({ ...logins(true), logins: logins(true).logins.map((l) => (l.login === "bob" ? { ...l, state: bob, last: bob === "active" } : { ...l, last: l.login === "jc" && bob !== "active" })) });
const activeBob = () => ({ ...logins(true), logins: logins(true).logins.map((l) => (l.login === "bob" ? { ...l, state: "active" } : { ...l, last: false })) });

test("449:C3 revoking asks first, then posts and shows the login revoked", async () => {
  gateway.on("GET /api/director/logins", activeBob());
  const { find } = await shown(activeBob());
  gateway.on("POST /api/director/logins/bob/revoke", after("revoked"));
  gateway.on("GET /api/director/logins", after("revoked"));
  (find("[data-test=logins-row-bob] [data-test=logins-revoke]") as HTMLElement).click();
  await settle();
  assert.equal(gateway.to("POST /api/director/logins/bob/revoke").length, 0);
  (find("[data-test=logins-confirm-yes]") as HTMLElement).click();
  await settle();
  assert.equal(gateway.to("POST /api/director/logins/bob/revoke").length, 1);
  assert.equal(find("[data-test=logins-row-bob]")!.getAttribute("data-state"), "revoked");
  assert.equal(find("[data-test=logins-row-bob] [data-test=logins-revoke]"), null);
});

test("449:C4 the only active login cannot be revoked and the screen offers to invite", async () => {
  const { find } = await shown(logins(true));
  (find("[data-test=logins-row-jc] [data-test=logins-revoke]") as HTMLElement).click();
  await settle();
  assert.ok(find("[data-test=logins-last]"));
  assert.equal(gateway.to("POST /api/director/logins/jc/revoke").length, 0);
});

test("449:C4 a refusal of the gateway (the list was stale) is shown and the login stays", async () => {
  gateway.on("POST /api/director/logins/bob/revoke", () => { throw gateway.failure(409, "bob est le dernier login actif", "LAST_LOGIN"); });
  const { find } = await shown(activeBob());
  (find("[data-test=logins-row-bob] [data-test=logins-revoke]") as HTMLElement).click();
  await settle();
  (find("[data-test=logins-confirm-yes]") as HTMLElement).click();
  await settle();
  assert.equal(find("[data-test=logins-revoke-refused]")!.textContent!.trim(), "bob est le dernier login actif");
});
