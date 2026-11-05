import { test } from "node:test";
import assert from "node:assert/strict";
import { agoOf, bmNote, bmStateLabel, costLine, downBanner, incidentsQuery, incidentFilterOf, modeNote, recipients } from "./supervision.ts";
import type { SupervisionView } from "../../contract-guildery/supervision.ts";

const NOW = Date.parse("2026-11-05T14:00:00.000Z");
const at = (minAgo: number) => new Date(NOW - minAgo * 60_000).toISOString();
const inst = (id: string, o: Partial<SupervisionView["instances"][number]> = {}) => ({ id, board: "self", createdAt: at(300), failures: 0, down: false, slots: [], threads: [], ...o });
const view = (o: Partial<SupervisionView> = {}): SupervisionView => ({
  at: at(0), mode: "on", down: [], costs: [], instances: [inst("tm-self-1"), inst("tm-self-2", { failures: 2, down: true, lastFailureAt: at(10) })],
  boardMaster: { state: "absent", mode: "off", failures: 0, tellDirector: [], threads: [] }, asides: [], ...o,
});

test("downBanner : il nomme le superviseur en panne et dit que le tick garde ses cartes ; personne en panne, pas de bandeau", () => {
  const b = downBanner(view({ down: ["tm-self-2"] }));
  assert.ok(b);
  assert.deepEqual(b.ids, ["tm-self-2"]);
  assert.match(b.text, /tm-self-2/);
  assert.match(b.text, /en panne/);
  assert.equal(downBanner(view()), null);
  assert.equal(downBanner(null), null);
  assert.match(downBanner(view({ down: ["tm-self-2", "boardmaster"] }))!.text, /tm-self-2 et le Board Master/);
});

const bmOf = (state: SupervisionView["boardMaster"]["state"], mode: SupervisionView["boardMaster"]["mode"]) =>
  ({ boardMaster: { state, mode, failures: 0, tellDirector: [], threads: [] } });

test("bmStateLabel : un Board Master sans prompt l'est, sous SUP_BM=off il est coupé", () => {
  assert.equal(bmStateLabel("absent"), "sans prompt");
  assert.equal(bmStateLabel("off"), "coupé");
  assert.equal(bmStateLabel("down"), "en panne");
  assert.equal(bmStateLabel("running"), "réveillé");
  assert.equal(bmStateLabel("idle"), "au repos");
});

test("agoOf : l'âge se calcule de l'instant servi contre un now injecté, jamais servi par le cœur", () => {
  assert.equal(agoOf(at(0), NOW), "à l'instant");
  assert.equal(agoOf(at(3), NOW), "il y a 3 min");
  assert.equal(agoOf(at(130), NOW), "il y a 2 h");
  assert.equal(agoOf(at(60 * 24 * 3), NOW), "il y a 3 j");
  assert.equal(agoOf(new Date(NOW + 60_000).toISOString(), NOW), "à l'instant");
  assert.equal(agoOf("n'importe quoi", NOW), "");
  assert.equal(agoOf(undefined, NOW), "");
});

test("incidentsQuery : un filtre devient une chaîne de requête, les vides et les 7 jours par défaut omis ; et retour", () => {
  assert.equal(incidentsQuery({}), "");
  assert.equal(incidentsQuery({ days: 7 }), "");
  assert.equal(incidentsQuery({ days: 30, cause: "run-silent" }), "?days=30&cause=run-silent");
  assert.equal(incidentsQuery({ card: "2026-11-05-a1", cause: "", board: "self" }), "?card=2026-11-05-a1&board=self");
  assert.deepEqual(incidentFilterOf({ days: "30", cause: "run-silent", card: ["x"], evil: "1" }), { days: 30, cause: "run-silent" });
  assert.deepEqual(incidentFilterOf({ days: "abc" }), {});
});

test("modeNote : le compositeur dit au Directeur quand les réveils sont coupés ; sous NO_IMPROVE, que rien ne part", () => {
  assert.match(modeNote(view({ mode: "off" }))!, /réveils sont coupés/);
  assert.match(modeNote(view({ mode: "dry" }))!, /à blanc/);
  assert.equal(modeNote(view({ mode: "on" })), null);
  assert.match(modeNote(view({ mode: "on", paused: "NO_IMPROVE" }))!, /NO_IMPROVE/);
});

test("recipients : les task-masters vivants puis le Board Master, même absent ou coupé ; un retiré n'en est pas", () => {
  const v = view({ instances: [inst("tm-self-1"), inst("tm-self-3", { retiredAt: at(5) })] });
  assert.deepEqual(recipients(v).map((r) => r.id), ["tm-self-1", "boardmaster"]);
  assert.match(recipients(v)[1]!.label, /sans prompt/);
  assert.equal(recipients(view(bmOf("off", "off")))[2]!.label, "Board Master (coupé)");
  assert.equal(recipients(view(bmOf("idle", "on")))[2]!.label, "Board Master");
});

test("bmNote : coupé sous SUP_BM=off (personne ne le réveille), en observation sous dry, rien quand il est en service", () => {
  assert.match(bmNote(bmOf("off", "off").boardMaster)!, /^Board Master coupé \(SUP_BM=off\) : personne ne le réveille/);
  assert.match(bmNote(bmOf("idle", "dry").boardMaster)!, /^En observation \(SUP_BM=dry\)/);
  assert.match(bmNote(bmOf("absent", "on").boardMaster)!, /boardmaster\.md/);
  assert.equal(bmNote(bmOf("idle", "on").boardMaster), null);
  assert.equal(bmNote(bmOf("running", "off").boardMaster), null);
});

test("modeNote : un message au Board Master coupé attend non lu dans sa boîte ; SUP_WAKE ne le concerne pas", () => {
  assert.match(modeNote(view({ mode: "on", ...bmOf("off", "off") }), "boardmaster")!, /non lu/);
  assert.match(modeNote(view({ mode: "on", ...bmOf("off", "off") }), "boardmaster")!, /SUP_BM=off/);
  assert.match(modeNote(view({ mode: "off", ...bmOf("idle", "dry") }), "boardmaster")!, /SUP_BM=dry/);
  assert.equal(modeNote(view({ mode: "off", ...bmOf("idle", "on") }), "boardmaster"), null);
  assert.equal(modeNote(view({ mode: "on", ...bmOf("off", "off") }), "tm-self-1"), null);
  assert.match(modeNote(view({ mode: "on", paused: "NO_IMPROVE", ...bmOf("off", "off") }), "boardmaster")!, /NO_IMPROVE/);
});

test("costLine : la part du plafond dépensée, au-delà marquée", () => {
  assert.deepEqual(costLine({ family: "tm-self", spentUsd: 0.42, capUsd: 5 }), { label: "Task-masters (self)", text: "0,42 $ / 5 $", pct: 8, over: false });
  assert.equal(costLine({ family: "boardmaster", spentUsd: 6, capUsd: 6 }).over, true);
  assert.equal(costLine({ family: "boardmaster", spentUsd: 0, capUsd: 0 }).pct, 0);
});
