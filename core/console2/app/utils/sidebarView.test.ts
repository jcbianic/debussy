import { test } from "node:test";
import assert from "node:assert/strict";
import { pathIsOn, releaseIdOfPath, runningReleases, sectionLinkHere, sectionWaiting } from "./sidebarView.ts";
import type { Release } from "./releases.ts";

test("pathIsOn : sur la page ou sous elle, jamais sur un préfixe de nom", () => {
  assert.equal(pathIsOn("/control", "/control"), true);
  assert.equal(pathIsOn("/control/supervision", "/control"), true);
  assert.equal(pathIsOn("/controls", "/control"), false);
  assert.equal(pathIsOn("/", "/control"), false);
});

test("releaseIdOfPath : l'id décodé de /releases/<id>, rien ailleurs", () => {
  assert.equal(releaseIdOfPath("/releases/v1.2"), "v1.2");
  assert.equal(releaseIdOfPath("/releases/a%20b/plan"), "a b");
  assert.equal(releaseIdOfPath("/releases"), null);
  assert.equal(releaseIdOfPath("/board/self"), null);
});

const rel = (id: string, over: Partial<Release> = {}): Release => ({ id, title: `T${id}`, version: undefined, merged: false, startedAt: "2026-11-01", ...over }) as unknown as Release;

test("runningReleases : seulement celles qui ont démarré sans être fusionnées, par version croissante, version lue au cœur d'abord", () => {
  const releases = [rel("b", { version: "0.10.0" }), rel("a", { version: "0.9.0" }), rel("done", { merged: true }), rel("idle", { startedAt: undefined }), rel("c")];
  const rows = runningReleases(releases, { c: "0.2.0" }, (r) => (r.id === "a" ? [1, 2] : []));
  assert.deepEqual(rows.map((r) => [r.id, r.version, r.waiting]), [["c", "0.2.0", 0], ["a", "0.9.0", 2], ["b", "0.10.0", 0]]);
});

test("runningReleases : sans version, l'id sert de version", () => {
  assert.equal(runningReleases([rel("x")], {}, () => [])[0]!.version, "x");
});

test("sectionLinkHere : un lien de contexte est ici sur le board de production filtré, un lien de page sur sa page", () => {
  const ctx = { label: "Prod", to: "/board/production", context: "inklyne" } as never;
  assert.equal(sectionLinkHere(ctx, "/board/production", "inklyne"), true);
  assert.equal(sectionLinkHere(ctx, "/board/production", "autre"), false);
  assert.equal(sectionLinkHere(ctx, "/board/self", "inklyne"), false);
  const page = { label: "Rôles", to: "/instance/roles?x=1" } as never;
  assert.equal(sectionLinkHere(page, "/instance/roles", ""), true);
  assert.equal(sectionLinkHere(page, "/instance/roles/deep", ""), true);
  assert.equal(sectionLinkHere(page, "/instance", ""), false);
});

test("sectionWaiting : les cartes du contexte qui attendent l'humain", () => {
  const cards = [
    { context: "a", step: "awaiting-verdict" }, { context: "a", step: "building" }, { context: "a", step: "building", blocked: { kind: "delivery", reason: "x", at: "" } },
    { context: "b", step: "awaiting-verdict" },
  ] as never[];
  assert.equal(sectionWaiting(cards, "a"), 2);
  assert.equal(sectionWaiting(cards, "b"), 1);
  assert.equal(sectionWaiting(cards, "zz"), 0);
});
