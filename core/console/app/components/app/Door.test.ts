import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { inLanguage } from "../../../test/i18n.ts";
import { mount } from "../../../test/mount.ts";
import Door from "./Door.vue";

async function type(field: Element | null, value: string) {
  (field as HTMLInputElement).value = value;
  field!.dispatchEvent(new Event("input"));
  await nextTick();
}

test("with no login set, the key typed is handed over trimmed, and not before there is one", async () => {
  const { find, emitted } = await mount(Door, { asks: "key", sending: false, failure: "" });
  const give = find("[data-test=director-give]") as HTMLButtonElement;
  assert.equal(give.disabled, true);
  assert.equal(find("[data-test=director-name]"), null);
  await type(find("[data-test=director-key-input]"), "  la-clé ");
  assert.equal(give.disabled, false);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.give, [[{ key: "la-clé" }]]);
});

test("once a login is set, it asks the name and the password, the password as typed", async () => {
  const { find, emitted } = await mount(Door, { asks: "login", sending: false, failure: "" });
  const give = find("[data-test=director-give]") as HTMLButtonElement;
  assert.equal(find("[data-test=director-key-input]"), null);
  assert.equal(find("[data-test=director-name]")!.getAttribute("autocomplete"), "username");   // the browser may keep them
  await type(find("[data-test=director-name]"), " jc ");
  assert.equal(give.disabled, true);   // a name alone opens nothing
  await type(find("[data-test=director-password]"), " un mot de passe ");
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.give, [[{ name: "jc", password: " un mot de passe " }]]);
});

test("a refused opening is said", async () => {
  const { find } = await mount(Door, { asks: "login", sending: false, failure: "WRONG_LOGIN: identifiant ou mot de passe incorrect" });
  assert.match(find("[role=alert]")!.textContent!, /WRONG_LOGIN/);
});

test("in English, the door speaks English, its commands untouched", async () => {
  await inLanguage("en", async () => {
    const { find } = await mount(Door, { asks: "key", sending: false, failure: "" });
    assert.equal(find("[data-test=director-key-input]")!.getAttribute("placeholder"), "Director's key");
    assert.match(find(".door__hint")!.textContent!, /^The console opens only to the Director, who presents their key for a day: the link that debussy start prints/);
    assert.equal(find(".door__hint code")!.textContent, "debussy start");
  });
});
