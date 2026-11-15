import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardGroup } from "../../utils/cards.ts";
import RailArtifacts from "./RailArtifacts.vue";

const groups = [{ label: "", types: [
  { type: "framing", label: "Le cadrage", form: "file", count: 2, versions: [{ n: 1, deposits: [{ id: 3, at: "2026-11-14T10:00:00Z" }] }, { n: 2, deposits: [{ id: 5, at: "2026-11-14T11:00:00Z" }] }] },
  { type: "demo", label: "La démo", form: "file", count: 0, versions: [] },
  { type: "pr", label: "La PR", form: "link", count: 1, versions: [{ n: 1, deposits: [{ id: 7, name: "https://x/pull/7", url: "https://x/pull/7", at: "" }] }] },
] }] as unknown as CardGroup[];

test("a pull request with its state, and each deposited type with its last version; a type with no deposit is not there", async () => {
  const { find, findAll } = await mount(RailArtifacts, { groups, links: { 7: { id: 7, pull: true, state: "merged", title: "Le rail" } } });
  const pr = find("[data-test=rail-pull]")!;
  assert.match(pr.textContent!, /Le rail\s*Fusionnée/);
  assert.equal(pr.querySelector("a")!.getAttribute("href"), "https://x/pull/7");
  assert.deepEqual(findAll("[data-test=rail-artifact]").map((l) => l.querySelector("button")!.textContent), ["Le cadrage"]);
  assert.match(find("[data-test=rail-artifact]")!.textContent!, /v2/);
});

test("a type opens its tab; a link that is no pull request is not listed; with nothing, it says so", async () => {
  const { find, set, emitted } = await mount(RailArtifacts, { groups, links: {} });
  assert.equal(find("[data-test=rail-pull]"), null);
  (find("[data-test=rail-artifact] button") as HTMLButtonElement).click();
  assert.deepEqual(emitted.open, [["framing"]]);
  await set({ groups: [] });
  assert.ok(find("[data-test=rail-no-artifact]"));
});
