import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { inLanguage } from "../../../test/i18n.ts";
import { mount } from "../../../test/mount.ts";
import Welcome from "./Welcome.vue";

async function type(field: Element | null, value: string) {
  (field as HTMLInputElement).value = value;
  field!.dispatchEvent(new Event("input"));
  await nextTick();
}
const submit = (find: (s: string) => Element | null) => find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));

test("a password of twelve characters, typed twice, is handed over as typed", async () => {
  const { find, emitted } = await mount(Welcome, { sending: false, failure: "" });
  await type(find("[data-test=welcome-password]"), " douze car. ok ");
  await type(find("[data-test=welcome-again]"), " douze car. ok ");
  submit(find);
  assert.deepEqual(emitted.give, [[" douze car. ok "]]);
});

test("a password under twelve characters, or typed differently the second time, is not handed over", async () => {
  const { find, emitted } = await mount(Welcome, { sending: false, failure: "" });
  await type(find("[data-test=welcome-password]"), "onze chars!");
  await type(find("[data-test=welcome-again]"), "onze chars!");
  submit(find);
  await nextTick();
  assert.match(find("[data-test=welcome-problem]")!.textContent!, /12/);
  assert.equal(document.activeElement, find("[data-test=welcome-password]"));
  await type(find("[data-test=welcome-password]"), "assez de caractères");
  await type(find("[data-test=welcome-again]"), "autre chose du tout");
  submit(find);
  await nextTick();
  assert.match(find("[data-test=welcome-problem]")!.textContent!, /diffèrent/);
  assert.equal(emitted.give, undefined);
});

test("a refusal of the gateway is said, and the form speaks English in English", async () => {
  const { find } = await mount(Welcome, { sending: false, failure: "INVITATION: cette invitation ne sert plus" });
  assert.match(find("[role=alert]")!.textContent!, /INVITATION/);
  await inLanguage("en", async () => {
    const en = await mount(Welcome, { sending: false, failure: "" });
    assert.equal(en.find("h1")!.textContent, "Welcome");
  });
});

test("every field has a visible label", async () => {
  const { find } = await mount(Welcome, { sending: false, failure: "" });
  for (const field of ["welcome-password", "welcome-again"]) {
    const input = find(`[data-test=${field}]`) as HTMLInputElement;
    assert.ok(input.id && find(`label[for="${input.id}"]`)?.textContent!.trim(), `${field} has no label`);
  }
});

test("the invitation is headed by the kept instance's name; without one, by the word « debussy »", async () => {
  const named = await mount(Welcome, { sending: false, failure: "", name: "Medicis" });
  assert.ok(named.find(".door .curtain__word path"));
  assert.equal(named.find(".door .curtain__word use"), null);
  named.unmount();
  const bare = await mount(Welcome, { sending: false, failure: "" });
  assert.ok(bare.find(".door .curtain__word use"));
});
