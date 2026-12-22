import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardDetail } from "../../utils/cards.ts";
import RailGates from "./RailGates.vue";

type Gate = CardDetail["gates"][number];
const gate = (g: Partial<Gate>): Gate => ({ state: "plan", label: "Plan", open: false, holds: [], ...g });
const rows = (items: Element[]) => items.map((li) => [...li.children].map((c) => c.textContent!.trim()));

test("an open gate says so, a held one says who holds it and what it takes, the domain's words as they come", async () => {
  const { findAll } = await mount(RailGates, { gates: [
    gate({ state: "build", label: "Construction", open: true }),
    gate({ holds: [{ who: "director", what: "verdict « Verdict de cadrage »", briefs: [] }] }),
    gate({ state: "landing", label: "Atterrissage", holds: [{ who: "handler", what: "dépose un plan", briefs: [] }, { who: "children", what: "2 sous-cartes à finir", briefs: [] }] }),
  ] });
  const items = findAll("[data-test=rail-gates] li");
  assert.deepEqual(rows(items), [
    ["Construction", "ouverte"],
    ["Plan", "tenue par le Directeur : verdict « Verdict de cadrage »"],
    ["Atterrissage", "tenue par le handler : dépose un plan", "tenue par les sous-cartes : 2 sous-cartes à finir"],
  ]);

  assert.deepEqual(items.map((li) => li.getAttribute("data-held")), [null, "true", "true"]);
});

test("641:C4 a gate held by other cards says so", async () => {
  const { findAll } = await mount(RailGates, { gates: [gate({ holds: [{ who: "blockers", what: "attend 609 (À valider)", briefs: [] }] })] });
  assert.deepEqual(rows(findAll("[data-test=rail-gates] li")), [["Plan", "tenue par d'autres cartes : attend 609 (À valider)"]]);
});
