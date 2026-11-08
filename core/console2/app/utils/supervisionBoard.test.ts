import { test } from "node:test";
import assert from "node:assert/strict";
import { actionRows, bmInbox, boxNote, chipsOf, custody, filterBoard, panelHead, spendLine, selectionOf, selectionQuery, tabCounts, ticketsOf, tileSupervision, unreadEscalations } from "./supervisionBoard.ts";
import { at, fixtureDetail, fixtureView, S0, S1, S2, S3, T0 } from "./supervisionBoard.fixture.ts";

const paris = (iso: string) => new Date(iso).toLocaleTimeString("fr-FR", { timeZone: "Europe/Paris", hour: "2-digit", minute: "2-digit" });
const line = (c: { lines: string[] }) => c.lines.join(" · ");

test("chipsOf : une puce par task-master vivant, le Board Master, puis les retirés ; la note dit que personne ne juge", () => {
  const b = chipsOf(fixtureView(), new Set(), T0, paris);
  assert.deepEqual(b.chips.map((c) => c.id), ["tm-self-1", "tm-self-2", "boardmaster", "tm-self-3"]);
  assert.equal(b.note, "réveils coupés · personne ne juge");
  const [tm1, tm2, bm, tm3] = b.chips;
  assert.equal(line(tm1!), "3/5 cartes · 1 à juger · réveil 14:30 · 1 message");
  assert.equal(tm1!.tone, "live");
  assert.equal(line(tm2!), "1/5 cartes · 2 réveils ratés · jamais réveillé · échec 14:50");
  assert.deepEqual([tm2!.tone, tm2!.badge], ["down", "en panne"]);
  assert.deepEqual([bm!.tone, bm!.badge, line(bm!)], ["dashed", "pas encore en service", "1 non lu dans sa boîte"]);
  assert.deepEqual([tm3!.tone, line(tm3!)], ["retired", "retiré · post-mortem"]);
});

test("chipsOf : deux escalades en attente font « 2 non lus » ; un Board Master en service n'est ni pointillé ni la note", () => {
  const v = fixtureView();
  v.boardMaster.threads.push({ at: at(9), from: "tm-self-2", text: "deux réveils ratés", state: "pending" });
  assert.equal(line(chipsOf(v, new Set(), T0, paris).chips[2]!), "2 non lus dans sa boîte");
  v.boardMaster.state = "idle";
  v.boardMaster.mode = "on";
  const b = chipsOf(v, new Set(), T0, paris);
  assert.equal(b.chips[2]!.tone, "live");
  assert.equal(b.chips[2]!.badge, undefined);
  assert.equal(b.note, "réveils coupés");
  v.mode = "on";
  assert.equal(chipsOf(v, new Set(), T0, paris).note, null);
});

test("chipsOf : une carte de sa garde qui attend le Directeur se dit « t'attend » ; un retiré de plus de 2 jours n'a plus de puce", () => {
  const v = fixtureView();
  v.instances[2]!.retiredAt = new Date(T0 - 49 * 3600_000).toISOString();
  const b = chipsOf(v, new Set([v.instances[0]!.slots[2]!.card]), T0, paris);
  assert.deepEqual(b.chips.map((c) => c.id), ["tm-self-1", "tm-self-2", "boardmaster"]);
  assert.equal(line(b.chips[0]!), "3/5 cartes · 1 à juger · 1 t'attend · réveil 14:30 · 1 message");
});

test("chipsOf : une instance qui dit sa capacité (SUP-17) compte ses places, sinon 5 ; sans vue, rien", () => {
  const v = fixtureView();
  (v.instances[0] as { capacity?: number }).capacity = 3;
  assert.match(line(chipsOf(v, new Set(), T0, paris).chips[0]!), /^3\/3 cartes/);
  assert.deepEqual(chipsOf(null, new Set(), T0, paris), { chips: [], note: null });
});

test("selectionOf : ?sup, ?tab et ?gray de l'URL, un superviseur ou un onglet inconnus ignorés ; et retour", () => {
  assert.deepEqual(selectionOf({ sup: "tm-self-1", tab: "incidents", gray: "1" }), { sup: "tm-self-1", tab: "incidents", gray: true });
  assert.deepEqual(selectionOf({ sup: "tm-self-1" }), { sup: "tm-self-1", tab: "tickets", gray: false });
  assert.deepEqual(selectionOf({ sup: "boardmaster", tab: "incidents" }), { sup: "boardmaster", tab: "rapport", gray: false });
  assert.deepEqual(selectionOf({ sup: "<script>", tab: "tickets" }), { sup: null, tab: "tickets", gray: false });
  assert.deepEqual(selectionOf({ sup: ["tm-self-1"], tab: "nope" }), { sup: null, tab: "tickets", gray: false });
  assert.deepEqual(selectionQuery({ context: "x", sup: "old" }, { sup: "tm-self-2", tab: "actions", gray: true }), { context: "x", sup: "tm-self-2", tab: "actions", gray: "1" });
  assert.deepEqual(selectionQuery({ context: "x", sup: "tm-self-1", tab: "actions", gray: "1" }, { sup: null, tab: "tickets", gray: false }), { context: "x" });
  assert.deepEqual(selectionQuery({}, { sup: "tm-self-1", tab: "tickets", gray: false }), { sup: "tm-self-1" });
});

// Le board semé : s0 livrée, s1 et s2 en construction (tm-self-1), s3 en construction (tm-self-2), c9 une carte classique sans garde.
const board = () => [
  { id: "framing", label: "Cadrage", cards: [] as { task: string }[] },
  { id: "building", label: "Construction", cards: [{ task: S1 }, { task: S2 }, { task: S3 }] },
  { id: "review", label: "À valider", cards: [{ task: "c9" }] },
  { id: "delivered", label: "Livrée", cards: [{ task: S0 }] },
];

test("custody : les cartes de sa garde (finies comprises), les finies, celles des autres superviseurs ; le Board Master et un inconnu : aucun filtre", () => {
  const c = custody(fixtureView(), "tm-self-1")!;
  assert.deepEqual([...c.cards].sort(), [S0, S1, S2]);
  assert.deepEqual([...c.ended], [S0]);
  assert.ok(c.others.has(S3) && c.others.has("2026-11-04-s1") && !c.others.has(S1));
  assert.equal(custody(fixtureView(), "boardmaster"), null);
  assert.equal(custody(fixtureView(), "tm-self-9"), null);
  assert.equal(custody(null, "tm-self-1"), null);
});

test("filterBoard « masquer » : toutes les colonnes gardées, ses seules cartes, les étapes vides repliées à leur titre", () => {
  const f = filterBoard(board(), custody(fixtureView(), "tm-self-1"), "hide");
  assert.deepEqual(f.columns.map((c) => [c.id, c.cards.map((x) => x.task), c.collapsed]),
    [["framing", [], true], ["building", [S1, S2], false], ["review", [], true], ["delivered", [S0], false]]);
  assert.equal(f.summary, "3 cartes (1 finie) · 1 carte d'un autre superviseur masquée · 1 autre carte masquée");
  assert.deepEqual([...f.dimmed], []);
});

test("filterBoard « griser » : rien ne disparaît, les autres cartes sont grisées, aucune étape repliée", () => {
  const f = filterBoard(board(), custody(fixtureView(), "tm-self-1"), "dim");
  assert.deepEqual(f.columns.map((c) => [c.cards.length, c.collapsed]), [[0, false], [3, false], [1, false], [1, false]]);
  assert.deepEqual([...f.dimmed].sort(), [S3, "c9"].sort());
  assert.equal(f.summary, "3 cartes (1 finie) · 1 carte d'un autre superviseur grisée · 1 autre carte grisée");
});

test("filterBoard : sans garde (le Board Master tient tout le board), le board tel quel ; une garde sans carte au board le dit", () => {
  const f = filterBoard(board(), null, "hide");
  assert.deepEqual(f.columns.map((c) => c.cards.length), [0, 3, 1, 1]);
  assert.equal(f.summary, null);
  assert.ok(f.columns.every((c) => !c.collapsed));
  const v = fixtureView();
  v.instances[0]!.slots = [];
  assert.equal(filterBoard(board(), custody(v, "tm-self-1"), "hide").summary, "aucune de ses cartes au board · 1 carte d'un autre superviseur masquée · 4 autres cartes masquées");
});

test("tileSupervision : la classe pour une classe d'attention seulement (avec son âge), le badge du task-master, « 1 incident » tant qu'un épisode est ouvert", () => {
  const v = fixtureView();
  assert.deepEqual(tileSupervision(v, S1, T0), { holder: "tm-self-1", cls: { key: "run-silent", text: "run silencieux · 47 min" }, incidents: 1 });
  assert.deepEqual(tileSupervision(v, S2, T0), { holder: "tm-self-1", cls: null, incidents: 0 });
  assert.deepEqual(tileSupervision(v, S0, T0), { holder: "tm-self-1", cls: null, incidents: 0 });
  assert.deepEqual(tileSupervision(v, S3, T0), { holder: "tm-self-2", cls: { key: "blocked", text: "bloquée · 1 h 00" }, incidents: 1 });
  assert.equal(tileSupervision(v, "c9", T0), null);
  assert.equal(tileSupervision(null, S1, T0), null);
});

test("ticketsOf : ses 5 places, les finies d'abord, puis les vivantes (classe, épisode ouvert, dernière note), puis les places libres", () => {
  const rows = ticketsOf(fixtureView().instances[0]!, T0, paris);
  assert.deepEqual(rows.map((r) => r.kind === "slot" ? [r.n, r.card, r.guard] : [r.n, r.text]), [
    [1, S0, "10:00 → 13:00"], [2, S1, "11:40"], [3, S2, "13:20"],
    ["4–5", "2 places libres : l'instance prend ses prochaines cartes jusqu'à 5, puis se retire."]]);
  const [s0, s1, s2] = rows as Extract<(typeof rows)[number], { kind: "slot" }>[];
  assert.deepEqual([s0!.state, s0!.note?.topic, s0!.episode], [{ kind: "outcome", text: "livrée" }, "diagnosis", null]);
  assert.deepEqual(s1!.state, { kind: "class", text: "run silencieux · 47 min", attention: true });
  assert.equal(s1!.episode, "ouvert depuis 14:13 · building · tool Bash in flight");
  assert.deepEqual([s1!.note?.topic, s1!.note?.at], ["escalated", "14:40"]);
  assert.deepEqual([s2!.state, s2!.note], [{ kind: "class", text: "avance · 5 min", attention: false }, null]);
  const full = fixtureView().instances[2]!;
  assert.equal(ticketsOf(full, T0, paris).length, 5);
});

test("panelHead : l'état, les pastilles des places, le dernier réveil, le mode, les échecs, le coût de la famille contre son plafond", () => {
  const h = panelHead(fixtureView(), "tm-self-1", paris)!;
  assert.deepEqual(h.pips, ["ended", "live", "live", "free", "free"]);
  assert.deepEqual([h.state, h.cards, h.wake, h.mode, h.failures, h.cost.text], ["au repos", "3/5 cartes · 1 finie", "14:30 · fini · 2 aujourd'hui", "réveils coupés", "0 échec", "0,60 $ / 5 $"]);
  const d = panelHead(fixtureView(), "tm-self-2", paris)!;
  assert.deepEqual([d.state, d.wake, d.failures], ["en panne", "jamais réveillé", "2 échecs"]);
  assert.equal(panelHead(fixtureView(), "tm-self-3", paris)!.state, "retiré");
  assert.equal(panelHead(fixtureView(), "tm-self-9", paris), null);
});

test("tabCounts : ce que chaque onglet compte, de la vue (et des incidents ou gestes une fois lus)", () => {
  assert.deepEqual(tabCounts(fixtureView(), "tm-self-1"), { tickets: "2 + 1 finie", incidents: "1 ouvert", parler: "1 en attente" });
  assert.deepEqual(tabCounts(fixtureView(), "tm-self-1", { incidents: 2, actions: 12 }), { tickets: "2 + 1 finie", incidents: "2 · 1 ouvert", actions: "12", parler: "1 en attente" });
  assert.deepEqual(tabCounts(fixtureView(), "tm-self-3"), { tickets: "5 finies", postmortem: "retiré" });
});

test("actionRows « gestes » : heure, verbe, carte, run, épisode court, coût, résultat ; un refus porte sa raison", () => {
  const t = actionRows(fixtureDetail(), "gestes", paris);
  assert.deepEqual(t.cols, ["Heure", "Verbe", "Carte", "Run", "Épisode", "Coût", "Résultat"]);
  assert.deepEqual(t.rows.map((r) => r.cells[1]), ["memo", "escalate", "nudge", "aside"]);
  assert.deepEqual(t.rows[0]!.cells, ["14:58", "memo", "—", "w-tm1", "—", "—", "ok"]);
  assert.deepEqual(t.rows[3]!.cells, ["14:34", "aside", S1, "r1", "s1:run-silent:20261105T1413", "0,03 $", "ok"]);
  assert.equal(t.rows[2]!.cells[6], "refusé");
  assert.equal(t.rows[2]!.why, "nudge: run-silent takes a stop, not a nudge");
  assert.equal(t.rows[2]!.tone, "refused");
});

test("actionRows : les notes, les questions de côté, les réveils (raison et coût) ; spendLine dit le jour contre le plafond", () => {
  const d = fixtureDetail();
  assert.deepEqual(actionRows(d, "notes", paris).rows.map((r) => r.cells), [["14:40", S1, "escaladé", "port 8910 : un nettoyage."]]);
  assert.deepEqual(actionRows(d, "asides", paris).rows[0]!.cells, ["14:25", S1, "Et le sous-agent ?", "Fini.", "0,02 $"]);
  assert.deepEqual(actionRows(d, "wakes", paris).rows.map((r) => r.cells), [["14:30", "14:59", "fini", "0,42 $", `changed: ${S1} run-silent`], ["12:20", "12:28", "fini", "0,15 $", "—"]]);
  assert.equal(spendLine(d), "Aujourd'hui : réveils 0,57 $ + questions 0,03 $");
});

test("unreadEscalations : ses lignes en attente dans la boîte du Board Master, rien de celles des autres ni des lues", () => {
  const v = fixtureView();
  v.boardMaster.threads.push({ at: at(9), from: "tm-self-2", text: "autre", state: "pending" }, { at: at(60), from: "tm-self-1", text: "lue", state: "read" });
  assert.deepEqual(unreadEscalations(v, "tm-self-1").map((m) => m.text), ["port 8910 : un nettoyage des passerelles de test, deux bin/test figés cette semaine."]);
  assert.deepEqual(unreadEscalations(v, "tm-self-9"), []);
  assert.deepEqual(unreadEscalations(null, "tm-self-1"), []);
});

test("boxNote : ce que sa boîte attend, et que personne ne la lira tant que les réveils sont coupés", () => {
  const v = fixtureView();
  assert.equal(boxNote(v, "tm-self-1"), "1 message en attente (inbox/tm-self-1) : il le lira à son prochain réveil. Réveils coupés : pas de prochain réveil.");
  v.mode = "on";
  assert.equal(boxNote(v, "tm-self-1"), "1 message en attente (inbox/tm-self-1) : il le lira à son prochain réveil.");
  assert.equal(boxNote(v, "tm-self-2"), "Sa boîte est vide.");
});

test("bmInbox : ce qui attend non lu dans la boîte du Board Master, et de qui", () => {
  const v = fixtureView();
  assert.deepEqual(bmInbox(v), { n: 1, text: "1 non lu : une escalade de tm-self-1." });
  v.boardMaster.threads.push({ at: at(9), from: "director", text: "x", state: "pending" }, { at: at(8), from: "tick", text: "y", state: "pending" });
  assert.deepEqual(bmInbox(v), { n: 3, text: "3 non lus : une escalade de tm-self-1, un message de toi, un mot du tick." });
  v.boardMaster.threads = [];
  assert.deepEqual(bmInbox(v), { n: 0, text: "Rien en attente." });
});
