import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import CopyId from "./CopyId.vue";

test("the button shows the id and emits it whole when it is clicked", async () => {
  const { find, emitted } = await mount(CopyId, { id: "k7m2qx" });
  const button = find("[data-test=copy-id]") as HTMLButtonElement;
  assert.match(button.textContent ?? "", /k7m2qx/);
  button.click();
  assert.deepEqual(emitted.copy, [["k7m2qx"]]);
});

test("its label says which id it copies, for a reader that cannot see it", async () => {
  const { find } = await mount(CopyId, { id: "b3xk9d" });
  assert.equal(find("[data-test=copy-id]")!.getAttribute("aria-label"), "Copier l'identifiant b3xk9d");
});
