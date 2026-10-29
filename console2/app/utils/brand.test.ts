import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { brandHead, brandIconOf } from "./brand.ts";

test("sans snapshot, sans marque : l'icône de Debussy", () => {
  assert.equal(brandIconOf(null), "/debussy.svg");
  assert.equal(brandIconOf({}), "/debussy.svg");
  assert.deepEqual(brandHead(undefined), { link: [{ rel: "icon", href: "/debussy.svg" }] });
});

test("avec une marque d'instance : son icône, en link rel=icon", () => {
  const snapshot = { brand: { name: "Mauricio", icon: "/api/brand/icon" } };
  assert.equal(brandIconOf(snapshot), "/api/brand/icon");
  assert.deepEqual(brandHead(snapshot), { link: [{ rel: "icon", href: "/api/brand/icon" }] });
});

test("la console pose bien la favicon (app.vue) et le logo (AppSidebar) par brandHead / brandIconOf", () => {
  assert.match(readFileSync(new URL("../app.vue", import.meta.url), "utf8"), /useHead\(\(\) => brandHead\(/);
  assert.match(readFileSync(new URL("../components/AppSidebar.vue", import.meta.url), "utf8"), /brandIconOf\(/);
});
