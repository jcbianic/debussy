import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import CopyId from "./CopyId.vue";

test("the button does not show the id and emits it whole when it is clicked", async () => {
  const { find, emitted } = await mount(CopyId, { id: "k7m2qx" });
  const button = find("[data-test=copy-id]") as HTMLButtonElement;
  assert.doesNotMatch(button.textContent ?? "", /k7m2qx/);
  button.click();
  assert.deepEqual(emitted.copy, [["k7m2qx"]]);
});

test("its tooltip carries the id and its label says what it does, without the id", async () => {
  const { find } = await mount(CopyId, { id: "b3xk9d" });
  const button = find("[data-test=copy-id]")!;
  assert.equal(button.getAttribute("title"), "Copier l'identifiant b3xk9d");
  assert.equal(button.getAttribute("aria-label"), "Copier l'identifiant");
});
