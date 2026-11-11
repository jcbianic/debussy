import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Prototype from "./Prototype.vue";

test("a prototype is played in a frame that may run its script and nothing else, never as the console's own origin", async () => {
  const { find, findAll } = await mount(Prototype, { src: "/api/cards/1/artifacts/7", title: "variantes.html" });
  const frame = find("iframe")!;
  assert.equal(findAll("iframe").length, 1);
  assert.equal(frame.getAttribute("sandbox"), "allow-scripts");   // exactly: allow-same-origin would give it the Director's cookie
  assert.equal(frame.getAttribute("referrerpolicy"), "no-referrer");
  assert.deepEqual([frame.getAttribute("src"), frame.getAttribute("title")], ["/api/cards/1/artifacts/7", "variantes.html"]);
});

test("the frame says when it is on the page and when it is off it, so that the page hears it alone", async () => {
  const { createApp, h } = await import("vue");
  const seen: [Element, boolean][] = [];
  const el = document.createElement("div");
  document.body.append(el);
  const app = createApp({ render: () => h(Prototype, { src: "/a", title: "a.html", onFrame: (f: HTMLIFrameElement, on: boolean) => seen.push([f, on]) }) });
  app.mount(el);
  const frame = el.querySelector("iframe")!;
  assert.deepEqual(seen, [[frame, true]]);
  app.unmount();
  assert.deepEqual(seen, [[frame, true], [frame, false]]);
});
