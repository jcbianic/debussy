// Extension Guildery au contrat de la passerelle : les releases du PRODUIT (Debussy n'a pas cette notion, sa « release » est une
// version de son cœur : voir docs/GLOSSARY.md). Ce fichier n'est PAS vendu : il appartient à Guildery, à côté de `contract/` (vendu,
// debussy@791c1b0, intouchable). Il suit les mêmes règles : des types plats, des optionnels pour ce que Guildery ne sait pas dire
// (jamais simulé), `unavailable` pour nommer ce qui manque. Implémenté par console2/gateway/guildery_gateway/releases.py.
//
// Annonce : `Snapshot.features` contient « releases » quand le cache GitHub de la v1 (runtime/console-gh.json) est lisible.
// Lecture : GET /api/releases (la liste) et GET /api/release/:id (une release, ses portes en détail). Écriture : voir `ReleaseCommand` ; `ReleasesView.commands`
// nomme les `kind` que la passerelle sert (aucun tant qu'elle n'en sert pas).

import { ContractError } from "../contract/contract.ts";

export const RELEASE_GATES = ["scope", "grill", "build", "review", "straighten", "ci", "notes", "ship", "publish", "postmortem"] as const;
export type ReleaseGateId = (typeof RELEASE_GATES)[number];
// Trois contrôles empilés dans une seule porte à l'écran (mise au carré, CI finale, notes) : l'ordre ci-dessus fait foi.
export type GateStatus = "done" | "active" | "you" | "bad" | "locked";
export type ReleaseType = "patch" | "minor" | "major";
// release : branche release/x.y.z ; auto : lot auto/<date> ; deps : lot de dépendances. Les lots n'ont ni cadrage, ni grill, ni notes :
// leurs portes absentes ne sont pas dans `gates`.
export type ReleaseKind = "release" | "auto" | "deps";
export type ReleaseStatus = "planned" | "running" | "shipped";

export type GateView = {
  id: ReleaseGateId; status: GateStatus;
  progress: number;           // 0..1, pour la barre
  done: number; total: number; // les deux compteurs que l'écran met en phrase (« 3/12 livrées »)
  waiting?: number;           // ce qui attend le Directeur dans cette porte
  reason?: string;            // pourquoi cette porte est dans cet état, dit par la v1 (un contrôle, une réserve)
};

export type ReleaseBudget = { usd: number; days: number };

export type ReleaseRowView = {
  id: string;                  // la version : « 1.6.0 », « auto-2026-10-26 » ; pour une planifiée, l'identifiant du plan (« p-…»)
  kind: ReleaseKind; status: ReleaseStatus;
  version: string; provisional?: boolean; // provisional : le numéro que la nature prendrait aujourd'hui, la branche n'existe pas
  branch?: string;
  type?: ReleaseType;          // la nature (bin/lib/release_steps.py nature_of) ; absente pour un lot
  title: string;               // la direction du Directeur (release-priorities.json), à défaut le jalon
  direction?: string;
  openedAt?: string; shippedAt?: string; head?: string;
  budget?: ReleaseBudget;      // du plan (operating/release-plan.json) ; absent tant que le Directeur n'en a pas fixé
  spentUsd?: number;           // le coût des sessions de la release (facts.cost_usd), pas celui des PR du produit
  order: number;               // position dans la file ; les releases fusionnées et en route sont épinglées en tête
  pinned: boolean;             // true : on ne la déplace pas (en route ou fusionnée)
  counts: { issues: number; issuesClosed: number; prs: number; prsMerged: number };
  gates: GateView[];           // vide pour une planifiée sans branche et pour une fusionnée
  waiting: number;             // total « à toi » de la release
};

export type ReleaseFeature =
  | "scope-priorities"   // un classement des priorités du périmètre : la v1 n'a qu'un texte de direction
  | "scope-estimates"    // taille et coût estimé de chaque ticket : absents de la v1
  | "budget"             // budget en $ et en jours par release : le plan (release-plan.json) le porte, vide jusqu'au premier réglage
  | "publish"            // l'étape de publication de l'image après la fusion : pas modélisée par la v1 (l'archive suppose le déploiement)
  | "incidents"          // le journal d'incidents d'une release : pas de source
  | "commands";          // les commandes d'écriture (ReleaseCommand)

// Une étape du train d'un contexte de production (`train` de contexts/<id>.json, console2/MAPPING.md § 25), dite par les cartes que la
// passerelle lit sur GitHub : jamais simulée. `status` réutilise celui des portes : `locked` = pas ouverte ou pas dite, avec `reason`.
export type ProductionStepView = {
  id: string; label: string; kind: "work" | "pr" | "base" | "promotion";
  status: GateStatus; progress: number; done: number; total: number;
  waiting?: number; reason?: string; at?: string; manual?: true;
};
// Une ligne de la page Releases par contexte de production, présente même sans aucune release.
export type ProductionLineView = { id: string; context: string; label: string; repo?: string; base?: string; steps: ProductionStepView[]; waiting: number };

export type ReleasesView = {
  rev: string; at: string;
  base?: string;                                  // la dernière version fusionnée
  next?: Partial<Record<ReleaseType, string>>;    // le numéro que chaque nature prendrait aujourd'hui (new_release_proposals)
  releases: ReleaseRowView[];
  unavailable: ReleaseFeature[];
  commands?: ReleaseCommandKind[];                // les commandes de release que la passerelle sert (absent ou vide : aucune)
  production?: ProductionLineView[];              // une ligne par contexte de production déclaré par l'instance (absent sans contexte)
};

// ── le détail d'une release ──

export type TicketView = { n: number; title: string; url?: string; state: "open" | "closed"; dept?: string; type?: string; priority?: string; pr?: "merged" | "open" | "none"; labels?: string[] };
export type ScopeSection = {
  direction: string; agreedAt?: string; agreed?: number[];   // les issues que le Directeur a validées (cadrage)
  added?: number[]; recheck?: number[];                       // entrées depuis la validation ; changements à revalider
  tickets: TicketView[];
};
export type GrillOption = { key: string; label: string; effect: string };
export type GrillQuestionView = {
  id: string; round: number; theme?: string; owner?: string; high: boolean;
  question: string; context?: string; approach?: string; options: GrillOption[];
  recommendation?: { key: string; text: string };
  refs?: number[];
  answer?: { key: string; at: string; note?: string };      // « later » ne tranche pas (answer.key === "later")
  thread: { from: string; at: string; text: string }[];       // le fil : ce que le griller et Product ont répondu
  settled: boolean;
};
export type GrillTalk = { from: string; at: string; text: string; me: boolean };   // un message de la conversation du grill (grill-<version>)
export type GrillSection = { discussion?: GrillTalk[]; open: boolean; waived?: boolean; reason?: string; unanswered: string[]; questions: GrillQuestionView[] };

// Les choix de la v1 (bin/console, /api/review/answer, app.js) : fix, follow-up (= « issue », gardé comme alias), accept, dig.
export const FINDING_VERDICTS = ["fix", "issue", "follow-up", "accept", "dig"] as const;
export type FindingVerdict = (typeof FINDING_VERDICTS)[number];
export type FindingView = {
  id: string; round: number; dimension: string; severity: "blocker" | "major" | "minor"; title: string; detail: string;
  evidence: string[]; refs: number[]; proposal?: string; effort?: string; recommendation?: string;
  answer?: { verdict: FindingVerdict; at: string; note?: string };
};
export type ReviewSection = {
  verdict?: "ready" | "fix-first" | string; summary?: string; stale: boolean; preview: boolean;
  dimensions: { id: string; verdict: string; summary: string }[];
  findings: FindingView[];
  debt?: { added: string[]; removed: string[] }; metrics?: string[];
};

export type CheckLevel = "ok" | "info" | "warn" | "bad"; // « info » : un point sans conséquence sur la porte (mise au carré de la v1)
export type CheckView = { id: string; level: CheckLevel; label: string; detail?: string; nums?: number[] };
// L'étape d'une PR, la règle `prStage` de la v1 (gateway pr_stage.py). Colonnes du Build : building|fixes → Build, review|proving → Revue PR,
// ready → À valider (« à toi »), mergeq → Intégration, merged → Livrée.
export type PullStage = "merged" | "building" | "review" | "fixes" | "mergeq" | "proving" | "ready";
export type PullView = { n: number; title: string; url?: string; state: "draft" | "open" | "merged" | "closed"; additions?: number; deletions?: number; labels?: string[]; issues?: number[]; draft?: boolean; stage?: PullStage };
export type CiRunView = { sha?: string; state: "pass" | "fail" | "pending"; at?: string; label?: string };

// GET /api/release/{id}/pr/{n} : la fiche d'une PR de la release, lue sans appel réseau. Les textes de raison sont rendus par la console
// d'après `reasonKey` (merged, worker_running, review_running, draft, approved, director_feedback, never_reviewed, commits_unreviewed,
// base_blocked, fixes_requested, demo_running, demo_due, review_ok) et `reasonArgs` (horodatages ISO bruts : at, since, wait).
export type PullSessionView = { id: string; role: string; status: string; startedAt?: string };
export type PullReviewView = { verdict: string; at?: string; url?: string; needsFixes?: boolean; baseBlocked?: boolean; baseWait?: string };
export type PullVerdictView = { kind: string; at: string; handled: boolean };
export type PullDemoView = { path: string; kind: string };
export type WhyIssueView = { n: number; title: string; reason: string[] };
export type ReleasePullDetailView = {
  rev: string; at: string; release: string; pull: PullView & { stage: PullStage };
  reasonKey: string; reasonArgs: Record<string, unknown>;
  ci?: "ok" | "pending" | "failing"; ciFailing?: string[]; tldr?: string; size?: string;
  review?: PullReviewView; verdict?: PullVerdictView;
  sessions: PullSessionView[]; demos?: PullDemoView[]; stackedOn?: number; whyIssues?: WhyIssueView[];
  unavailable: ReleaseFeature[];
};
// GET /api/release/{id}/pr/{n}/diff?ctx=3|fn|all : `pr_diff` de la v1 ; au-delà d'un plafond, les derniers fichiers sont omis.
export type PullDiffLine = { t: "+" | "-" | " "; old: number | null; new: number | null; text: string };
export type PullDiffFile = { path: string; previous: string | null; status: string; additions: number; deletions: number; binary: boolean; hunks: { header: string; lines: PullDiffLine[] }[] };
export type PullDiffView = { n: number; sha: string; base: string; ctx: "3" | "fn" | "all"; files: PullDiffFile[]; truncated?: boolean; omitted?: number };

export type ReleaseDetailView = {
  rev: string; at: string; row: ReleaseRowView;
  scope?: ScopeSection; grill?: GrillSection; build?: { pulls: PullView[]; integrated: boolean; todo: number[] };
  review?: ReviewSection; straighten?: { level: CheckLevel; checks: CheckView[] }; ci?: { runs: CiRunView[]; requested: boolean };
  notes?: CheckView[]; ship?: { ready: boolean; head?: string; pr?: number; checks: CheckView[] };
  postmortem?: { archivedAt?: string; written: boolean };
  facts?: { costUsd: number; sessions: number };
  unavailable: ReleaseFeature[];
};

// ── les commandes d'écriture ──
// Elles écrivent dans l'état vivant : operating/release-plan.json (Data, comme release-priorities.json) pour le plan, et les actes
// de la v1 pour le reste. Chacune est un `kind` de POST /api/command ; la passerelle ne sert que ceux de `ReleasesView.commands`
// et répond « unsupported » (501, message explicite) aux autres. `release-plan-budget` n'est pas servi : la v1 n'a pas de budget par release.
export type ReleaseCommand =
  | { kind: "release-plan-order"; ids: string[] }                                             // l'ordre des releases planifiées
  | { kind: "release-plan-add"; type: ReleaseType; title: string; direction?: string }         // une release planifiée, sans branche
  | { kind: "release-plan-budget"; id: string; usd?: number; days?: number }
  | { kind: "release-direction"; id: string; text: string }                                   // = /api/release-priority de la v1 (vide : l'efface)
  | { kind: "release-new"; version: string; text: string; issues?: number[]; note?: string }   // = /api/release/new (version : <patch|mineure|majeure>-<mot>)
  | { kind: "grill-answer"; id: string; question: string; key: string; note?: string }        // = /api/grill/answer ; key : une option, agree|other|no|dig|later
  | { kind: "grill-visual"; id: string; question: string; note?: string }                     // = /api/grill/visual (« Montre-moi »)
  | { kind: "grill-message"; id: string; text: string }                                       // = /api/message du fil du grill (grill-<version>), à Product
  | { kind: "review-answer"; id: string; finding: string; verdict: FindingVerdict; note?: string } // = /api/review/answer
  | { kind: "ship-merge"; id: string; head: string }                                          // = /api/ship/merge : la tête vue par le Directeur
  | { kind: "ask-answer"; key: string; choice: AskChoice; note?: string }                      // = /api/ask : key = la clé de l'ask (asks.md), choice A à D, later ou other (note requise)
  | { kind: "ask-brief"; key: string; note: string }                                          // = /api/brief (« Pas assez clair ») : la remarque faite au lecteur
  | { kind: "mail-send"; to: string; text: string; thread?: string }                          // = /api/message : au maestro (governor) ou à un département, dans un fil (le plus récent du département par défaut)
  | { kind: "pr-verdict"; id: string; pr: number; verdict: PullVerdictKind; note?: string; proof?: string } // = /api/pr : id = la release de la PR ; changes et question veulent une note
  | { kind: "switch-set"; name: SwitchName; enabled: boolean }                                 // = /api/pause|build|discord|verify : enabled = la chose marche (false : pause posée, orchestre coupé...)
  | { kind: "line-set"; line: LineName; enabled: boolean }                                     // = /api/improve (improve : l'auto-amélioration) ou /api/release/line (release:<version> : une release ouverte) ; enabled = elle tourne (false : arrêtée)
  | { kind: "wake" }                                                                          // = /api/wake : le governor cherche du travail maintenant
  | { kind: "quota-reread" }                                                                 // = /api/quota/refresh : relire le quota sans attendre le cache (autre kind que le `quota-refresh` du contrat vendu, que la passerelle ne sert pas)
  | { kind: "gh-refresh" }                                                                    // = /api/refresh : relire GitHub
  | { kind: "budget-set"; week?: BudgetLevelSet; fiveHour?: BudgetLevelSet; maxWorkers?: number; note?: string } // = /api/budget : un niveau absent est « normal » ; tout normal efface la consigne
  | { kind: "pace-set"; pace: PaceName }                                                       // le sélecteur du header (proposition 2026-11-02-d1) : pause = PAUSE ; play = ni PAUSE ni consigne ; ff = ni PAUSE, semaine et fenêtre en burn
  | { kind: "pool-set"; improve: number }                                                    // les places d'auto-amélioration (IMPROVE_MAX, operating/workers.json) : un entier de 0 à pool - 1
  | { kind: "services-restart"; units: ServiceUnit[]; build?: true };                        // redémarrer la console v2 et/ou la passerelle : un sous-ensemble sans doublon de SERVICE_UNITS (le tick se réveille par `wake`) ; build:true (la console seule) la reconstruit d'abord
export const SERVICE_UNITS = ["console2", "gateway"] as const;
export type ServiceUnit = (typeof SERVICE_UNITS)[number];
export const SWITCH_NAMES = ["pause", "build", "discord", "verify", "vpn"] as const;
export type SwitchName = (typeof SWITCH_NAMES)[number];
export type LineName = "improve" | `release:${string}`;   // improve : l'auto-amélioration ; release:<version> : une release (ou un lot) ouverte
export const RELEASE_LINE_PREFIX = "release:";
export const RELEASE_LINE = /^release:[A-Za-z0-9._-]{1,40}$/;
export const releaseLine = (version: string): LineName => `${RELEASE_LINE_PREFIX}${version}`;
export const PACE_NAMES = ["pause", "play", "ff"] as const;
export type PaceName = (typeof PACE_NAMES)[number];
export type PaceView = PaceName | "custom";   // custom : une consigne sur mesure (un niveau économe, un seul niveau qui brûle), aucun des trois
export const BUDGET_MODES = ["burn", "frugal", "normal"] as const;
export type BudgetMode = (typeof BUDGET_MODES)[number];
export type BudgetLevelSet = { mode: BudgetMode; until?: string; capPct?: number };   // until : date ISO, dans le futur, 8 jours au plus (refus de la v1 sinon)
export type ReleaseCommandKind = ReleaseCommand["kind"];
export const ASK_CHOICES = ["A", "B", "C", "D", "later", "other"] as const;
export type AskChoice = (typeof ASK_CHOICES)[number];
export const MAIL_KINDS: readonly ReleaseCommandKind[] = ["ask-answer", "ask-brief", "mail-send"];
export const PULL_VERDICT_KINDS = ["approve", "changes", "question", "hold", "proof"] as const;
export type PullVerdictKind = (typeof PULL_VERDICT_KINDS)[number];
export const RELEASE_COMMAND_KINDS: readonly ReleaseCommandKind[] = ["release-plan-order", "release-plan-add", "release-plan-budget", "release-direction", "release-new", "grill-answer", "grill-visual", "grill-message", "review-answer", "ship-merge", "ask-answer", "ask-brief", "mail-send", "pr-verdict", "switch-set", "line-set", "wake", "quota-reread", "gh-refresh", "budget-set", "pace-set", "pool-set", "services-restart"];
export const isReleaseCommandKind = (kind: unknown): kind is ReleaseCommandKind => typeof kind === "string" && (RELEASE_COMMAND_KINDS as readonly string[]).includes(kind);

const ID = /^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$/;        // une version (« 1.6.0 »), un lot (« auto-2026-10-26 »), un identifiant du plan (« p-… »)
const REF = /^[A-Za-z0-9][A-Za-z0-9._:-]{0,79}$/;     // une question du grill, un constat de la revue
const KEY = /^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$/;
const ASK_KEY = /^[0-9a-f]{10}$/;
const DEPT = /^[a-z][a-z0-9_-]{0,19}$/;
const MAIL_THREAD = /^[a-z][a-z0-9]*-[\w.-]{1,70}$/;
const HEAD = /^[0-9a-f]{7,40}$/i;
const PROVISIONAL = /^(patch|mineure|majeure)-[a-z0-9][a-z0-9-]{0,22}[a-z0-9]$/;
export const RELEASE_LINE_MAX = 200;                    // RELPRIO_MAX de la v1
export const RELEASE_NOTE_MAX = 3000;
export const RELEASE_MESSAGE_MAX = 4000;                // clean() de la v1 coupe un message à 4000
export const RELEASE_PLAN_MAX = 200;
export const MAIL_TEXT_MAX = 4000;                      // clean() de la v1 : un message
export const ASK_NOTE_MAX = 3000;                       // la note d'une réponse à une ask
export const ASK_BRIEF_MAX = 2000;                      // la remarque faite au lecteur
export const BUDGET_NOTE_MAX = 1000;                    // clean(note, 1000) de la v1

// Valide une commande de release reçue de l'extérieur. Refuse, ne corrige pas (comme parseCommand) : une clé inconnue est une erreur.
export function parseReleaseCommand(raw: unknown): ReleaseCommand {
  if (typeof raw !== "object" || raw === null || Array.isArray(raw)) throw new ContractError("commande attendue : un objet");
  const c = raw as Record<string, unknown>;
  if (!isReleaseCommandKind(c.kind)) throw new ContractError("commande de release inconnue", "kind");
  const kind = c.kind;
  const only = (keys: string[]) => { for (const key of Object.keys(c)) if (!["kind", ...keys].includes(key)) throw new ContractError(`champ inconnu : ${key}`, key); };
  const text = (field: string, max: number, required = false): string | undefined => {
    const v = c[field];
    if (v === undefined) { if (required) throw new ContractError(`${field} manquant`, field); return undefined; }
    if (typeof v !== "string" || (required && v.trim() === "")) throw new ContractError(`${field} : texte${required ? " non vide" : ""} attendu`, field);
    if (v.length > max) throw new ContractError(`${field} : ${max} caractères au plus`, field);
    return v;
  };
  const id = (field: string, re: RegExp): string => {
    const v = c[field];
    if (typeof v !== "string" || !re.test(v)) throw new ContractError(`${field} invalide`, field);
    return v;
  };
  switch (kind) {
    case "release-plan-order": {
      only(["ids"]);
      if (!Array.isArray(c.ids) || c.ids.length > RELEASE_PLAN_MAX || !c.ids.every((x) => typeof x === "string" && ID.test(x))) throw new ContractError("ids : une liste d'identifiants", "ids");
      if (new Set(c.ids).size !== c.ids.length) throw new ContractError("ids : un identifiant deux fois", "ids");
      return { kind, ids: c.ids as string[] };
    }
    case "release-plan-add": {
      only(["type", "title", "direction"]);
      if (c.type !== "patch" && c.type !== "minor" && c.type !== "major") throw new ContractError("type : patch, minor ou major", "type");
      const title = text("title", RELEASE_LINE_MAX, true)!.trim();
      const direction = text("direction", RELEASE_LINE_MAX);
      return { kind, type: c.type, title, ...direction ? { direction } : {} };
    }
    case "release-plan-budget": {
      only(["id", "usd", "days"]);
      const out: { usd?: number; days?: number } = {};
      for (const f of ["usd", "days"] as const) {
        if (c[f] === undefined) continue;
        if (typeof c[f] !== "number" || !Number.isFinite(c[f]) || (c[f] as number) < 0 || (c[f] as number) > 1e6) throw new ContractError(`${f} : un nombre positif`, f);
        out[f] = c[f] as number;
      }
      if (out.usd === undefined && out.days === undefined) throw new ContractError("usd ou days attendu", "usd");
      return { kind, id: id("id", ID), ...out };
    }
    case "release-direction": {
      only(["id", "text"]);
      const direction = text("text", RELEASE_LINE_MAX);   // vide : efface la direction
      if (direction === undefined) throw new ContractError("text manquant", "text");
      return { kind, id: id("id", ID), text: direction.trim() };
    }
    case "release-new": {
      only(["version", "text", "issues", "note"]);
      const version = id("version", PROVISIONAL);
      const t = text("text", RELEASE_LINE_MAX, true)!.trim();
      let issues: number[] | undefined;
      if (c.issues !== undefined) {
        if (!Array.isArray(c.issues) || c.issues.length > 12 || !c.issues.every((n) => Number.isInteger(n) && n > 0)) throw new ContractError("issues : douze numéros au plus", "issues");
        issues = c.issues as number[];
      }
      const note = text("note", RELEASE_NOTE_MAX);
      return { kind, version, text: t, ...issues ? { issues } : {}, ...note ? { note } : {} };
    }
    case "grill-answer": {
      only(["id", "question", "key", "note"]);
      const note = text("note", RELEASE_NOTE_MAX);
      return { kind, id: id("id", ID), question: id("question", REF), key: id("key", KEY), ...note ? { note } : {} };
    }
    case "grill-visual": {
      only(["id", "question", "note"]);
      const note = text("note", RELEASE_NOTE_MAX);
      return { kind, id: id("id", ID), question: id("question", REF), ...note ? { note } : {} };
    }
    case "grill-message": {
      only(["id", "text"]);
      return { kind, id: id("id", ID), text: text("text", RELEASE_MESSAGE_MAX, true)!.trim() };
    }
    case "ask-answer": {
      only(["key", "choice", "note"]);
      if (!(ASK_CHOICES as readonly unknown[]).includes(c.choice)) throw new ContractError("choice : A à D, later ou other", "choice");
      const note = text("note", ASK_NOTE_MAX)?.trim();
      if (c.choice === "other" && !note) throw new ContractError("note : une autre réponse veut une note", "note");
      return { kind, key: id("key", ASK_KEY), choice: c.choice as AskChoice, ...note ? { note } : {} };
    }
    case "ask-brief": {
      only(["key", "note"]);
      return { kind, key: id("key", ASK_KEY), note: text("note", ASK_BRIEF_MAX, true)!.trim() };
    }
    case "mail-send": {
      only(["to", "text", "thread"]);
      const thread = c.thread === undefined ? undefined : id("thread", MAIL_THREAD);
      return { kind, to: id("to", DEPT), text: text("text", MAIL_TEXT_MAX, true)!.trim(), ...thread ? { thread } : {} };
    }
    case "review-answer": {
      only(["id", "finding", "verdict", "note"]);
      if (!(FINDING_VERDICTS as readonly unknown[]).includes(c.verdict)) throw new ContractError("verdict manquant ou inconnu", "verdict");
      const note = text("note", RELEASE_NOTE_MAX);
      return { kind, id: id("id", ID), finding: id("finding", REF), verdict: c.verdict as FindingVerdict, ...note ? { note } : {} };
    }
    case "ship-merge": {
      only(["id", "head"]);
      return { kind, id: id("id", ID), head: id("head", HEAD) };
    }
    case "pr-verdict": {
      only(["id", "pr", "verdict", "note", "proof"]);
      if (typeof c.pr !== "number" || !Number.isInteger(c.pr) || c.pr < 1 || c.pr > 1e9) throw new ContractError("pr : un numéro de PR", "pr");
      if (!(PULL_VERDICT_KINDS as readonly unknown[]).includes(c.verdict)) throw new ContractError("verdict manquant ou inconnu", "verdict");
      const note = text("note", RELEASE_NOTE_MAX);
      const proof = text("proof", 300);
      if (c.verdict === "proof" && !proof) throw new ContractError("proof : la ligne de preuve demandée", "proof");
      if (c.verdict !== "proof" && proof) throw new ContractError("proof : seulement pour une preuve", "proof");
      return { kind, id: id("id", ID), pr: c.pr, verdict: c.verdict as PullVerdictKind, ...note ? { note } : {}, ...proof ? { proof } : {} };
    }
    case "switch-set": {
      only(["name", "enabled"]);
      if (!(SWITCH_NAMES as readonly unknown[]).includes(c.name)) throw new ContractError("name : pause, build, discord, verify ou vpn", "name");
      if (typeof c.enabled !== "boolean") throw new ContractError("enabled : true ou false", "enabled");
      return { kind, name: c.name as SwitchName, enabled: c.enabled };
    }
    case "line-set": {
      only(["line", "enabled"]);
      if (c.line !== "improve" && !(typeof c.line === "string" && RELEASE_LINE.test(c.line))) throw new ContractError("line : improve ou release:<version>", "line");
      if (typeof c.enabled !== "boolean") throw new ContractError("enabled : true ou false", "enabled");
      return { kind, line: c.line as LineName, enabled: c.enabled };
    }
    case "wake": case "quota-reread": case "gh-refresh": {
      only([]);
      return { kind };
    }
    case "budget-set": {
      only(["week", "fiveHour", "maxWorkers", "note"]);
      const level = (field: "week" | "fiveHour"): BudgetLevelSet | undefined => {
        const v = c[field];
        if (v === undefined) return undefined;
        if (typeof v !== "object" || v === null || Array.isArray(v)) throw new ContractError(`${field} : un objet { mode, until, capPct }`, field);
        const l = v as Record<string, unknown>;
        for (const key of Object.keys(l)) if (!["mode", "until", "capPct"].includes(key)) throw new ContractError(`champ inconnu : ${field}.${key}`, field);
        if (!(BUDGET_MODES as readonly unknown[]).includes(l.mode)) throw new ContractError(`${field}.mode : burn, frugal ou normal`, field);
        if (l.mode === "normal") {
          if (Object.keys(l).length > 1) throw new ContractError(`${field} : normal n'a ni échéance ni plafond`, field);
          return { mode: "normal" };
        }
        if (typeof l.until !== "string" || l.until.trim() === "" || l.until.length > 40) throw new ContractError(`${field}.until : une échéance (date ISO) est requise`, field);
        if (l.capPct !== undefined) {
          if (l.mode !== "frugal") throw new ContractError(`${field}.capPct : seulement pour « économe »`, field);
          if (typeof l.capPct !== "number" || !Number.isInteger(l.capPct) || l.capPct < 1 || l.capPct > 99) throw new ContractError(`${field}.capPct : un entier de 1 à 99`, field);
        }
        return { mode: l.mode as BudgetMode, until: l.until.trim(), ...l.capPct !== undefined ? { capPct: l.capPct as number } : {} };
      };
      const week = level("week");
      const fiveHour = level("fiveHour");
      if (c.maxWorkers !== undefined && (typeof c.maxWorkers !== "number" || !Number.isInteger(c.maxWorkers) || c.maxWorkers < 1 || c.maxWorkers > 24)) throw new ContractError("maxWorkers : un entier de 1 à 24", "maxWorkers");
      const note = text("note", BUDGET_NOTE_MAX);
      return { kind, ...week ? { week } : {}, ...fiveHour ? { fiveHour } : {}, ...c.maxWorkers !== undefined ? { maxWorkers: c.maxWorkers as number } : {}, ...note?.trim() ? { note: note.trim() } : {} };
    }
    case "pool-set": {
      only(["improve"]);
      if (typeof c.improve !== "number" || !Number.isInteger(c.improve) || c.improve < 0 || c.improve > 23) throw new ContractError("improve : un entier de 0 à 23", "improve");
      return { kind, improve: c.improve };
    }
    case "services-restart": {
      only(["units", "build"]);
      if (!Array.isArray(c.units) || c.units.length === 0) throw new ContractError("units : console2 et/ou gateway", "units");
      for (const u of c.units) {
        if (u === "tick") throw new ContractError("units : le tick se réveille par « Réveiller » (wake), il ne redémarre pas", "units");
        if (!(SERVICE_UNITS as readonly unknown[]).includes(u)) throw new ContractError("units : console2 et/ou gateway", "units");
      }
      if (new Set(c.units).size !== c.units.length) throw new ContractError("units : sans doublon", "units");
      if ("build" in c && (c.build !== true || c.units.length !== 1 || c.units[0] !== "console2")) throw new ContractError("build : seulement true, et seulement avec units [console2]", "build");
      return { kind, units: c.units as ServiceUnit[], ...("build" in c ? { build: true as const } : {}) };
    }
    case "pace-set": {
      only(["pace"]);
      if (!(PACE_NAMES as readonly unknown[]).includes(c.pace)) throw new ContractError("pace : pause, play ou ff", "pace");
      return { kind, pace: c.pace as PaceName };
    }
  }
}

// ── les interrupteurs (GET /api/switches) : l'état des fichiers-drapeaux de operating/, lu sans rien écrire ──
export type SwitchView = { name: SwitchName; enabled: boolean; since?: string; text?: string };   // enabled : la chose marche ; since et text : le drapeau qui la coupe
export type StopView = { on: boolean; since?: string; text?: string };
export type LineView = { line: LineName; label: string; enabled: boolean; since?: string; text?: string };   // enabled : la ligne tourne ; since et text : l'heure et le motif de son arrêt
export type BudgetLevelView = { mode: BudgetMode; until?: string; capPct?: number; active: boolean };   // active faux : l'échéance est passée
export type BudgetView = { week?: BudgetLevelView; fiveHour?: BudgetLevelView; maxWorkers?: number; note?: string; by?: string; at?: string };
// Le pool de sessions en vigueur : `improve` places d'auto-amélioration sur `max` (pool-set), `running` y tournent (improve-*), `workers` chantiers à côté ; `full` : la règle de `Sessions` (service/sessions.py) (un improve-* ne démarre pas).
export type PoolView = { max: number; improve: number; running: number; workers: number; full: boolean };
export type SwitchesView = {
  rev: string; at: string;
  switches: SwitchView[];
  hardstop: StopView;      // l'arrêt dur du quota hebdomadaire (bin/tick) : « Reprendre » le lève avec la pause
  lines: LineView[];       // les lignes de production, chacune arrêtée et relancée par line-set (operating/NO_IMPROVE pour l'auto-amélioration, operating/RELEASE_OFF/<version> pour une release)
  budget?: BudgetView;
  pool?: PoolView;                   // le pool en vigueur et sa part d'auto-amélioration (pool-set) ; absent d'une passerelle qui ne le sert pas
  pace?: PaceView;                   // le sélecteur du header (pace-set), lu des mêmes fichiers ; absent d'une passerelle qui ne le sert pas
  commands?: ReleaseCommandKind[];   // ceux de ces kinds que la passerelle sert
};

// Le plan : operating/release-plan.json. Le seul fichier que cette extension crée ; la v1 ne le lit pas.
export type ReleasePlanFile = {
  order?: string[];                                       // ids dans l'ordre voulu (versions et identifiants « p-… »)
  budgets?: Record<string, ReleaseBudget>;
  planned?: { id: string; type: ReleaseType; title: string; direction?: string; createdAt: string }[];
};
