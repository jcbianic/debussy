import { test } from "node:test";
import assert from "node:assert/strict";
import { pathIsOn, sectionLinkHere, sectionWaiting } from "./sidebarView.ts";

test("pathIsOn : sur la page ou sous elle, jamais sur un préfixe de nom", () => {
  assert.equal(pathIsOn("/control", "/control"), true);
  assert.equal(pathIsOn("/control/supervision", "/control"), true);
  assert.equal(pathIsOn("/controls", "/control"), false);
  assert.equal(pathIsOn("/", "/control"), false);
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
