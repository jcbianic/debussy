import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Banner from "./ConnectorModeBanner.vue";

test("back to the account: it says what changes, names the act, and focus starts on Annuler", async () => {
  const { find, emitted } = await mount(Banner, { to: "account", servers: ["github", "linear"] });
  assert.match(find("[data-test=mode-banner]")!.textContent!, /connecteurs du compte[\s\S]*github, linear ne sont plus nommés/);
  assert.match(find("[data-test=mode-go]")!.textContent!, /Revenir aux connecteurs du compte/);
  assert.ok(find("[data-test=mode-cancel]")!.hasAttribute("data-autofocus"));
  (find("[data-test=mode-go]") as HTMLButtonElement).click();
  assert.equal(emitted.confirm?.length, 1);
  (find("[data-test=mode-cancel]") as HTMLButtonElement).click();
  assert.equal(emitted.cancel?.length, 1);
});

test("to none: it names the servers detached and the line written, and agrees with the number", async () => {
  const one = await mount(Banner, { to: "none", servers: ["github"] });
  assert.match(one.find("[data-test=mode-banner]")!.textContent!, /github est détaché[\s\S]*mcp = \[\]/);
  assert.match(one.find("[data-test=mode-go]")!.textContent!, /Passer à aucun connecteur/);
  const two = await mount(Banner, { to: "none", servers: ["github", "linear"] });
  assert.match(two.find("[data-test=mode-banner]")!.textContent!, /github, linear sont détachés/);
});
