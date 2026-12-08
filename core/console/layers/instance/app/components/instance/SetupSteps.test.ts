// The seven steps drawn: a strip on the Home, a list with proofs on the Instance page.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Steps from "./SetupSteps.vue";

const rows = [
  { id: "product", n: 1, state: "done", icon: "i-lucide-check", label: "Product déclaré", short: "Product", proof: "acme/app" },
  { id: "library", n: 2, state: "next", icon: "i-lucide-plug", label: "Source branchée", short: "Templates", proof: "" },
  { id: "steward", n: 3, state: "todo", icon: "i-lucide-bot", label: "Intendant tiré", short: "Intendant", proof: "" },
];

test("the strip names each step by its short word and marks done, next and to come", async () => {
  const { findAll } = await mount(Steps, { rows, mode: "home" });
  assert.deepEqual(findAll("li").map((li) => [li.getAttribute("data-state"), li.textContent!.replace(/\s+/g, " ").trim()]), [["done", "1Product"], ["next", "2Templates"], ["todo", "3Intendant"]]);
});

test("the list says each step in full and gives the proof of a done one", async () => {
  const { find, findAll } = await mount(Steps, { rows, mode: "instance" });
  assert.match(findAll("li")[1]!.textContent!, /Source branchée/);
  assert.equal(find("[data-test=setup-proof-product]")!.textContent, "acme/app");
  assert.equal(find("[data-test=setup-proof-library]"), null);
});
