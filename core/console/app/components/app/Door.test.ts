import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { nextTick } from "vue";
import { inLanguage } from "../../../test/i18n.ts";
import { mount } from "../../../test/mount.ts";
import Door from "./Door.vue";

async function type(field: Element | null, value: string) {
  (field as HTMLInputElement).value = value;
  field!.dispatchEvent(new Event("input"));
  await nextTick();
}

test("it asks the login and the password, the password as typed", async () => {
  const { find, emitted } = await mount(Door, { sending: false, failure: "" });
  assert.equal(find("[data-test=director-login]")!.getAttribute("autocomplete"), "username");
  await type(find("[data-test=director-login]"), " jc ");
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.equal(emitted.give, undefined);
  assert.equal(document.activeElement, find("[data-test=director-password]"));
  await type(find("[data-test=director-password]"), " un mot de passe ");
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.give, [[{ login: "jc", password: " un mot de passe " }]]);
});

test("UX 94: a refused opening is said, and points at both fields, since it does not say which is wrong", async () => {
  const { find } = await mount(Door, { sending: false, failure: "Identifiant ou mot de passe incorrect." });
  assert.equal(find("[role=alert]")!.textContent, "Identifiant ou mot de passe incorrect.");
  for (const field of ["director-login", "director-password"]) {
    assert.equal(find(`[data-test=${field}]`)!.getAttribute("aria-invalid"), "true", field);
    assert.equal(find(`[data-test=${field}]`)!.getAttribute("aria-describedby"), find("[role=alert]")!.id, field);
  }
});

test("UX 94: the first field is « Identifiant », and an empty send says which field is wanted, that one alone pointed at, until it is given", async () => {
  const { find, emitted } = await mount(Door, { sending: false, failure: "" });
  const [login, password] = [find("[data-test=director-login]")!, find("[data-test=director-password]")!];
  assert.equal(find(`label[for="${login.id}"]`)!.textContent, "Identifiant");
  submit(find);
  await nextTick();
  assert.equal(find("[role=alert]")!.textContent, "Saisissez votre identifiant.");
  assert.deepEqual([login, password].map((f) => f.getAttribute("aria-invalid")), ["true", null]);
  assert.equal(login.getAttribute("aria-describedby"), find("[role=alert]")!.id);
  await type(login, "jc");
  submit(find);
  await nextTick();
  assert.equal(find("[role=alert]")!.textContent, "Saisissez votre mot de passe.");
  assert.deepEqual([login, password].map((f) => f.getAttribute("aria-invalid")), [null, "true"]);
  await type(password, "un mot de passe");
  submit(find);
  await nextTick();
  assert.equal(find("[role=alert]"), null);
  assert.equal(emitted.give?.length, 1);
});

test("in English, the door speaks English, its commands untouched", async () => {
  await inLanguage("en", async () => {
    const { find } = await mount(Door, { sending: false, failure: "" });
    assert.deepEqual([...document.querySelectorAll("label")].map((l) => l.textContent), ["Login", "Password"]);
    assert.equal(find("[data-test=director-give]")!.textContent!.trim(), "Open the console");
  });
});

test("every field has a visible label", async () => {
  const login = await mount(Door, { sending: false, failure: "" });
  for (const field of ["director-login", "director-password"]) {
    const input = login.find(`[data-test=${field}]`) as HTMLInputElement;
    assert.equal(input.tagName, "INPUT");
    const label = login.find(`label[for="${input.id}"]`);
    assert.ok(input.id && label && label.textContent!.trim(), `${field} has no label`);
      }
  assert.equal(login.find("h1.door__title")!.textContent, "Debussy");
});

test("the failure is in the cartouche as an alert", async () => {
  const { find } = await mount(Door, { sending: false, failure: "WRONG_LOGIN: non" });
  assert.equal(find(".door__error[role=alert]")!.textContent!.includes("WRONG_LOGIN"), true);
});

test("no text of the door says it protects or secures anything (ADR 0027, D5)", () => {
  for (const lang of ["fr", "en"]) {
    const door = JSON.parse(readFileSync(new URL(`../../../i18n/locales/${lang}.json`, import.meta.url), "utf8")).shell.door;
    assert.equal(door.hintLogin, undefined);
    for (const text of Object.values<string>(door)) assert.doesNotMatch(text, /prot[èe]g|s[ée]cur|protect|secur/i);
  }
});

const submit = (find: (s: string) => Element | null) => find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));

test("the focus is on the first field as soon as the door is drawn", async () => {
  const login = await mount(Door, { sending: false, failure: "" });
  assert.equal(document.activeElement, login.find("[data-test=director-login]"));
  login.unmount();
});

test("an empty send hands nothing over and puts the focus on the first empty field", async () => {
  const { find, emitted } = await mount(Door, { sending: false, failure: "" });
  submit(find);
  assert.equal(emitted.give, undefined);
  assert.equal(document.activeElement, find("[data-test=director-login]"));
  await type(find("[data-test=director-login]"), "jc");
  submit(find);
  assert.equal(emitted.give, undefined);
  assert.equal(document.activeElement, find("[data-test=director-password]"));
});

test("after a refusal the focus is on the password, its text selected, the error pointed at, the name kept", async () => {
  const { find, set } = await mount(Door, { sending: false, failure: "" });
  await type(find("[data-test=director-login]"), "jc");
  await type(find("[data-test=director-password]"), "pas le bon");
  (find("[data-test=director-login]") as HTMLInputElement).focus();
  const password = find("[data-test=director-password]") as HTMLInputElement;
  assert.equal(password.getAttribute("aria-invalid"), null);
  await set({ failure: "WRONG_LOGIN: non" });
  assert.equal(document.activeElement, password);
  assert.equal(password.selectionStart, 0);
  assert.equal(password.selectionEnd, "pas le bon".length);
  assert.equal(password.getAttribute("aria-invalid"), "true");
  assert.equal(password.getAttribute("aria-describedby"), find("[role=alert]")!.id);
  assert.equal((find("[data-test=director-login]") as HTMLInputElement).value, "jc");
});

test("while sending, the button says it is opening", async () => {
  const { find, set } = await mount(Door, { sending: false, failure: "" });
  assert.equal(find("[data-test=director-give]")!.textContent!.trim(), "Ouvrir la console");
  await set({ sending: true });
  assert.equal(find("[data-test=director-give]")!.textContent!.trim(), "Ouverture…");
});

test("the door is headed by the kept instance's name; without one, by the word « debussy »", async () => {
  const named = await mount(Door, { sending: false, failure: "", name: "Medicis" });
  assert.ok(named.find(".door .curtain__word path"));
  assert.equal(named.find(".door .curtain__word use"), null);
  named.unmount();
  const bare = await mount(Door, { sending: false, failure: "" });
  assert.ok(bare.find(".door .curtain__word use"));
});

test("with a kept instance, the door carries the mention and the name's text fallback, as the cartouche does", async () => {
  const { find } = await mount(Door, { sending: false, failure: "", name: "Medicis", version: "v0.4.2" });
  assert.match(find(".curtain__by")!.textContent!, /propulsé par Debussy v0\.4\.2/);
  assert.equal(find(".curtain__by-name")!.textContent, "Medicis · ");
});

test("with no kept instance, the door carries no mention", async () => {
  const { find } = await mount(Door, { sending: false, failure: "" });
  assert.equal(find(".curtain__by"), null);
});

test("after a founding that was another tab's, the login typed is kept, the note says so and is no alert, and the focus is on the password", async () => {
  const { find } = await mount(Door, { sending: false, failure: "", login: "jc", existed: true });
  assert.equal((find("[data-test=director-login]") as HTMLInputElement).value, "jc");
  assert.match(find("[data-test=door-existed]")!.textContent!, /déjà un login/);
  assert.match(find("[data-test=door-existed]")!.textContent!, /debussy director invite <login>/);
  assert.equal(find("[role=alert]"), null);
  assert.equal(document.activeElement, find("[data-test=director-password]"));
});

test("without a founding that was another's, the door has no note", async () => {
  const { find } = await mount(Door, { sending: false, failure: "" });
  assert.equal(find("[data-test=door-existed]"), null);
});

test("the phone is offered only where the console has an address a phone can reach", async () => {
  const here = await mount(Door, { sending: false, failure: "" });
  assert.equal(here.find("[data-test=door-phone]"), null);
  const { find } = await mount(Door, { sending: false, failure: "", phone: "http://192.168.1.20:3150" });
  assert.ok(find("form [data-test=door-phone]"));
});
