import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../test/mount.ts";
import DirectorKey from "./DirectorKey.vue";

test("the key typed is handed over trimmed, and not before there is one", async () => {
  const { find, emitted } = await mount(DirectorKey, { sending: false, failure: "" });
  const give = find("[data-test=director-key-give]") as HTMLButtonElement;
  assert.equal(give.disabled, true);
  const input = find("[data-test=director-key-input]") as HTMLInputElement;
  input.value = "  la-clé ";
  input.dispatchEvent(new Event("input"));
  await nextTick();
  assert.equal(give.disabled, false);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.give, [["la-clé"]]);
});

test("a refused key is said", async () => {
  const { find } = await mount(DirectorKey, { sending: false, failure: "WRONG_KEY: cette clé n'est pas celle du Directeur" });
  assert.match(find("[role=alert]")!.textContent!, /WRONG_KEY/);
});
