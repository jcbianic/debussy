import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import CaptureZoneThumb from "./CaptureZoneThumb.vue";

const props = { src: "/api/cards/16/artifacts/22", zone: { x: 0.4, y: 0.3, w: 0.2, h: 0.1 }, label: "Zone 1" };

test("the thumbnail crops the capture's own URL in CSS, with the frame's custom properties and the zone outlined", async () => {
  const { find, emitted } = await mount(CaptureZoneThumb, props);
  const root = find("[data-test=zone-thumb]") as HTMLElement;
  assert.equal(find("[data-test=zone-thumb] img")!.getAttribute("src"), "/api/cards/16/artifacts/22");
  assert.equal(root.style.getPropertyValue("--sk-zt-s"), "3.125");
  assert.equal(root.style.getPropertyValue("--sk-zt-cx"), "0.5");
  assert.ok(find("[data-test=zone-thumb] [data-test=zone-thumb-outline]") !== null);
  assert.equal(root.getAttribute("style")!.match(/--sk-zt-[a-z]+/g)!.length, 7, "custom properties only, no other style");
  assert.doesNotMatch(root.getAttribute("style")!, /(^|;)\s*(width|left|top|transform)\s*:/);
  (root as HTMLButtonElement).click();
  assert.deepEqual(emitted.open, [[]]);
});
