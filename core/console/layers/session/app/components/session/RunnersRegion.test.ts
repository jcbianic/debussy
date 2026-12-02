import { defineComponent, h, Suspense } from "vue";
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, reset } from "../../../../../test/nuxt.ts";
import RunnersRegion from "./RunnersRegion.vue";

// What NuxtPage is in the console: the Suspense a region that awaits its read stands under (ADR 0104 D3).
const Page = defineComponent({ render: () => h(Suspense, null, { default: () => h(RunnersRegion) }) });

const HUB = { id: "", director: "", name: "", joined_at: "2026-11-01T08:00:00Z", seen_at: "", retired_at: "", protocol: 1, absent: "" };

test("the region reads the runners itself, with no prop, and draws the Hub's line, the siège", async () => {
  reset();
  gateway.on("GET /api/runners", [HUB]);
  const { find, findAll } = await mount(Page, {});
  assert.equal(gateway.to("GET /api/runners").length, 1);
  assert.equal(findAll("[data-test=runner]").length, 1);
  assert.match(find("[data-test=runner]")!.textContent ?? "", /siège/);
});
