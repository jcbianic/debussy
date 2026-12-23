import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import Facts from "./Facts.vue";

test("a fact in the warning tone says so, the others do not", async () => {
  const { findAll } = await mount(Facts, { facts: [{ label: "A", value: 0 }, { label: "B", value: 4, tone: "warn" }] });
  assert.deepEqual(findAll("dd").map((d) => d.getAttribute("data-tone")), [null, "warn"]);
});

test("a fact leads where it says, keeps its raw value in its tooltip and gives an id to copy that it never writes", async () => {
  const { find, findAll, emitted } = await mount(Facts, { facts: [{ label: "Pour", value: "#41 Panier", to: "/cards/41" }, { label: "Agent", value: "Bach", id: "dny773", title: "brut" }] });
  assert.equal(find("dd a")!.getAttribute("href"), "/cards/41");
  assert.equal(findAll("dd")[1]!.getAttribute("title"), "brut");
  assert.doesNotMatch(find("dl")!.textContent!, /dny773/);
  (find("[data-test=copy-id]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.copy, [["dny773"]]);
});
