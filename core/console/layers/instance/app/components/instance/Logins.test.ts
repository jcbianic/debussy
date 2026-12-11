// The logins presenter (card 449): what it draws from what it is given, with no gateway.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { settle, startEach } from "../../../../../test/composable.ts";
import Logins from "./Logins.vue";

startEach(import.meta.url);

const given = (manages: boolean, you = "jc") => ({
  logins: { logins: [{ login: "jc", name: "Jean-Claude", state: "active", last: true }, { login: "bob", name: "Bob", state: "invited", last: false }], manages, you },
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

const three = (you = "jc") => ({
  logins: {
    logins: [{ login: "jc", name: "Jean-Claude", state: "active", last: false }, { login: "bob", name: "Bob", state: "active", last: false }, { login: "eve", name: "Eve", state: "revoked", last: false }],
    manages: true,
    you,
  },
});
const click = async (el: Element | null) => { (el as HTMLElement).click(); await settle(); };

test("449:C3 « Révoquer » is on a login that is not revoked, at the hub's machine alone", async () => {
  const at = await mount(Logins, three());
  assert.ok(at.find("[data-test=logins-row-bob] [data-test=logins-revoke]"));
  assert.equal(at.find("[data-test=logins-row-eve] [data-test=logins-revoke]"), null);
  assert.equal((await mount(Logins, { logins: { ...three().logins, manages: false } })).find("[data-test=logins-revoke]"), null);
});

test("449:C3 the confirmation says what falls and asks before it emits", async () => {
  const m = await mount(Logins, three());
  await click(m.find("[data-test=logins-row-bob] [data-test=logins-revoke]"));
  assert.match(m.find("[data-test=logins-confirm]")!.textContent!, /Bob/);
  assert.equal(m.find("[data-test=logins-self]"), null);
  assert.equal(m.emitted.revoke, undefined);
  await click(m.find("[data-test=logins-confirm-yes]"));
  assert.deepEqual(m.emitted.revoke, [["bob"]]);
});

test("449:C3 one's own login is confirmed with the return to the door said", async () => {
  const m = await mount(Logins, three());
  await click(m.find("[data-test=logins-row-jc] [data-test=logins-revoke]"));
  assert.ok(m.find("[data-test=logins-self]"));
  await click(m.find("[data-test=logins-confirm-no]"));
  assert.equal(m.find("[data-test=logins-confirm]"), null);
  assert.equal(m.emitted.revoke, undefined);
});

test("449:C4 the only active login is refused on screen, with « Inviter un Directeur » and no way to confirm", async () => {
  const only = { logins: { logins: [{ login: "jc", name: "Jean-Claude", state: "active", last: true }, { login: "bob", name: "Bob", state: "invited", last: false }], manages: true, you: "jc" } };
  const m = await mount(Logins, only);
  await click(m.find("[data-test=logins-row-jc] [data-test=logins-revoke]"));
  assert.ok(m.find("[data-test=logins-last]"));
  assert.equal(m.find("[data-test=logins-confirm-yes]"), null);
  await click(m.find("[data-test=logins-last-invite]"));
  assert.deepEqual(m.emitted.invite, [[]]);
  assert.ok(m.find("[data-test=logins-row-bob] [data-test=logins-revoke]"));  // an invited login may fall
});

test("449:C4 a refusal of the gateway is shown in the confirmation", async () => {
  const m = await mount(Logins, { ...three(), refused: "dernier login actif", refusedFor: "bob" });
  await click(m.find("[data-test=logins-row-bob] [data-test=logins-revoke]"));
  assert.equal(m.find("[data-test=logins-revoke-refused]")!.textContent!.trim(), "dernier login actif");
});

test("449:C4 the presenter shows what the gateway says is the last login, and computes nothing from the list", async () => {
  const flagged = { logins: { logins: [{ login: "jc", name: "J", state: "active", last: false }, { login: "bob", name: "B", state: "active", last: true }], manages: true, you: "jc" } };
  const m = await mount(Logins, flagged);
  await click(m.find("[data-test=logins-row-jc] [data-test=logins-revoke]"));
  assert.ok(m.find("[data-test=logins-confirm-yes]"));   // two active, jc is not flagged: asked, not refused
  assert.equal(m.find("[data-test=logins-last]"), null);
  await click(m.find("[data-test=logins-row-bob] [data-test=logins-revoke]"));
  assert.ok(m.find("[data-test=logins-last]"));
});
