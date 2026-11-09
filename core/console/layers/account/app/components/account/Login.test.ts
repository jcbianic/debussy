import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import Login from "./Login.vue";

const idle = { login: null, loggedIn: false, starting: false, sending: false, failure: "" };
const underway = { url: "https://claude.example/oauth", method: "console" as const, started_at: "2026-11-09T10:00:00Z" };

test("with no login under way, it starts one the way chosen", async () => {
  const { find, findAll, emitted } = await mount(Login, idle);
  assert.equal(find("h2")!.textContent, "Connecter Claude Code");
  (find("[data-test=account-login-start]") as HTMLButtonElement).click();
  const console = findAll("[aria-pressed]").find((b) => b.textContent === "Console Anthropic") as HTMLButtonElement;
  console.click();
  await nextTick();
  (find("[data-test=account-login-start]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.start, [["claudeai"], ["console"]]);
});

test("logged in, it offers to change account", async () => {
  const { find } = await mount(Login, { ...idle, loggedIn: true });
  assert.equal(find("h2")!.textContent, "Changer de compte");
});

test("a login under way gives the address, hands over the trimmed code, and starts again the same way", async () => {
  const { find, emitted } = await mount(Login, { ...idle, login: underway });
  assert.equal(find("[data-test=account-login-url]")!.getAttribute("href"), "https://claude.example/oauth");
  const code = find("[data-test=account-login-code]") as HTMLInputElement;
  code.value = "  abc#123 ";
  code.dispatchEvent(new Event("input"));
  await nextTick();
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.send, [["abc#123"]]);
  await nextTick();
  assert.equal(code.value, "");
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));   // no code: the browser of this machine finished it
  (find("[data-test=account-login-again]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.send, [["abc#123"], [""]]);
  assert.deepEqual(emitted.start, [["console"]]);
});

test("a failure is said", async () => {
  const { find } = await mount(Login, { ...idle, failure: "CODE: refusé" });
  assert.match(find("[role=alert]")!.textContent!, /CODE: refusé/);
});
