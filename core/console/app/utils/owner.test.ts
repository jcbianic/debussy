import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../test/i18n.ts";
import { ownerShown, requesterShown, type Owners } from "./owner.ts";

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
  assert.equal(ownerShown(owners, "board:main", "Main", FR_TONGUE).label, "Main");
});

test("a delegation is « pour » what its mother mission works for, a link to it, in both languages, never the technical name of that mission", () => {
  const owners: Owners = { card: (ref, name) => ({ icon: "i-x", label: `#${ref} ${name}`, to: `/cards/${ref}` }) };
  const place = { key: "card:46", name: "Limiter le débit" };
  assert.deepEqual(ownerShown(owners, "assignment:12", "card-46", FR_TONGUE, place), { icon: "i-lucide-briefcase", label: "pour #46 Limiter le débit", to: "/cards/46" });
  assert.equal(ownerShown(owners, "assignment:12", "card-46", tongueOf("en"), place).label, "for #46 Limiter le débit");
  assert.deepEqual(ownerShown(owners, "assignment:12", "lead-1", FR_TONGUE, { key: "director", name: "" }), { icon: "i-lucide-briefcase", label: "pour le Directeur" });
});

test("who asked is a name: a Director's, never their login; « Directeur » when nobody names them", () => {
  assert.equal(requesterShown("director:ines", "Inès Haddad", FR_TONGUE), "Inès Haddad");
  assert.equal(requesterShown("director:ines", "ines", FR_TONGUE), "Directeur");
  assert.equal(requesterShown("director", "director", tongueOf("en")), "Director");
  assert.equal(requesterShown("s-1", "Bach · Panier", FR_TONGUE), "Bach · Panier");
});
