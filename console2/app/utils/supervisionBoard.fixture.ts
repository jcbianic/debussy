// La vue de GET /api/supervision que la passerelle sert sur l'état semé par supervision_fixture.seed puis seed_activity (SUP-16), à
// T0 = 2026-11-05T14:00Z (15:00 à Paris), écrite à la main : les tests des utilitaires du board la lisent comme la console la recevrait.
import type { SupervisionView, SupervisorDetailView } from "../../contract-guildery/supervision.ts";

export const T0 = Date.parse("2026-11-05T14:00:00.000Z");
export const at = (minAgo: number) => new Date(T0 - minAgo * 60_000).toISOString().replace(/\.000Z$/, "Z");
export const DAY = "2026-11-05";
export const [S0, S1, S2, S3] = [0, 1, 2, 3].map((n) => `${DAY}-s${n}`) as [string, string, string, string];

export const fixtureView = (): SupervisionView => ({
  at: at(0),
  mode: "off",
  down: ["tm-self-2"],
  costs: [{ family: "tm-self", spentUsd: 0.6, capUsd: 5 }, { family: "boardmaster", spentUsd: 0, capUsd: 6 }],
  instances: [
    {
      id: "tm-self-1", board: "self", createdAt: at(300), failures: 0, down: false,
      slots: [
        { card: S0, assignedAt: at(300), endedAt: at(120), outcome: "landed", episodes: [],
          lastNote: { at: at(129), topic: "diagnosis", by: "tm-self-1", text: "relances épuisées : bin/test tient encore le port 8910 après le stop." } },
        { card: S1, assignedAt: at(200), cardClass: "run-silent", classSince: at(47),
          episodes: [{ id: `${S1}:run-silent:20261105T1413`, cause: "run-silent", since: at(47), step: "building", detail: "tool Bash in flight" }],
          lastNote: { at: at(20), topic: "escalated", by: "tm-self-1", text: "port 8910 : je demande au Board Master un nettoyage des passerelles de test." } },
        { card: S2, assignedAt: at(100), cardClass: "moving", classSince: at(5), episodes: [] },
      ],
      wake: { run: "w-tm1", at: at(30), reason: `changed: ${S1} run-silent`, status: "done", wakesToday: 2 },
      memo: { text: `${S1} : bin/test figé deux fois cette semaine sur le port de la passerelle.`, at: at(2) },
      threads: [
        { at: at(40), from: "director", text: `Regarde ${S1} : le bin/test me semble figé.`, state: "read" },
        { at: at(29), from: "tm-self-1", text: "Vu : bin/test figé 45 min, arrêté une fois ; le tick le relance.", state: "reply" },
        { at: at(3), from: "director", text: "Et maintenant ?", state: "pending" },
      ],
    },
    {
      id: "tm-self-2", board: "self", createdAt: at(90), failures: 2, lastFailureAt: at(10), down: true,
      slots: [{ card: S3, assignedAt: at(90), cardClass: "blocked", classSince: at(60),
                episodes: [{ id: `${S3}:blocked:20261105T1400`, cause: "blocked", since: at(60), step: "building" }] }],
      threads: [],
    },
    {
      id: "tm-self-3", board: "self", createdAt: "2026-11-04T08:10:00Z", retiredAt: "2026-11-04T17:02:00Z", failures: 0, down: false,
      slots: [1, 2, 3, 4, 5].map((n) => ({ card: `2026-11-04-s${n}`, assignedAt: "2026-11-04T08:12:00Z", endedAt: "2026-11-04T16:00:00Z",
                                         outcome: n === 3 || n === 4 ? "close" as const : "landed" as const, episodes: [] })),
      threads: [],
    },
  ],
  boardMaster: {
    state: "absent", mode: "off", failures: 0,
    report: { text: "Rien d'urgent : une carte arrêtée puis relancée.", at: at(20) },
    tellDirector: [{ at: at(15), text: `${S3} bloquée : un droit manque sur console2/.output.` }],
    threads: [
      { at: at(16), from: "tm-self-1", text: "port 8910 : un nettoyage des passerelles de test, deux bin/test figés cette semaine.", state: "pending" },
      { at: at(15), from: "boardmaster", text: `${S3} bloquée : un droit manque sur console2/.output.`, state: "reply" },
    ],
  },
  asides: [
    { at: at(35), by: "tm-self-1", card: S1, q: "Et le sous-agent ?", a: "Fini.", costUsd: 0.02 },
    { at: at(50), by: "tm-self-1", card: S1, q: "Que fait bin/test ?", a: "Il attend le port 8910.", costUsd: 0.03 },
  ],
  custodyFaults: [],
});

// GET /api/supervision/instances/tm-self-1, raccourci : quatre gestes, une note, une question de côté, deux réveils.
export const fixtureDetail = (): SupervisorDetailView => ({
  id: "tm-self-1", at: at(0),
  actions: [
    { at: at(2), verb: "memo", run: "w-tm1", result: "ok" },
    { at: at(16), verb: "escalate", run: "w-tm1", result: "ok 1.md" },
    { at: at(21), verb: "nudge", card: S1, run: "r1", episode: `${S1}:run-silent:20261105T1413`, result: "refused: nudge: run-silent takes a stop, not a nudge" },
    { at: at(26), verb: "aside", card: S1, run: "r1", episode: `${S1}:run-silent:20261105T1413`, costUsd: 0.03, result: "ok digest" },
  ],
  wakes: [
    { run: "w-tm1", startedAt: at(30), endedAt: at(1), status: "done", costUsd: 0.42, reason: `changed: ${S1} run-silent` },
    { run: "w-tm1a", startedAt: at(160), endedAt: at(152), status: "done", costUsd: 0.15, reason: "" },
  ],
  notes: [{ at: at(20), card: S1, topic: "escalated", text: "port 8910 : un nettoyage." }],
  asides: [{ at: at(35), card: S1, q: "Et le sous-agent ?", a: "Fini.", tier: "digest", costUsd: 0.02 }],
  spentToday: { wakesUsd: 0.57, asidesUsd: 0.03 },
});
