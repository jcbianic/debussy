// The invitation form (card 449): what it draws from what it is given, and what it asks; no gateway.
import { test } from "node:test";
import { nextTick } from "vue";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { startEach } from "../../../../../test/composable.ts";
import Invite from "./LoginsInvite.vue";

startEach(import.meta.url);

const logins = [{ login: "jc", name: "Jean-Claude", state: "active" }, { login: "bob", name: "Bob", state: "invited" }];
const form = (o: Record<string, unknown> = {}) => mount(Invite, { logins, link: "", refused: "", busy: false, loopback: false, ...o });
const type = async (el: Element | null, value: string) => { const i = el as HTMLInputElement; i.value = value; i.dispatchEvent(new Event("input")); await nextTick(); };

test("449:C2 the form asks for the login and the name it was typed", async () => {
  const { find, emitted } = await form();
  await type(find("[data-test=invite-login]"), "carl");
  await type(find("[data-test=invite-name]"), "Carl");
  (find("[data-test=invite-submit]") as HTMLElement).click();
  assert.deepEqual(emitted.invite, [["carl", "Carl"]]);
});

test("449:C2 the link is shown to copy, with its rules: once, a day, a channel of one's own", async () => {
  const { find } = await form({ link: "http://hub:3150/welcome#abc", issued: "carl" });
  assert.equal((find("[data-test=invite-link]") as HTMLInputElement).value, "http://hub:3150/welcome#abc");
  assert.match(find("[data-test=invite-rules]")!.textContent!, /une fois.*24 h.*canal/s);
  assert.equal(find("[data-test=invite-loopback]"), null);
  assert.equal((await form()).find("[data-test=invite-link]"), null);
});

test("on a loopback hub the link says it opens on this machine alone", async () => {
  const { find } = await form({ link: "http://127.0.0.1:3150/welcome#abc", issued: "carl", loopback: true });
  assert.ok(find("[data-test=invite-loopback]"));
});

test("a login typed that is invited already sends back to its row, and renews its link on demand", async () => {
  const { find, emitted } = await form();
  await type(find("[data-test=invite-login]"), "bob");
  assert.ok(find("[data-test=invite-already]"));
  (find("[data-test=invite-already-renew]") as HTMLElement).click();
  assert.deepEqual(emitted.invite, [["bob", ""]]);
  await type(find("[data-test=invite-login]"), "carl");
  assert.equal(find("[data-test=invite-already]"), null);
});

test("449:C2 a refusal of the gateway is shown under the form, with its words", async () => {
  const { find } = await form({ refused: "le login jc est actif" });
  assert.equal(find("[data-test=invite-refused]")!.textContent!.trim(), "le login jc est actif");
});
