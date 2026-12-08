// The login of an MCP server on the fake gateway (card 352, T5): « Se connecter » starts it, the address is shown and can be copied, the code is
// sent, then « connexion faite »; a refusal is a notice that leads to « Recommencer »; « Annuler » closes the region.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import Region from "./ConnectRegion.vue";

startEach(import.meta.url);

const click = async (el: Element | null) => { (el as HTMLElement).click(); await settle(); };
const type = async (el: Element | null, value: string) => { const i = el as HTMLInputElement; i.value = value; i.dispatchEvent(new Event("input")); await settle(); };
const LOGIN = { url: "https://figma.example/authorize?x=1", started_at: "2026-12-07T10:00:00Z", wants: "redirect" };
const ACCOUNT = { logged_in: true };

test("352:C7 opening the region starts the login of the server at once, and the address is shown in clear", async () => {
  gateway.on("POST /api/account/mcp/figma/login", () => LOGIN);
  const { find } = await mount(Region, { server: "figma" });
  await settle();
  assert.equal(gateway.to("POST /api/account/mcp/figma/login").length, 1);
  assert.equal(find("[data-test=account-connect-url]")!.textContent!.trim(), LOGIN.url);
  assert.equal(find("[data-test=account-login-url]")!.getAttribute("href"), LOGIN.url);
  assert.match(find("[data-test=account-connect-waiting]")!.textContent!, /Claude Code attend la réponse/);
});

test("352:C7 the code is sent to the server's route, then the region says « connexion faite · prochaine mission »", async () => {
  gateway.on("POST /api/account/mcp/figma/login", () => LOGIN);
  gateway.on("POST /api/account/mcp/figma/login/code", () => ACCOUNT);
  const { find } = await mount(Region, { server: "figma" });
  await settle();
  await type(find("[data-test=account-login-code]"), "http://localhost/cb?code=1");
  await click(find("[data-test=account-login-send]"));
  assert.deepEqual(gateway.to("POST /api/account/mcp/figma/login/code").map((c) => c.body), [{ code: "http://localhost/cb?code=1" }]);
  assert.match(find("[data-test=account-connect-done]")!.textContent!, /connexion faite · prochaine mission/);
  assert.equal(find("[data-test=account-connect-waiting]"), null);
});

test("352:C7 a refusal is a red notice, and « Recommencer » starts the login again", async () => {
  gateway.on("POST /api/account/mcp/figma/login", () => LOGIN);
  gateway.on("POST /api/account/mcp/figma/login/code", () => { throw new Error("refused"); });
  const { find } = await mount(Region, { server: "figma" });
  await settle();
  await click(find("[data-test=account-login-send]"));
  assert.ok(find("[data-test=account-connect-failure]"));
  await click(find("[data-test=account-login-again]"));
  assert.equal(gateway.to("POST /api/account/mcp/figma/login").length, 2);
});

test("352:C7 « Annuler » stops the login in the gateway, then closes the region", async () => {
  gateway.on("POST /api/account/mcp/figma/login", () => LOGIN);
  gateway.on("DELETE /api/account/mcp/figma/login", () => undefined);
  const { find, emitted } = await mount(Region, { server: "figma" });
  await settle();
  await click(find("[data-test=account-connect-cancel]"));
  assert.equal(gateway.to("DELETE /api/account/mcp/figma/login").length, 1);
  assert.equal(emitted.close?.length, 1);
});

test("352:C7 « Annuler » before any address asks nothing of the gateway and closes the region", async () => {
  gateway.on("POST /api/account/mcp/figma/login", () => { throw new Error("refused"); });
  const { find, emitted } = await mount(Region, { server: "figma" });
  await settle();
  assert.ok(find("[data-test=account-connect-failure]"));
  await click(find("[data-test=account-connect-cancel]"));
  assert.equal(gateway.to("DELETE /api/account/mcp/figma/login").length, 0);
  assert.equal(emitted.close?.length, 1);
});

test("352:C7 « Annuler » while the server is still declared stops the login in the gateway", async () => {
  gateway.on("POST /api/account/mcp/figma/login", () => new Promise(() => undefined));
  gateway.on("DELETE /api/account/mcp/figma/login", () => undefined);
  const { find, emitted } = await mount(Region, { server: "figma" });
  await settle();
  await click(find("[data-test=account-connect-cancel]"));
  assert.equal(gateway.to("DELETE /api/account/mcp/figma/login").length, 1);
  assert.equal(emitted.close?.length, 1);
});
