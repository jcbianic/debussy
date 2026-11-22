import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import Key from "./Key.vue";

const NONE = { email: "", seen: "", seen_at: null, differs: false };
const out = { harness: "vibe", logged_in: false, method: "", provider: "", email: "", organization: "", plan: "", expires_at: "", hint: "", source: "", login: null, expected: NONE };
const keyed = { ...out, logged_in: true, method: "api_key", provider: "mistral", hint: "abcd", source: ".env" };
const idle = { account: out, starting: false, sending: false, failure: "", leaving: false, logoutFailure: "", checking: false, check: null, checkFailure: "" };
const underway = { url: "https://console.mistral.ai/api-keys", started_at: "2026-11-09T10:00:00Z", wants: "key" };

test("with no key, it says so and starts a login", async () => {
  const { find, emitted } = await mount(Key, idle);
  assert.equal(find("h2")!.textContent, "Mistral Vibe");
  assert.match(find("[data-test=account-key]")!.textContent!, /Aucune clé/);
  (find("[data-test=account-key-start]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.start, [[]]);
});

test("a login under way links to the console and takes the key in a masked field, trimmed, then forgotten", async () => {
  const { find, emitted } = await mount(Key, { ...idle, account: { ...out, login: underway } });
  assert.equal(find("[data-test=account-key-url]")!.getAttribute("href"), "https://console.mistral.ai/api-keys");
  const field = find("[data-test=account-key-field]") as HTMLInputElement;
  assert.equal(field.type, "password");
  assert.equal(field.autocomplete, "off");
  field.value = "  sk-secret-1234 ";
  field.dispatchEvent(new Event("input"));
  await nextTick();
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.send, [["sk-secret-1234"]]);
  await nextTick();
  assert.equal(field.value, "");
});

test("a key given is never drawn back: only its last four characters are", async () => {
  const { find } = await mount(Key, { ...idle, account: keyed });
  const text = find("[data-test=account-key]")!.textContent!;
  assert.match(text, /abcd/);
  assert.match(text, /\.env/);
  assert.equal(find("[data-test=account-key-field]"), null);
});

test("a key in place can be checked, and logged out", async () => {
  const { find, emitted } = await mount(Key, { ...idle, account: keyed });
  (find("[data-test=account-key-check]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.check, [[]]);
  (find("[data-test=account-logout]") as HTMLButtonElement).click();
  await nextTick();
  (find("[data-test=account-logout-confirm]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.logout, [[]]);
});

test("the check says it works, or why not", async () => {
  const ok = { account: keyed, ok: true, why: "", at: "2026-11-09T10:00:00Z" };
  const { find, set } = await mount(Key, { ...idle, account: keyed, check: ok });
  assert.match(find("[data-test=account-key-checked]")!.textContent!, /fonctionne/);
  await set({ check: { ...ok, ok: false, why: "Error: Invalid API key" } });
  assert.match(find("[data-test=account-key-checked]")!.textContent!, /Invalid API key/);
});

test("a failure is said", async () => {
  const { find } = await mount(Key, { ...idle, failure: "KEY_REFUSED: pas pris" });
  assert.match(find("[role=alert]")!.textContent!, /KEY_REFUSED/);
});

test("the section says its words in English too", async () => {
  await inLanguage("en", async () => {
    const out_ = await mount(Key, { ...idle, account: { ...out, login: underway } });
    assert.equal(out_.find("[data-test=account-key-url]")!.textContent, "open the Mistral console");
    assert.equal((out_.find("[data-test=account-key-field]") as HTMLInputElement).placeholder, "Mistral API key");
    const keyed_ = await mount(Key, { ...idle, account: keyed, check: { account: keyed, ok: true, why: "", at: "2026-11-09T10:00:00Z" } });
    assert.match(keyed_.find("[data-test=account-key-verdict]")!.textContent!, /Key …abcd/);
    assert.match(keyed_.find("[data-test=account-key-checked]")!.textContent!, /The key works/);
  });
});
