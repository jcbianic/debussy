import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import Login from "./Login.vue";

const idle = { login: null, starting: false, sending: false, failure: "" };
const underway = { url: "https://claude.example/oauth", started_at: "2026-11-09T10:00:00Z" };

test("with no login under way, it starts one", async () => {
  const { find, emitted } = await mount(Login, idle);
  assert.equal(find("h2")!.textContent, "Connecter Claude Code");
  (find("[data-test=account-login-start]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.start, [[]]);
});

test("a login under way gives the address, hands over the trimmed code, and starts again", async () => {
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
  assert.deepEqual(emitted.start, [[]]);
});

test("a failure is said", async () => {
  const { find } = await mount(Login, { ...idle, failure: "CODE: refusé" });
  assert.match(find("[role=alert]")!.textContent!, /CODE: refusé/);
});
