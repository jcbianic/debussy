import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { brandHead, brandIconOf, brandNameOf } from "./brand.ts";
import { L } from "./labels.ts";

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

test("le nom : celui de l'instance, à défaut (démo, cœur muet, nom vide) celui de Debussy, comme l'icône", () => {
  assert.equal(brandNameOf(null), "Debussy");
  assert.equal(brandNameOf({}), "Debussy");
  assert.equal(brandNameOf({ brand: { name: "", icon: "/debussy.svg" } }), "Debussy");
  const guildery = { brand: { name: "Guildery", icon: "/api/brand/icon" } };
  assert.equal(brandNameOf(guildery), "Guildery");
  assert.equal(L.brand.self(brandNameOf(guildery)), "Guildery s'améliore");
  assert.equal(L.brand.selfScope(brandNameOf({ brand: { name: "Mauricio", icon: "/debussy.svg" } })), "Mauricio s'améliore lui-même");
});

test("la console pose bien la favicon (app.vue) et le logo (AppSidebar) par brandHead / brandIconOf", () => {
  assert.match(readFileSync(new URL("../app.vue", import.meta.url), "utf8"), /useHead\(\(\) => brandHead\(/);
  assert.match(readFileSync(new URL("../components/AppSidebar.vue", import.meta.url), "utf8"), /brandIconOf\(/);
});
