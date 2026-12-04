// The header's repository region on the fake gateway: it reads /api/instance/repository, « Vérifier maintenant » asks fresh, and the copy writes the command as it came.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, nuxt, settle, startEach } from "../../../../../test/composable.ts";
import Region from "./RepositoryRegion.vue";

startEach(import.meta.url);

const repo = (more: Record<string, unknown> = {}) => ({
  state: "tracked", folder: "/m", commit: "7afe0e8", branch: "main", upstream: "origin/main", behind: 1, ahead: 0, modified: 0, incoming: [], command: "git -C /m pull --ff-only", gap: "behind",
  fetched_at: "2026-11-09T11:56:00Z", checked_at: "2026-11-09T11:56:00Z", failed: false, read_at: "", ...more,
});

test("the pill is drawn from what the gateway reads, and « Vérifier maintenant » asks fresh", async () => {
  gateway.on("GET /api/instance/repository", () => repo());
  const { find } = await mount(Region, {});
  await settle();
  assert.equal(find("[data-test=repository-pill]")!.getAttribute("data-tone"), "warn");
  gateway.on("GET /api/instance/repository", () => repo({ behind: 2 }));
  (find("[data-test=repository-check]") as HTMLButtonElement).click();
  await settle();
  assert.deepEqual(gateway.to("GET /api/instance/repository").at(-1)!.query, { fresh: true });
  assert.equal(find("[data-test=repository-behind]")!.textContent!.trim(), "2");
});

test("the copy writes the command exactly as the gateway gave it, and says so", async () => {
  gateway.on("GET /api/instance/repository", () => repo({ command: "git -C '/my folder' pull --ff-only" }));
  const written: string[] = [];
  Object.defineProperty(globalThis, "navigator", { value: { clipboard: { writeText: async (t: string) => { written.push(t); } } }, configurable: true });
  const { find } = await mount(Region, {});
  await settle();
  (find("[data-test=repository-copy]") as HTMLButtonElement).click();
  await settle();
  assert.deepEqual(written, ["git -C '/my folder' pull --ff-only"]);
  assert.equal(nuxt.toasts.length, 1);
});
