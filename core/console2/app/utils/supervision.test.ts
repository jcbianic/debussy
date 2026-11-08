import { test } from "node:test";
import assert from "node:assert/strict";
import { agoOf, bmNote, bmStateLabel, costLine, downBanner, incidentAggregate, incidentRows, incidentsQuery, incidentFilterOf, modeNote, openEpisodes, recipients } from "./supervision.ts";
import type { IncidentView } from "../../contract-guildery/supervision.ts";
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

const paris = (iso: string) => new Date(iso).toLocaleTimeString("fr-FR", { timeZone: "Europe/Paris", hour: "2-digit", minute: "2-digit" });
const incident = (o: Partial<IncidentView>): IncidentView => ({ kind: "incident.card", cause: "run-silent", v: 2, remedies: [], ...o });

test("incidentsQuery : la garde d'un task-master passe en `instance`, et revient de la requête", () => {
  assert.equal(incidentsQuery({ instance: "tm-self-1", days: 90 }), "?days=90&instance=tm-self-1");
  assert.deepEqual(incidentFilterOf({ instance: "tm-self-1" }), { instance: "tm-self-1" });
});

test("incidentAggregate : le compte, p50 et p90 des durées, la part remédiée, les issues", () => {
  const list = [incident({ durationS: 600, outcome: "cleared", remedies: [{ by: "tm-self-1", act: "stop" }] }),
                incident({ durationS: 3000, outcome: "moved", remedies: [{ by: "tm-self-1", act: "stop" }] })];
  assert.deepEqual(incidentAggregate(list), { n: 2, p50: "10 min", p90: "50 min", remedied: "100 %", outcomes: "résolue seule 1 · repartie 1" });
  assert.deepEqual(incidentAggregate([]), { n: 0, p50: "–", p90: "–", remedied: "–", outcomes: "" });
});

test("incidentRows : une ligne par incident (fin, carte, cause, étape, durée, remèdes, issue), une issue choisie seule", () => {
  const list = [incident({ at: "2026-11-05T12:30:00Z", card: "c1", cause: "restarts-spent", step: "building", durationS: 600, outcome: "cleared",
                           episode: "c1:restarts-spent:x", since: "2026-11-05T12:20:00Z", until: "2026-11-05T12:30:00Z",
                           remedies: [{ at: "2026-11-05T12:30:00Z", by: "tm-self-1", act: "stop", run: "r0" }] }),
                incident({ at: "2026-11-05T12:10:00Z", card: "c1", durationS: 3000, outcome: "moved" })];
  const rows = incidentRows(list, "", paris);
  assert.deepEqual(rows.map((r) => [r.end, r.card, r.cause, r.step, r.dur, r.remedies, r.outcome]),
    [["13:30", "c1", "relances épuisées", "building", "10 min", "stop", "résolue seule"], ["13:10", "c1", "run silencieux", "–", "50 min", "–", "repartie"]]);
  assert.deepEqual([rows[0]!.window, rows[0]!.detail], ["13:20 → 13:30", ["13:30 · stop par tm-self-1 · run r0"]]);
  assert.equal(incidentRows(list, "moved", paris).length, 1);
});

test("openEpisodes : les épisodes ouverts des places vivantes d'un task-master, à part du journal", () => {
  const v = view({ instances: [inst("tm-self-1", { slots: [
    { card: "c1", assignedAt: at(100), episodes: [{ id: "c1:run-silent:x", cause: "run-silent", since: at(50), step: "building", detail: "tool Bash in flight" }] },
    { card: "c0", assignedAt: at(200), endedAt: at(150), episodes: [] }] })] });
  assert.deepEqual(openEpisodes(v, "tm-self-1", NOW, paris), [{ card: "c1", cause: "run silencieux", text: "depuis 14:10 (50 min) · building · tool Bash in flight" }]);
  assert.deepEqual(openEpisodes(v, "tm-self-9", NOW, paris), []);
});
