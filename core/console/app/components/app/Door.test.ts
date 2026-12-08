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
  assert.equal(find("[data-test=director-login]")!.getAttribute("autocomplete"), "username");   // the browser may keep them
  await type(find("[data-test=director-login]"), " jc ");
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.equal(emitted.give, undefined);   // a login alone opens nothing
  assert.equal(document.activeElement, find("[data-test=director-password]"));
  await type(find("[data-test=director-password]"), " un mot de passe ");
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.give, [[{ login: "jc", password: " un mot de passe " }]]);
});

test("a refused opening is said", async () => {
  const { find } = await mount(Door, { sending: false, failure: "WRONG_LOGIN: login ou mot de passe incorrect" });
  assert.match(find("[role=alert]")!.textContent!, /WRONG_LOGIN/);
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
  assert.equal(login.find("h1.door__title")!.textContent, "Debussy");   // read by a screen, drawn by the scene's word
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
  assert.equal(find(".curtain__by-name")!.textContent, "Medicis · ");   // shown alone below 520 px, where the drawn name goes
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
