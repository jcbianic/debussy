import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../test/i18n.ts";
import { attentionWords, changeSaid, type Attention } from "./attention.ts";

const fr = tongueOf("fr");
const en = tongueOf("en");
const PAST = Date.parse("2026-11-10T00:00:00Z");
const facts = { act: "", session: "", session_name: "", session_title: "", status: "", why: "", cycle: "", count: 0, by: "", latest: "", running: "", source: "", updatable: false, changes: [], unfilled: [], connectors: [], agents: [], template: "", name: "", ledger: 0, reads: 0, window: "", until: "" };
const a = (over: object): Attention => ({ ...facts, tone: "warn", ...over }) as unknown as Attention;
const both = (item: Attention, french: [string, string], english: [string, string]) => {
  const f = attentionWords(item, fr, "UTC", PAST), e = attentionWords(item, en, "UTC", PAST);
  assert.deepEqual([f.title, f.detail], french, `fr ${item.kind}`);
  assert.deepEqual([e.title, e.detail], english, `en ${item.kind}`);
};

test("the ledger, a file that does not read, a failed cycle and a failed session are worded in both languages", () => {
  both(a({ kind: "ledger_mismatch", ledger: 89, reads: 88 }),
    ["Les données de l'instance viennent d'un Debussy plus récent que celui qui tourne", "Le ledger est en v89, ce Debussy lit jusqu'à v88 : redémarrez sur le plus récent avant de laisser travailler l'instance."],
    ["The instance's data come from a Debussy newer than the one that runs", "The ledger is at v89, this Debussy reads up to v88: restart on the newer one before letting the instance work."]);
  both(a({ kind: "ledger_mismatch", ledger: 87, reads: 88 }),
    ["Les données de l'instance ont été remplacées par une copie plus ancienne", "Le ledger est en v87, ce Debussy lit jusqu'à v88."],
    ["The instance's data were replaced by an older copy", "The ledger is at v87, this Debussy reads up to v88."]);
  both(a({ kind: "unreadable", why: "bad toml" }), ["La définition de l'instance ne se lit pas", "debussy.toml : bad toml"], ["The instance's definition cannot be read", "debussy.toml: bad toml"]);
  both(a({ kind: "not_restarted", cycle: "update", why: "not a fast-forward" }),
    ["La dernière mise à jour a échoué", "not a fast-forward ; Debussy tourne toujours sur l'ancien code"], ["The last update failed", "not a fast-forward; Debussy still runs on the old code"]);
  both(a({ kind: "not_restarted", cycle: "restart" }),
    ["Le dernier redémarrage a échoué", "Debussy est reparti sur l'ancienne définition"], ["The last restart failed", "Debussy came back on the old definition"]);
  both(a({ kind: "session_failed", status: "failed", session_name: "alpha", session_title: "L'instance Démo" }),
    ["La session de l'instance alpha s'est arrêtée en erreur", "L'instance Démo"], ["The instance's session alpha stopped on an error", "L'instance Démo"]);
  assert.equal(attentionWords(a({ kind: "session_failed", status: "lost", session_name: "alpha" }), fr, "UTC", PAST).title, "La session de l'instance alpha a été perdue (son processus a disparu)");
});

test("a pause, a budget, a held line, a missing Product and a missing session are worded in both languages", () => {
  assert.equal(attentionWords(a({ kind: "paused" }), en, "UTC", PAST).title, "Debussy is paused");
  assert.equal(attentionWords(a({ kind: "paused" }), fr, "UTC", PAST).detail, "rien de nouveau ne démarre tant que le fichier PAUSE est dans son état");
  assert.equal(attentionWords(a({ kind: "budget" }), fr, "UTC", PAST).title, "Budget atteint : rien de nouveau ne démarre");
  assert.equal(attentionWords(a({ kind: "budget" }), en, "UTC", PAST).title, "Budget reached: nothing new starts");
  assert.equal(attentionWords(a({ kind: "budget_recomputed" }), fr, "UTC", PAST).title, "Dépense recalculée : les coûts des runs sont désormais comptés sans le cumul de la session");
  both(a({ kind: "pace", why: "rythme dépassé : 7 j à 62 % pour une cible de 48 % : en attente" }), ["Rythme dépassé : rien de nouveau ne démarre", "rythme dépassé : 7 j à 62 % pour une cible de 48 % : en attente"],
    ["Pace exceeded: nothing new starts", "rythme dépassé : 7 j à 62 % pour une cible de 48 % : en attente"]);
  both(a({ kind: "queue_held", why: "machine saturée : cpu 91 % : en attente" }), ["La file des commandes longues est retenue par la machine", "machine saturée : cpu 91 % : en attente"],
    ["The line of long commands is held by the machine", "machine saturée : cpu 91 % : en attente"]);
  assert.equal(attentionWords(a({ kind: "no_product" }), fr, "UTC", PAST).detail, 'le dépôt qu\'elle fait avancer : product = "owner/name" dans debussy.toml');
  assert.equal(attentionWords(a({ kind: "no_product" }), en, "UTC", PAST).title, "The instance has no Product");
  assert.equal(attentionWords(a({ kind: "no_session" }), en, "UTC", PAST).title, "The instance has no session yet");
});

test("a closed quota is worded with its window and when it reopens, and says when no end is known", () => {
  const seven = a({ kind: "quota", tone: "bad", window: "seven_day", until: "2026-11-09T16:00:00Z" });
  const [f, e] = [attentionWords(seven, fr, "UTC", PAST), attentionWords(seven, en, "UTC", PAST)];
  assert.deepEqual([f.title, f.detail], ["Quota atteint (7 jours) : rien ne démarre", "repart à 16:00"]);
  assert.deepEqual([e.title, e.detail], ["Quota reached (7 days): nothing starts", "reopens at 16:00"]);
  assert.equal(attentionWords(a({ kind: "quota", tone: "bad", window: "five_hour", until: "" }), fr, "UTC", PAST).title, "Quota atteint (5 heures) : rien ne démarre");
  assert.equal(attentionWords(a({ kind: "quota", tone: "bad", window: "five_hour", until: "" }), en, "UTC", PAST).detail, "no reopening time is known: Debussy reads the quota again");
  assert.equal(attentionWords(seven, fr, "Europe/Paris", PAST).detail, "repart à 17:00");
});

test("a Debussy behind, with its plurals, and whether it can be updated from here", () => {
  both(a({ kind: "behind", by: "tag", latest: "0.2.0", count: 1, running: "0.0.0", updatable: true }), ["Debussy 0.2.0 est publié", "1 version au-dessus de 0.0.0"], ["Debussy 0.2.0 is published", "1 version above 0.0.0"]);
  assert.equal(attentionWords(a({ kind: "behind", by: "tag", count: 2, running: "0.0.0", updatable: true }), fr, "UTC", PAST).detail, "2 versions au-dessus de 0.0.0");
  assert.equal(attentionWords(a({ kind: "behind", by: "tag", count: 2, running: "0.0.0", updatable: true }), en, "UTC", PAST).detail, "2 versions above 0.0.0");
  assert.equal(attentionWords(a({ kind: "behind", by: "tag", count: 2, running: "0.0.0" }), fr, "UTC", PAST).detail, "2 versions au-dessus de 0.0.0 ; la version de Debussy n'est pas fixée pour cette instance (aucune épingle de tag dans son pyproject.toml) : elle ne se met pas à jour d'ici");
});

test("a changed definition lists its fields, an extension's off and reconfigured marks included; agents with no file are counted", () => {
  const change = (over: object) => ({ field: "name", running: "A", defined: "B", running_off: [], defined_off: [], reconfigured: false, ...over });
  both(a({ kind: "changed", act: "restart", changes: [change({}), change({ field: "extensions", running: "alpha", defined: "alpha, beta", defined_off: ["alpha"] })] }),
    ["La définition a changé depuis le démarrage", "name : A → B · extensions : alpha → alpha (éteinte), beta"], ["The definition has changed since the start", "name: A → B · extensions: alpha → alpha (off), beta"]);
  assert.equal(changeSaid(change({ field: "extensions", running: "alpha", defined: "alpha", reconfigured: true }) as never, fr), "extensions : alpha → alpha (configuration modifiée)");
  assert.equal(changeSaid(change({ field: "icon", running: null, defined: "logo.svg" }) as never, en), "icon: — → logo.svg");
  const one = a({ kind: "unfilled", count: 1, unfilled: [{ agent: "hr", posts: [{ function: "handler", post: "Poste", scope_name: "B" }] }] });
  both(one, ["1 agent tient un poste sans être défini", "hr (Prend les cartes « Poste » (B)) : debussy instance agents pull --template hr"], ["1 agent holds a post without being defined", "hr (Handles “Poste” cards (B)): debussy instance agents pull --template hr"]);
  assert.equal(attentionWords(a({ kind: "unfilled", count: 2, unfilled: [] }), fr, "UTC", PAST).title, "2 agents tiennent un poste sans être définis");
  both(a({ kind: "template_changed", tone: "info", act: "library", count: 2, names: ["a.png", "b.png"] }),
    ["2 avatars ont changé dans leur source : a.png, b.png", ""],
    ["2 avatars changed in their source: a.png, b.png", ""]);
  both(a({ kind: "template_changed", tone: "info", act: "library", count: 1, names: ["a.png"] }),
    ["1 avatar a changé dans sa source : a.png", ""],
    ["1 avatar changed in its source: a.png", ""]);
  both(a({ kind: "miscast", tone: "info", names: ["farrenc", "ghost"] }),
    ["La distribution des personas est à revoir : farrenc, ghost", ""],
    ["The cast of personas needs a look: farrenc, ghost", ""]);
  both(a({ kind: "miscast", tone: "info", names: [], why: "cast.toml : mal écrit" }),
    ["La distribution des personas est à revoir", "cast.toml : mal écrit"],
    ["The cast of personas needs a look", "cast.toml : mal écrit"]);
});

test("the connectors' lines name the servers; the agents are drawn by the page, the reading error is the detail", () => {
  const lead = { id: "lead", name: "Lead" };
  const c = (server: string, status: string) => ({ server, status, kind: "local", command: "", agents: [lead] });
  both(a({ kind: "mcp_failed", tone: "bad", connectors: [c("github", "failed"), c("slack", "needs-auth")] }),
    ["Connecteur en échec : github, slack", ""], ["Connector failed: github, slack", ""]);
  both(a({ kind: "mcp_undeclared", tone: "bad", connectors: [c("claude_ai_Gmail", "undeclared")] }),
    ["Connecteur reçu sans être déclaré : claude_ai_Gmail", ""], ["Connector received without being declared: claude_ai_Gmail", ""]);
  both(a({ kind: "mcp_undefined", tone: "warn", connectors: [c("ghost", "undefined")], why: "mcp.toml : cassé" }),
    ["Connecteur nommé mais jamais défini : ghost", "mcp.toml : cassé"], ["Connector named but never defined: ghost", "mcp.toml : cassé"]);
  both(a({ kind: "mcp_unrestricted", tone: "info", act: "agents", count: 1, agents: [lead] }),
    ["1 agent a accès à tous les connecteurs du compte", "Aucune clé mcp dans son fichier."], ["1 agent has access to all the account's connectors", "No mcp key in its file."]);
  assert.equal(attentionWords(a({ kind: "mcp_unrestricted", tone: "info", count: 3, agents: [lead] }), fr, "UTC", PAST).title, "3 agents ont accès à tous les connecteurs du compte");
});

test("the quota's line counts the cards in line, says when everything resumes, and keeps its former words with none", () => {
  const now = Date.parse("2026-11-09T14:25:00Z");
  const queued = a({ kind: "quota", tone: "bad", window: "seven_day", until: "2026-11-09T16:00:00Z", count: 3 });
  const f = attentionWords(queued, fr, "UTC", now), e = attentionWords(queued, en, "UTC", now);
  assert.deepEqual([f.title, f.detail], ["Quota atteint (7 jours) : 3 cartes en file", "Rien ne démarre ; tout repart seul à 16:00 (dans 1 h 35 min)."]);
  assert.deepEqual([e.title, e.detail], ["Quota reached (7 days): 3 cards in line", "Nothing starts; everything resumes by itself at 16:00 (in 1 h 35 min)."]);
  assert.equal(attentionWords({ ...queued, count: 1 }, fr, "UTC", now).title, "Quota atteint (7 jours) : 1 carte en file");
  assert.equal(attentionWords({ ...queued, count: 0 }, fr, "UTC", now).title, "Quota atteint (7 jours) : rien ne démarre");
});

test("343:C1 the instance's repository, behind and not pushed, is worded in both languages", () => {
  both(a({ kind: "repo_behind", count: 3, source: "origin/main", command: "git -C /m pull --ff-only" }),
    ["Le dépôt de l'instance a 3 commits que l'instance ne fait pas tourner", "origin/main"],
    ["The instance's repository has 3 commits the instance does not run", "origin/main"]);
  both(a({ kind: "repo_behind", count: 1, source: "origin/main" }),
    ["Le dépôt de l'instance a 1 commit que l'instance ne fait pas tourner", "origin/main"],
    ["The instance's repository has 1 commit the instance does not run", "origin/main"]);
  both(a({ kind: "repo_ahead", tone: "info", count: 1 }), ["1 commit de l'instance n'est pas poussé", ""], ["1 commit of the instance is not pushed", ""]);
});

test("567:C1 nobody taking the requests is worded in both languages, with the gestures a publication already asked", () => {
  const title = ["Rien ne prend vos demandes : une partie de Debussy est arrêtée", "Nothing takes your requests: a part of Debussy is stopped"];
  both(a({ kind: "no_taker", tone: "bad", command: "debussy start" }),
    [title[0]!, "La boucle de `debussy start` ne tourne plus : mettre à jour, publier et redémarrer sont refusés. Relancez-la dans un terminal, dans le dossier de l'instance."],
    [title[1]!, "The loop of `debussy start` no longer runs: updating, publishing and restarting are refused. Start it again in a terminal, in the instance's folder."]);
  both(a({ kind: "no_taker", tone: "bad", command: "debussy start", count: 1 }),
    [title[0]!, "La boucle de `debussy start` ne tourne plus : mettre à jour, publier et redémarrer sont refusés. Relancez-la dans un terminal, dans le dossier de l'instance. À la relance, elle publie aussitôt le brouillon demandé : 1 geste."],
    [title[1]!, "The loop of `debussy start` no longer runs: updating, publishing and restarting are refused. Start it again in a terminal, in the instance's folder. When it starts again, it publishes the requested draft at once: 1 gesture."]);
  assert.match(attentionWords(a({ kind: "no_taker", count: 3 }), fr, "UTC", PAST).detail, /3 gestes\.$/);
  assert.match(attentionWords(a({ kind: "no_taker", count: 3 }), en, "UTC", PAST).detail, /3 gestures\.$/);
});

test("UX 5: every title is in plain words, whatever the kind: no file, no key, no command, no version of the ledger; what is technical is in the detail", () => {
  const kinds: Record<Attention["kind"], object> = {
    no_taker: {}, ledger_mismatch: { ledger: 89, reads: 88 }, unreadable: { why: "ligne 3" }, not_restarted: { cycle: "restart" }, session_failed: { status: "failed", session_name: "alpha" }, quota: { window: "seven_day" },
    paused: {}, budget: {}, pace: {}, budget_recomputed: {}, queue_held: {}, no_product: {}, behind: { latest: "0.2.0" }, repo_behind: { count: 2 }, repo_ahead: { count: 2 }, changed: {}, no_session: {}, unfilled: { count: 2 },
    template_changed: { count: 1, names: ["Ravel"] }, mcp_failed: {}, mcp_undeclared: {}, mcp_undefined: {}, mcp_unrestricted: { count: 11 }, miscast: { names: [] },
  };
  for (const [kind, over] of Object.entries(kinds)) for (const tongue of [fr, en]) assert.doesNotMatch(attentionWords(a({ kind, ...over }), tongue, "UTC", PAST).title, /\.toml|\.json|`|ledger|\bmcp\b|sans fichier|with no file/i, kind);
  assert.equal(attentionWords(a({ kind: "mcp_undefined" }), fr, "UTC", PAST).detail, "À définir dans mcp.toml.");
});
