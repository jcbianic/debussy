import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import FeatureMeta from "./FeatureMeta.vue";

const feature = (more: Record<string, unknown> = {}) =>
  ({ key: "feature:3", title: "Moyens de paiement", destination: "", horizon: "next", release: "release:2", release_name: "2.5 « Soldes d'hiver »", progress: { total: 2, done: 0, failed: 0, working: 0, to_arm: 2 }, intakes: [], frontier: [], ...more });
const said = async (more?: Record<string, unknown>) => (await mount(FeatureMeta, { feature: feature(more) })).findAll("[data-test=plan-feature-meta] > span").map((s) => s.textContent?.trim());

test("a feature's header says its progress, its horizon and its release, by their names", async () => {
  assert.deepEqual(await said(), ["0/2 finies", "Horizon : Ensuite", "Release : 2.5 « Soldes d'hiver »"]);
});

test("a feature in no horizon and no release says so", async () => {
  assert.deepEqual(await said({ horizon: "", release: "", release_name: "" }), ["0/2 finies", "Sans horizon", "Sans release"]);
});
