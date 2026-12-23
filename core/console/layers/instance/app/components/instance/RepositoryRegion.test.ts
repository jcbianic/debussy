import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, nuxt, settle, startEach, tick } from "../../../../../test/composable.ts";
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

test("633:C6 the copy writes the command exactly as the gateway gave it, and says so", async () => {
  gateway.on("GET /api/instance/repository", () => repo({ command: "git -C '/my folder' pull --ff-only" }));
  const written: string[] = [];
  Object.defineProperty(globalThis, "navigator", { value: { clipboard: { writeText: async (t: string) => { written.push(t); } } }, configurable: true });
  const { find } = await mount(Region, {});
  await settle();
  (find("[data-test=repository-copy]") as HTMLButtonElement).click();
  await settle();
  assert.deepEqual(written, ["git -C '/my folder' pull --ff-only"]);
  assert.deepEqual(nuxt.toasts.map((t) => [t.title, t.description]), [["Copié", "git -C '/my folder' pull --ff-only"]]);
});

test("652:C3 a click pulls, reads the position again without a fetch, and the pill leaves with its popover", async () => {
  gateway.on("GET /api/instance/repository", () => repo());
  gateway.on("POST /api/instance/align", () => {
    gateway.on("GET /api/instance/repository", () => repo({ behind: 0, gap: "", command: "" }));
    return { start: "7afe0e8", end: "a1b2c3d", changed: ["boards/produit.toml"], following: "", reloaded: { restart: [] }, invalid: [] };
  });
  const { find } = await mount(Region, {});
  await settle();
  const popover = () => find("[data-popover]")!;
  const hover = async (type: string) => { popover().dispatchEvent(new window.Event(type)); await settle(); };
  await hover("mouseenter");
  const before = gateway.to("GET /api/instance/repository").length;
  (find("[data-test=repository-pull]") as HTMLButtonElement).click();
  await settle();
  assert.equal(gateway.to("POST /api/instance/align").length, 1);
  const reads = gateway.to("GET /api/instance/repository").slice(before);
  assert.deepEqual(reads.map((r) => r.query), [{}]);
  assert.equal(find("[data-test=repository-behind]"), null);
  assert.ok(find("[data-test=repository-result]"));
  await hover("mouseleave");
  assert.equal(find("[data-test=repository-pill]"), null);
  gateway.on("GET /api/instance/repository", () => repo());
  await tick(60_000);
  assert.ok(find("[data-test=repository-pull]"));
  assert.equal(find("[data-test=repository-result]"), null);
});
