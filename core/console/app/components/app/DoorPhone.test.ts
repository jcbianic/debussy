import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../test/mount.ts";
import DoorPhone from "./DoorPhone.vue";

test("it offers the code, draws it once asked with the address it leads to, and puts it away", async () => {
  const { find } = await mount(DoorPhone, { address: "http://192.168.1.20:3150" });
  const button = find("[data-test=door-phone]") as HTMLButtonElement;
  assert.equal(button.type, "button", "it never sends the door's form");
  assert.equal(button.textContent, "Ouvrir sur un téléphone");
  assert.equal(button.getAttribute("aria-expanded"), "false");
  assert.equal(find("[data-test=door-phone-code]"), null);
  button.click();
  await nextTick();
  const code = find("[data-test=door-phone-code]")!;
  assert.equal(code.id, button.getAttribute("aria-controls"));
  assert.equal(button.getAttribute("aria-expanded"), "true");
  assert.equal(code.querySelector("svg")!.getAttribute("aria-label"), "QR code de http://192.168.1.20:3150");
  assert.equal(code.querySelector("code")!.textContent, "http://192.168.1.20:3150");
  button.click();
  await nextTick();
  assert.equal(find("[data-test=door-phone-code]"), null);
});
