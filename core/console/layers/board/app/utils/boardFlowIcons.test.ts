import { test } from "node:test";
import assert from "node:assert/strict";
import { formIcon, iconParts } from "./boardFlowIcons.ts";

test("an icon is drawn as its elements with their attributes; an unknown one has none", () => {
  assert.deepEqual(iconParts("check"), [{ tag: "path", attrs: { d: "M20 6 9 17l-5-5" } }]);
  assert.deepEqual(iconParts("dashed").length, 8);
  assert.deepEqual(iconParts("route").map((p) => p.tag), ["circle", "path", "circle"]);
  assert.deepEqual(iconParts("unknown"), []);
});

test("the form of an artifact says its icon, a file's when the drawing does not know it", () => {
  assert.deepEqual(["file", "link", "captures", "prototype", "dag", "mystery"].map(formIcon), ["file", "link", "captures", "prototype", "branch", "file"]);
});
