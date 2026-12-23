import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../test/i18n.ts";
import { missionSaid, type Mission } from "./mission.ts";

const mission = (o: Partial<Mission>): Mission => ({ owner: "director", owner_name: "director", thread: "", thread_name: "", title: "", role_name: "Bach", name: "lead-1", ...o });
const said = (o: Partial<Mission>) => [missionSaid(mission(o), tongueOf("fr")), missionSaid(mission(o), tongueOf("en"))];

test("a post reads by what it holds and where, a card's own mission by its function, in both languages, never by the title it was born with", () => {
  assert.deepEqual(said({ owner: "board:shop", owner_name: "Boutique", thread: "stage:landing", thread_name: "Atterrissage", title: "Stage Steward de l'état landing du board Boutique" }), ["Garde l'état « Atterrissage » · Boutique", "Keeps the “Atterrissage” state · Boutique"]);
  assert.deepEqual(said({ owner: "card:48", owner_name: "Click & collect", title: "Handler de la carte 48" }), ["Handler", "Handler"]);
});

test("any other mission is what whoever gave it wrote, a state no longer there keeps its title, and one with none is its agent", () => {
  assert.equal(said({ owner: "assignment:3", title: "Relire la revue" })[0], "Relire la revue");
  assert.equal(said({ owner: "board:shop", thread: "stage:gone", title: "Stage Steward de l'état gone" })[0], "Stage Steward de l'état gone");
  assert.equal(said({ owner: "assignment:3" })[0], "Bach");
  assert.equal(said({ owner: "assignment:3", role_name: "" })[0], "lead-1");
});
