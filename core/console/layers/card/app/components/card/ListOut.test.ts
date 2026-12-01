import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import ListOut from "./ListOut.vue";

const said = async (out: number) => (await mount(ListOut, { out })).find("[data-test=list-out]");

test("the head of a list says how many cards the brick marks out of range, with its icon, and says it as it is given", async () => {
  const one = (await said(1))!;
  assert.equal(one.textContent!.trim(), "1 carte hors plage");
  assert.ok(one.querySelector("[data-icon=i-lucide-triangle-alert]"));
  assert.equal(one.getAttribute("aria-label"), "1 carte hors plage");
  assert.equal((await said(12))!.textContent!.trim(), "12 cartes hors plage");
});

test("a list with none marked says nothing", async () => {
  assert.equal(await said(0), null);
});

test("the count says its words in English", async () => {
  await inLanguage("en", async () => {
    assert.equal((await said(1))!.textContent!.trim(), "1 card out of range");
    assert.equal((await said(3))!.textContent!.trim(), "3 cards out of range");
  });
});
