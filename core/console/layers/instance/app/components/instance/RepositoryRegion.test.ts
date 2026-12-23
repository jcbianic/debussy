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

// the popover open on a late repository, one click done
async function clicked(align: () => unknown) {
  gateway.on("GET /api/instance/repository", () => repo());
  gateway.on("POST /api/instance/align", align);
  const mounted = await mount(Region, {});
  await settle();
  const pull = async () => { (mounted.find("[data-test=repository-pull]") as HTMLButtonElement).click(); await settle(); };
  mounted.find("[data-popover]")!.dispatchEvent(new window.Event("mouseenter"));
  await settle();
  await pull();
  return { ...mounted, pull };
}
const said = (el: Element | null) => el!.textContent!.trim();
const refuses = (detail: string, code: string) => () => { throw gateway.failure(409, detail, code); };

test("652:C5 a refusal says nothing moved, a line per file, and « Réessayer » clears it", async () => {
  const why = "la racine ne peut pas être alignée :\nfichier suivi modifié : boards/produit.toml ;\nfichier non suivi dans la définition : agents/relecteur.toml";
  const { find, pull } = await clicked(refuses(why, "ALIGN_BLOCKED"));
  assert.equal(said(find("[data-test=repository-unmoved]")), "Rien n'a bougé.");
  assert.equal(said(find("[data-test=repository-refusal-why]")), why);
  assert.equal(said(find("[data-test=repository-pull]")), "Réessayer");
  assert.ok(find("[data-test=repository-command]"));
  gateway.on("POST /api/instance/align", () => {
    gateway.on("GET /api/instance/repository", () => repo({ behind: 0, gap: "", command: "" }));
    return { start: "7afe0e8", end: "a1b2c3d", changed: ["boards/produit.toml"], following: "", reloaded: { restart: [] }, invalid: [] };
  });
  await pull();
  assert.equal(find("[data-test=repository-refusal]"), null);
  assert.ok(find("[data-test=repository-result]"));
});

test("652:C6 a remote that does not answer, then no taker, are each said", async () => {
  const { find, pull } = await clicked(refuses("le distant ne répond pas : la racine reste où elle est", "ALIGN_FETCH"));
  assert.equal(said(find("[data-test=repository-refusal-why]")), "le distant ne répond pas : la racine reste où elle est");
  gateway.on("POST /api/instance/align", refuses("rien ne prend les demandes", "NO_TAKER"));
  await pull();
  assert.equal(said(find("[data-test=repository-refusal-why]")), "rien ne prend les demandes");
});

test("652:C6 a gateway that stops answering leaves the pill and the message", async () => {
  const gone = () => { throw new Error("Failed to fetch"); };
  const { find } = await clicked(() => { gateway.on("GET /api/instance/repository", gone); return gone(); });
  assert.ok(find("[data-test=repository-pill]"));
  assert.equal(said(find("[data-test=repository-refusal-why]")), "Failed to fetch");
});

test("652:C6 a failure after the fast-forward does not say nothing moved", async () => {
  const { find } = await clicked(() => {
    gateway.on("GET /api/instance/repository", () => repo({ behind: 0, gap: "", command: "" }));
    throw gateway.failure(500, "le rechargement a échoué");
  });
  assert.equal(said(find("[data-test=repository-refusal-why]")), "le rechargement a échoué");
  assert.equal(find("[data-test=repository-unmoved]"), null);
});

test("652:C3 a pull that succeeds says so even when the position cannot be read again", async () => {
  const { find } = await clicked(() => {
    gateway.on("GET /api/instance/repository", () => { throw new Error("Failed to fetch"); });
    return { start: "7afe0e8", end: "a1b2c3d", changed: ["pyproject.toml"], following: "asked", reloaded: null, invalid: [] };
  });
  assert.ok(find("[data-test=repository-result]"));
  assert.equal(find("[data-test=repository-pull]"), null);
  assert.equal(find("[data-test=repository-command]"), null);
  assert.equal(find("[data-test=repository-behind]"), null);
});
