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

test("with no key, the command that signs in sits above the pasted key, with no button of its own", async () => {
  const { find, findAll } = await mount(Key, idle);
  const command = find("[data-test=account-key-command]")!;
  assert.match(command.textContent!, /debussy account login --harness vibe/);
  const out_ = find("[data-test=account-key]")!;
  assert.ok(command.compareDocumentPosition(find("[data-test=account-key-start]")!) & 4, "the command comes before the pasted key's start");
  assert.equal(findAll("button").length, 1, "only the paste's start is a button");
  assert.ok(out_);
});

test("a login by pasted key under way keeps the command above its field", async () => {
  const { find } = await mount(Key, { ...idle, account: { ...out, login: underway } });
  assert.ok(find("[data-test=account-key-command]")!.compareDocumentPosition(find("[data-test=account-key-field]")!) & 4);
});

test("logging out says the key is not revoked at Mistral", async () => {
  const { find } = await mount(Key, { ...idle, account: keyed });
  assert.match(find("[data-test=account-key-revoke]")!.textContent!, /pas révoquée chez Mistral/);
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

test("the plan Vibe cached is said in words, and unknown until Vibe has run", async () => {
  const text = async (plan: string) => (await mount(Key, { ...idle, account: { ...keyed, plan } })).find("[data-test=account-key-facts]")!.textContent!;
  assert.match(await text("chat"), /Offreabonnement/);
  assert.match(await text("api"), /OffreAPI/);
  assert.match(await text(""), /inconnue tant que Vibe n'a pas tourné/);
  assert.match(await text("mistral_code"), /mistral_code/);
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
    assert.match(keyed_.find("[data-test=account-key-facts]")!.textContent!, /unknown until Vibe has run/);
    assert.match(keyed_.find("[data-test=account-key-revoke]")!.textContent!, /not revoked at Mistral/);
    assert.match((await mount(Key, idle)).find("[data-test=account-key-command]")!.textContent!, /debussy account login --harness vibe/);
  });
});
