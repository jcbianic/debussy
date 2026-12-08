import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { nextTick } from "vue";
import { inLanguage } from "../../../test/i18n.ts";
import { mount } from "../../../test/mount.ts";
import Found from "./Found.vue";

const base = { asksKey: false, sending: false, failure: "" };
const field = (name: string) => document.querySelector(`[data-test=found-${name}]`) as HTMLInputElement | null;
async function type(name: string, value: string) {
  field(name)!.value = value;
  field(name)!.dispatchEvent(new Event("input"));
  await nextTick();
}
const submit = async (find: (s: string) => Element | null) => { find("form")!.dispatchEvent(new Event("submit", { cancelable: true })); await nextTick(); };
async function fill(over: Record<string, string> = {}) {
  const values = { login: "jc", name: "", password: "x".repeat(12), again: "x".repeat(12), ...over };
  for (const [name, value] of Object.entries(values)) if (field(name)) await type(name, value);
}

test("with the key in the link, the form has no key field and the focus is on the login", async () => {
  const { find } = await mount(Found, base);
  assert.equal(find("[data-test=found-key]"), null);
  assert.equal(document.activeElement, field("login"));
  assert.equal(find("h1.door__title")!.textContent, "Créer le premier login");
});

test("413:C6 without the key, it is the first field and takes the focus", async () => {
  const { find } = await mount(Found, { ...base, asksKey: true });
  const key = field("key")!;
  assert.equal(find(".door__field input"), key);
  assert.equal(key.getAttribute("type"), "password");
  assert.equal(key.getAttribute("autocomplete"), "off");
  assert.equal(document.activeElement, key);
});

for (const [name, over, problem, text] of [
  ["login", { login: "1jc" }, "login", /minuscule d'abord/],
  ["name", { name: "a".repeat(61) }, "name", /sur une ligne, 60/],
  ["password", { password: "court", again: "court" }, "password", /moins de 12/],
  ["again", { again: "autre chose" }, "again", /deux mots de passe diffèrent/],
] as const) {
  test(`413:C5 a ${problem} that does not fit is said once, pointed at and focused, and nothing is sent`, async () => {
    const { find, emitted } = await mount(Found, base);
    await fill(over);
    await submit(find);
    assert.equal(emitted.found, undefined);
    assert.equal(document.querySelectorAll("[role=alert]").length, 1);
    assert.match(find("[role=alert]")!.textContent!, text);
    assert.equal(field(name)!.getAttribute("aria-invalid"), "true");
    assert.match(field(name)!.getAttribute("aria-describedby")!, new RegExp(find("[role=alert]")!.id));
    assert.equal(document.activeElement, field(name));
    assert.equal(document.querySelectorAll("[aria-invalid=true]").length, 1);
  });
}

test("a valid send hands over the key, the login and the name trimmed, the password as typed", async () => {
  const { find, emitted } = await mount(Found, { ...base, asksKey: true });
  await fill({ key: " la-cle ", login: " jc ", name: " Jean ", password: " un mot de passe ", again: " un mot de passe " });
  await submit(find);
  assert.deepEqual(emitted.found, [[{ key: "la-cle", login: "jc", name: "Jean", password: " un mot de passe " }]]);
  assert.equal(find("[role=alert]"), null);
});

test("without the key asked, the key handed over is empty: the page has the link's", async () => {
  const { find, emitted } = await mount(Found, base);
  await fill();
  await submit(find);
  assert.deepEqual(emitted.found, [[{ key: "", login: "jc", name: "", password: "x".repeat(12) }]]);
});

test("a required field left empty takes the focus, without a message", async () => {
  const { find, emitted } = await mount(Found, { ...base, asksKey: true });
  await submit(find);
  assert.equal(document.activeElement, field("key"));
  await fill({ key: "k", login: "" });
  await submit(find);
  assert.equal(document.activeElement, field("login"));
  await fill({ login: "jc", password: "", again: "" });
  await submit(find);
  assert.equal(document.activeElement, field("password"));
  assert.equal(find("[role=alert]"), null);
  assert.equal(emitted.found, undefined);
});

test("the button is never disabled, and while sending a second send hands nothing over", async () => {
  const { find, emitted, set } = await mount(Found, base);
  assert.equal(find("[data-test=found-give]")!.hasAttribute("disabled"), false);
  assert.equal(find("[data-test=found-give]")!.textContent!.trim(), "Créer le login et entrer");
  await fill();
  await set({ sending: true });
  assert.equal(find("[data-test=found-give]")!.textContent!.trim(), "Création…");
  await submit(find);
  assert.equal(emitted.found, undefined);
});

test("a refusal of the gateway is said and points at its field", async () => {
  const { find, set } = await mount(Found, base);
  await fill();
  await set({ failure: "Ce login ne convient pas", failField: "login" });
  assert.match(find("[role=alert]")!.textContent!, /ne convient pas/);
  assert.equal(field("login")!.getAttribute("aria-invalid"), "true");
  assert.equal(document.activeElement, field("login"));
});

test("after a wrong key, the key field appears empty and takes the focus; the other fields keep what was typed", async () => {
  const { find, set } = await mount(Found, base);
  await fill({ name: "Jean" });
  await set({ asksKey: true, failure: "Cette clé n'est pas celle du hub.", failField: "key" });
  await nextTick();
  assert.equal(field("key")!.value, "");
  assert.equal(document.activeElement, field("key"));
  assert.equal(field("key")!.getAttribute("aria-invalid"), "true");
  assert.equal(field("login")!.value, "jc");
  assert.equal(field("name")!.value, "Jean");
  assert.equal(field("password")!.value, "x".repeat(12));
  assert.ok(find("[role=alert]"));
});

test("a key that the link made needless goes, and the focus is on the login", async () => {
  const { set } = await mount(Found, { ...base, asksKey: true });
  await set({ asksKey: false });
  await nextTick();
  assert.equal(field("key"), null);
  assert.equal(document.activeElement, field("login"));
});

test("the browser may keep the account: username, name, new-password twice", async () => {
  await mount(Found, base);
  assert.deepEqual(["login", "name", "password", "again"].map((n) => field(n)!.getAttribute("autocomplete")), ["username", "name", "new-password", "new-password"]);
  for (const n of ["login", "name", "password", "again"]) {
    const input = field(n)!;
    assert.ok(document.querySelector(`label[for="${input.id}"]`)!.textContent!.trim());
  }
});

test("in English, the form speaks English, its commands untouched", async () => {
  await inLanguage("en", async () => {
    const { find } = await mount(Found, { ...base, asksKey: true });
    assert.deepEqual([...document.querySelectorAll("label")].map((l) => l.textContent), ["Hub key", "Login", "Display name", "Password", "Password, again"]);
    assert.equal(find("h1.door__title")!.textContent, "Create the first login");
    assert.match(find(".door__under")!.textContent!, /link from debussy start carries it.*director\.key/);
    assert.equal(find("[data-test=found-give]")!.textContent!.trim(), "Create the login and enter");
  });
});

test("no text of the form says it protects or secures anything (ADR 0027, D5)", () => {
  for (const lang of ["fr", "en"]) {
    const found = JSON.parse(readFileSync(new URL(`../../../i18n/locales/${lang}.json`, import.meta.url), "utf8")).shell.found;
    for (const text of Object.values<string>(found)) assert.doesNotMatch(text, /prot[èe]g|s[ée]cur|protect|secur/i);
  }
});
