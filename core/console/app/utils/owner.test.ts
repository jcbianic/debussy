import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../test/i18n.ts";
import { ownerShown, type Owners } from "./owner.ts";

const FR_TONGUE = tongueOf("fr");

test("the Director is « Directeur », a mission its name without a link, an owner nobody names its name with a neutral icon", () => {
  assert.deepEqual({ ...ownerShown({}, "director", "director", FR_TONGUE), icon: "" }, { icon: "", label: "Directeur" });
  const mission = ownerShown({}, "assignment:3", "lead-3", FR_TONGUE);
  assert.equal(mission.label, "lead-3");
  assert.equal(mission.to, undefined);
  const unknown = ownerShown({}, "ticket:7", "Le ticket", FR_TONGUE);
  assert.equal(unknown.label, "Le ticket");
  assert.equal(unknown.to, undefined);
});

test("a brick above that names its owners is asked, with the reference and the name the domain gave", () => {
  const owners: Owners = { card: (ref, name) => ({ icon: "i-x", label: `#${ref} ${name}`, to: `/cards/${ref}` }) };
  assert.deepEqual(ownerShown(owners, "card:89", "Repenser l'onglet", FR_TONGUE), { icon: "i-x", label: "#89 Repenser l'onglet", to: "/cards/89" });
  assert.equal(ownerShown(owners, "board:main", "Main", FR_TONGUE).label, "Main");   // a kind nobody resolves falls back
});
