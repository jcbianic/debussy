import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import { inLanguage } from "../../../test/i18n.ts";
import Welcome from "./Welcome.vue";

test("UX 5: the note says who asks and who decides, and « Compris » closes it, in French and in English", async () => {
  const m = await mount(Welcome, { open: true });
  assert.match(m.find("[data-test=home-welcome]")!.textContent!, /Les agents demandent, vous décidez : ✋ marque ce qui vous attend\./);
  assert.equal(m.find("[data-test=home-welcome-close]")!.textContent!.trim(), "Compris");
  (m.find("[data-test=home-welcome-close]") as HTMLElement).click();
  assert.deepEqual(m.emitted["update:open"], [[false]]);
  assert.equal((await mount(Welcome, { open: false })).find("[data-test=home-welcome]"), null);
  await inLanguage("en", async () => assert.match((await mount(Welcome, { open: true })).find("[data-test=home-welcome]")!.textContent!, /The agents ask, you decide/));
});
