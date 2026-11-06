// Copié de debussy@791c1b0 (src/gateway/contract.ts), ne pas éditer ici. ÉCART LOCAL Guildery : voir LOCAL-PATCHES.md (verdict `later`, n° 1 ; fil de session, n° 2 ; Go `where` et `board-mode`, n° 6 ; mode des cartes `board-cards`, n° 8 ; réponses en lot `answers`, n° 13 ; Mode présence `board-focus`, n° 17).
// Le contrat entre le cœur et la console : la seule chose que les deux côtés connaissent.
// Aucune dépendance, aucun HTML, aucun type interne du cœur (ni JournalEvent, ni WorkflowDefinition).
// Il évolue par ajout de champs optionnels ou de variantes de commande ; une rupture incrémente CONTRACT_VERSION.

import type { CardView, StepView } from "./contract/card.ts";
import type { ConsumptionRow } from "./contract/consumption.ts";
import type { CardDetailView } from "./contract/detail.ts";
import type { FutureFeature } from "./contract/features.ts";
import type { HostView } from "./contract/host.ts";
import type { AgentsView, BrandView, IncidentView, QuotaView, SettingsView, StatsView, VersionView } from "./contract/instance.ts";
import { FOLLOWUP_KINDS, POSTMORTEM_OUTCOMES, type FollowupKind, type PostmortemFollowupInput, type PostmortemOutcome } from "./contract/postmortem.ts";
import { PROOF_DEVICES, PROOF_LANGS, PROOF_THEMES, type ProofVariantView } from "./contract/proof.ts";
import type { SessionDetailView, SessionThreadView, SessionView } from "./contract/sessions.ts";
import type { EffectiveSettingsView, SettingsHistoryEntry, SettingsSchemaView, SettingsStateView } from "./contract/settings.ts";

export const CONTRACT_VERSION = 1;

// Les types de vues et leurs constantes vivent par famille dans `contract/` ; ce fichier reste le point d'entrée public (cœur, console,
// tests n'importent que lui) et garde ce qui n'est pas une vue : l'enveloppe `Snapshot`, les commandes, leur validation, la passerelle.
export * from "./contract/card.ts";
export * from "./contract/consumption.ts";
export * from "./contract/detail.ts";
export * from "./contract/features.ts";
export * from "./contract/host.ts";
export * from "./contract/instance.ts";
export * from "./contract/interactions.ts";
export * from "./contract/postmortem.ts";
export * from "./contract/proof.ts";
export * from "./contract/sessions.ts";
export * from "./contract/settings.ts";

// Un fichier du magasin d'artefacts, prêt à servir.
export type ArtifactFile = { type: string; bytes: Uint8Array; immutable: boolean };

export type Snapshot = {
  v: typeof CONTRACT_VERSION;
  // Strictement croissant : change quand le contenu change, jamais quand seule l'heure change.
  rev: number;
  at: string;
  contexts: { id: string; label: string }[];
  steps: StepView[];
  brand?: BrandView;
  cards: CardView[];
  stats?: StatsView;
  quota?: QuotaView;
  // Les réglages en vigueur (ADR 0009), relus du journal ; présents quand le cœur applique au moins un levier.
  settings?: SettingsView;
  // Le résumé des Réglages (ADR 0012) : manifeste chargé, écarts, lot ouvert. Présent avec la fonctionnalité `settings-read`.
  settingsState?: SettingsStateView;
  versions: { core?: VersionView; console?: VersionView; instance?: VersionView };
  incidents: IncidentView[];
  // L'interrupteur d'arrêt des agents (ADR 0007), relu du journal.
  agents?: AgentsView;
  // Sessions ouvertes et pas encore terminées ; ne change que sur les événements de session.
  sessionsRunning?: number;
  // Ces sessions ouvertes réparties par lieu (la somme fait `sessionsRunning`).
  sessionsWhere?: { local: number; cloud: number };
  // Les commandes acceptées maintenant : une commande absente répond « unsupported ».
  capabilities: CommandKind[];
  // Règle : FUTURE_FEATURES moins ce que ce cœur produit (`PRODUCED` dans live.ts : sections de carte du journal, `sessions`, `host`,
  // `agents-switch`, `card-postmortem`), plus `card-diff` (effet `diff` injecté) et `card-visual` (commande de preuve ou capture).
  // `contexts` et `production-board` sont produits dès que l'instance déclare au moins un contexte.
  // Restent : `conversations`, `themes`, `instance-version`, et les fonctionnalités des Réglages.
  unavailable: FutureFeature[];
  // Signal positif (ADR 0012) : les fonctionnalités nées après ce champ que le cœur produit. Absent ou sans l'entrée, elle n'est
  // pas servie, même absente de `unavailable`. Une console ignore une entrée qu'elle ne connaît pas.
  features?: string[];
};

// ÉCART LOCAL Guildery (à proposer à Debussy) : `later` (« Pas maintenant ») ajouté. La v1 de Guildery le sait ; voir LOCAL-PATCHES.md.
export type VerdictKind = "validate" | "adjust" | "reject" | "later";

// Un retour ancré sur le diff : fichier, numéro de bloc (hunk) et ligne dans ce bloc.
export type DiffCommentInput = { file: string; hunk: number; line: number; text: string };

// Une réponse d'un lot `answers` : une option, un texte, ou les deux (écart local, LOCAL-PATCHES.md n° 13).
export type AnswerInput = { question: string; optionId?: string; text?: string };

export type Command =
  // ÉCART LOCAL Guildery : `where` (un Go seul) dit où part la session ; `board-mode` règle le mode d'exécution d'un board (LOCAL-PATCHES.md n° 6).
  | { kind: "verdict"; task: string; verdict: VerdictKind; note?: string; where?: "local" | "cloud" }
  | { kind: "board-mode"; context: string; mode: "local" | "cloud" | "both"; default?: "local" | "cloud" }
  // ÉCART LOCAL Guildery : `board-cards` règle comment naissent les nouvelles cartes d'un board, classique ou orchestrée (LOCAL-PATCHES.md n° 8).
  | { kind: "board-cards"; context: string; cards: "classic" | "orchestrated" }
  // ÉCART LOCAL Guildery : `board-focus` allume ou éteint le Mode présence d'un board : les Go sont mis en réserve, le cadrage et la validation passent d'abord (LOCAL-PATCHES.md n° 17).
  | { kind: "board-focus"; context: string; on: boolean }
  // `context` : un contexte déclaré par l'instance ; absent, la carte est dans « self ». Un contexte de production a son propre
  // workflow et son dépôt : la carte y est posée.
  // ÉCART LOCAL Guildery : `cardMode` choisit le mode de CETTE carte (sans `context` seulement), sinon le défaut du board (LOCAL-PATCHES.md n° 11) ;
  // `screen` est la page que le Directeur regarde (sans `context` seulement, sans espace, 200 caractères au plus) (LOCAL-PATCHES.md n° 15).
  | { kind: "problem"; description: string; context?: string; cardMode?: "classic" | "orchestrated"; screen?: string }
  // Interactions consultatives (ADR 0005) : journalisées, lues par le moteur à l'itération suivante, jamais bloquantes.
  // Réponse à une question du dernier cadrage : une option, un texte, ou les deux. Une seule réponse par question.
  | { kind: "answer"; task: string; question: string; optionId?: string; text?: string }
  // ÉCART LOCAL Guildery : les réponses du Director à plusieurs questions ouvertes d'une carte orchestrée, en un seul lot (10 au plus, une par question ; LOCAL-PATCHES.md n° 13).
  | { kind: "answers"; task: string; answers: AnswerInput[] }
  // Demande de précision : l'agent répond par un tour `agent` (effet asynchrone, absent de `capabilities` s'il n'est pas injecté).
  | { kind: "clarify"; task: string; question: string; text: string }
  | { kind: "choose-piste"; task: string; piste: string }
  // Un lot de retours sur le diff (50 au plus).
  | { kind: "comment"; task: string; comments: DiffCommentInput[] }
  | { kind: "message"; task: string; text: string }
  // Demande de point sur une carte : une session courte en lecture seule répond par un tour `agent` dans le fil
  // (effet asynchrone, absent de `capabilities` s'il n'est pas injecté). Le texte est facultatif.
  | { kind: "ask"; task: string; text?: string }
  // Preuves visuelles (ADR 0006). Revue : refusée (`conflict`) si la clé est inconnue ou périmée.
  | { kind: "proof-review"; task: string; key: string; state: "ok" | "retry"; note?: string }
  // Retour sur une capture : lu par le moteur à l'itération suivante, comme un retour sur le diff.
  | { kind: "proof-comment"; task: string; key: string; device: ProofVariantView["device"]; lang: ProofVariantView["lang"]; theme: ProofVariantView["theme"]; x?: number; y?: number; text: string }
  // Relance la commande de l'instance au commit courant (effet asynchrone, absent de `capabilities` sans lui).
  | { kind: "proof-regenerate"; task: string; key?: string }
  // Post-mortem d'une carte livrée (ADR 0007) : consultatif, le dernier fait foi. Les suites de `kind: "carte"` créent une carte.
  | { kind: "postmortem"; task: string; outcome: PostmortemOutcome; observed: string; wentWell?: string[]; toImprove?: string[]; followups?: PostmortemFollowupInput[] }
  // Interrupteur d'arrêt des agents (ADR 0007) : suspendu, aucune nouvelle session ne démarre ; les sessions en cours terminent.
  // `context` : ne pause ou ne reprend que ce contexte (`self` compris) ; sans lui, l'instance entière.
  | { kind: "agents"; state: "suspended" | "active"; reason?: string; context?: string }
  // Ferme une carte en cours : elle passe à l'étape terminale « closed » et ce qui tourne pour elle est interrompu.
  // `invalid` si la carte est inconnue ; `conflict` si elle est déjà à une étape terminale, ou si le workflow n'a pas d'étape « closed ».
  | { kind: "close"; task: string }
  // Force la sonde du quota sans attendre le délai habituel, puis rediffuse le snapshot. Un plancher court (~30 s) évite de
  // surcharger l'endpoint : en dessous, la commande est acceptée sans nouvel appel. Absente de `capabilities` sans source de quota.
  | { kind: "quota-refresh" }
  // Déplace une session de build en cours : arrêtée là où elle tourne, reprise sur sa branche de l'autre côté (`to`).
  // `invalid` si la session est inconnue ou n'est pas un build ; `conflict` si elle ne tourne plus ou est déjà à `to`.
  | { kind: "relocate"; session: string; to: "local" | "cloud" }
  // Tire la dernière version du cœur et redémarre. Sans effet si le cœur est à jour.
  | { kind: "update" }
  // Relance une carte bloquée : livraison arrêtée (nouveau go implicite, plafond remis à zéro) ou cadrage en échec.
  | { kind: "retry"; task: string }
  // Leviers du panneau de contrôle (ADR 0009) : journalisés, annulables (`undo: true` rétablit la valeur d'avant le dernier changement),
  // annoncés dans `capabilities` seulement quand le cœur les applique. Ils valent pour les sessions à venir ; `null` retire le réglage.
  | Revertible<{ kind: "sessions-ceiling"; max: number | null }>
  | Revertible<{ kind: "quota-strategy"; strategy: "none" | "protect" }>
  | Revertible<{ kind: "quota-reserve"; percent: number }>
  | Revertible<{ kind: "profile-model"; profile: string; model: string | null }, "profile">
  | Revertible<{ kind: "placement"; place: "local" | "cloud" }>
  | Revertible<{ kind: "max-turns"; profile: string; max: number | null }, "profile">
  | Revertible<{ kind: "group-ceiling"; group: "context" | "activity"; key: string; max: number | null }, "group" | "key">
  | Revertible<{ kind: "alert-thresholds"; framingVersions?: number; deliveryMinutes?: number; testFailures?: number }>
  // Actions sur une session en cours (journalisées ; `session-stop` ne s'annule pas, `session-pause` se reprend par `paused: false`).
  | { kind: "session-pause"; session: string; paused: boolean }
  | { kind: "session-stop"; session: string }
  | { kind: "session-move"; session: string; place: "local" | "cloud" };

// Une commande de réglage, ou son annulation (seuls `kind` et sa clé l'identifient).
type Revertible<T extends { kind: string }, K extends string = never> = T | (Pick<T, "kind" | Extract<keyof T, K>> & { undo: true });

export const LEVER_KINDS = ["sessions-ceiling", "quota-strategy", "quota-reserve", "profile-model", "placement", "max-turns", "group-ceiling", "alert-thresholds"] as const;
export type LeverKind = (typeof LEVER_KINDS)[number];
export const SESSION_ACTIONS = ["session-pause", "session-stop", "session-move"] as const;


// ÉCART LOCAL Guildery : `later` est annoncé dans `capabilities` (le verdict « Pas maintenant » n'est pas un `kind` de commande, LOCAL-PATCHES.md).
export type CommandKind = Command["kind"] | "later";

export type CommandError = {
  // invalid : refusé tel quel, jamais corrigé en silence ; conflict : l'état ne le permet pas ;
  // unsupported : le cœur ne sait pas (encore) le faire ; unavailable : panne passagère.
  code: "invalid" | "conflict" | "unsupported" | "unavailable";
  message: string;
  field?: string;
};

export type Receipt =
  | { ok: true; task?: string; rev: number }
  | { ok: false; error: CommandError };

export interface ConsoleGateway {
  // Lecture : ne mute rien. Lève seulement si le journal est illisible (jamais un état partiel présenté comme complet).
  snapshot(): Promise<Snapshot>;
  // Émet d'abord le snapshot courant, puis chaque changement. Retourne la fonction qui arrête l'abonnement.
  subscribe(onSnapshot: (snapshot: Snapshot) => void, options?: { signal?: AbortSignal }): () => void;
  // Une erreur métier revient en Receipt { ok: false } ; seule une panne de l'adaptateur lève.
  send(command: Command): Promise<Receipt>;
  // Le détail d'une carte, calculé à la demande ; `undefined` quand la tâche est inconnue.
  card(task: string): Promise<CardDetailView | undefined>;
  // Un artefact de preuve (`chemin` relatif au dossier de la tâche) ; `undefined` s'il n'existe pas ou n'est pas servable.
  artifact?(task: string, path: string): Promise<ArtifactFile | undefined>;
  // L'icône déclarée par l'instance (`GET /api/brand/icon`) ; `undefined` quand elle n'en déclare pas.
  brandIcon?(): Promise<ArtifactFile | undefined>;
  // La machine, échantillonnée à l'appel (`GET /api/host`).
  host?(): Promise<HostView>;
  // Les sessions récentes (50 au plus, plus récentes d'abord) et le détail d'une session ; `undefined` quand elle est inconnue.
  sessions?(): Promise<SessionView[]>;
  session?(id: string): Promise<SessionDetailView | undefined>;
  // Écart local n° 2 (LOCAL-PATCHES.md) : le fil d'une session (`GET /api/session/<id>/thread`) ; `undefined` quand elle est inconnue.
  sessionThread?(id: string): Promise<SessionThreadView | undefined>;
  // La consommation des `days` derniers jours (`GET /api/consumption?days=`, 1 à 90), les plus anciennes d'abord.
  consumption?(days: number): Promise<ConsumptionRow[]>;
  // Les Réglages en lecture (ADR 0012, fonctionnalité `settings-read`) : `GET /api/settings`, `GET /api/settings/schema` et
  // `GET /api/settings/history?limit=` (1 à 200, 50 par défaut ; `{ entries }`). Un cœur qui ne les sert pas les omet et répond 404.
  settings?(): Promise<EffectiveSettingsView>;
  settingsSchema?(): Promise<SettingsSchemaView>;
  settingsHistory?(limit: number): Promise<SettingsHistoryEntry[]>;
}

export class ContractError extends Error {
  field?: string;
  constructor(message: string, field?: string) {
    super(message);
    this.field = field;
  }
}

const MAX_DESCRIPTION = 2000;
export const MAX_TEXT = 2000;
export const MAX_COMMENTS = 50;
export const MAX_ANSWERS = 10;
export const MAX_LIST_ITEMS = 8;
export const MAX_FOLLOWUPS = 5;
const MAX_FILE = 512;
const MAX_HUNK = 10_000;
const MAX_LINE = 100_000;
export const TASK = /^[a-z0-9][a-z0-9-]{0,63}$/i;
// Un id de session : `s-<hex>` ou l'UUID d'une session détachée (ou un id d'avant la tranche 2 : `<tâche>:<profil>:<n>`).
export const SESSION_ID = /^[a-z0-9][a-z0-9_:.-]{0,127}$/i;
const ITEM = /^[a-z0-9][a-z0-9_-]{0,63}$/i;

const record = (raw: unknown): Record<string, unknown> => {
  if (typeof raw !== "object" || raw === null || Array.isArray(raw)) throw new ContractError("commande attendue : un objet");
  return raw as Record<string, unknown>;
};

const taskOf = (c: Record<string, unknown>): string => {
  if (typeof c.task !== "string" || !TASK.test(c.task)) throw new ContractError("identifiant de tâche invalide", "task");
  return c.task;
};
const itemOf = (value: unknown, field: string): string => {
  if (typeof value !== "string" || !ITEM.test(value)) throw new ContractError(`${field} : identifiant invalide`, field);
  return value;
};
const textOf = (value: unknown, field: string): string => {
  if (typeof value !== "string" || value.trim() === "") throw new ContractError(`${field} : texte vide`, field);
  if (value.trim().length > MAX_TEXT) throw new ContractError(`${field} : texte de ${MAX_TEXT} caractères au plus`, field);
  return value.trim();
};

const SESSION = /^[a-z0-9][a-z0-9_:.-]{0,127}$/i;
const MODEL = /^[a-z0-9][a-z0-9._[\]-]{0,63}$/i;
export const MAX_SESSIONS_CEILING = 32;
export const MAX_TURNS_LIMIT = 500;

const sessionOf = (value: unknown): string => {
  if (typeof value !== "string" || !SESSION.test(value)) throw new ContractError("identifiant de session invalide", "session");
  return value;
};
const placeOf = (value: unknown): "local" | "cloud" => {
  if (value !== "local" && value !== "cloud") throw new ContractError("lieu : local ou cloud", "place");
  return value;
};
const intOf = (value: unknown, field: string, min: number, max: number): number => {
  if (typeof value !== "number" || !Number.isInteger(value) || value < min || value > max) throw new ContractError(`${field} : entier entre ${min} et ${max}`, field);
  return value;
};
// `null` retire le réglage ; un entier le fixe.
const limitOf = (value: unknown, field: string, max: number): number | null => (value === null ? null : intOf(value, field, 1, max));

// Les leviers de réglage : une commande qui change une valeur, ou `undo: true` qui rétablit celle d'avant le dernier changement.
function parseLever(c: Record<string, unknown>, only: (keys: string[]) => void): Command {
  const kind = c.kind as LeverKind;
  const keys: Record<LeverKind, string[]> = {
    "sessions-ceiling": ["max"],
    "quota-strategy": ["strategy"],
    "quota-reserve": ["percent"],
    "profile-model": ["profile", "model"],
    placement: ["place"],
    "max-turns": ["profile", "max"],
    "group-ceiling": ["group", "key", "max"],
    "alert-thresholds": ["framingVersions", "deliveryMinutes", "testFailures"],
  };
  // Ce qui identifie le réglage visé : requis aussi pour annuler.
  const identity: Record<LeverKind, string[]> = { "sessions-ceiling": [], "quota-strategy": [], "quota-reserve": [], "profile-model": ["profile"], placement: [], "max-turns": ["profile"], "group-ceiling": ["group", "key"], "alert-thresholds": [] };
  only(["kind", "undo", ...keys[kind]]);
  if (c.undo !== undefined && c.undo !== true) throw new ContractError("undo : true ou absent", "undo");
  const identify = (): Record<string, string> => {
    const out: Record<string, string> = {};
    for (const field of identity[kind]) {
      if (field === "group") {
        if (c.group !== "context" && c.group !== "activity") throw new ContractError("groupe : context ou activity", "group");
        out.group = c.group;
      } else if (field === "key") {
        if (typeof c.key !== "string" || !/^[a-z0-9][a-z0-9_-]{0,63}$/i.test(c.key)) throw new ContractError("clé de groupe invalide", "key");
        out.key = c.key;
      } else out[field] = itemOf(c[field], field);
    }
    return out;
  };
  const target = identify();
  if (c.undo === true) {
    for (const field of keys[kind]) if (!identity[kind].includes(field) && c[field] !== undefined) throw new ContractError(`${field} : refusé avec undo`, field);
    return { kind, ...target, undo: true } as Command;
  }
  switch (kind) {
    case "sessions-ceiling":
      return { kind, max: limitOf(c.max, "max", MAX_SESSIONS_CEILING) };
    case "quota-strategy":
      if (c.strategy !== "none" && c.strategy !== "protect") throw new ContractError("stratégie : none ou protect", "strategy");
      return { kind, strategy: c.strategy };
    case "quota-reserve":
      return { kind, percent: intOf(c.percent, "percent", 0, 50) };
    case "profile-model": {
      if (c.model !== null && (typeof c.model !== "string" || !MODEL.test(c.model))) throw new ContractError("modèle invalide", "model");
      return { kind, profile: target.profile!, model: c.model };
    }
    case "placement":
      return { kind, place: placeOf(c.place) };
    case "max-turns":
      return { kind, profile: target.profile!, max: limitOf(c.max, "max", MAX_TURNS_LIMIT) };
    case "group-ceiling":
      return { kind, group: target.group as "context" | "activity", key: target.key!, max: limitOf(c.max, "max", MAX_SESSIONS_CEILING) };
    case "alert-thresholds": {
      const out: { framingVersions?: number; deliveryMinutes?: number; testFailures?: number } = {};
      if (c.framingVersions !== undefined) out.framingVersions = intOf(c.framingVersions, "framingVersions", 1, 20);
      if (c.deliveryMinutes !== undefined) out.deliveryMinutes = intOf(c.deliveryMinutes, "deliveryMinutes", 1, 1440);
      if (c.testFailures !== undefined) out.testFailures = intOf(c.testFailures, "testFailures", 1, 20);
      if (Object.keys(out).length === 0) throw new ContractError("au moins un seuil attendu", "framingVersions");
      return { kind, ...out };
    }
  }
}

// Valide une commande reçue de l'extérieur. Refuse, ne corrige pas : une clé inconnue est une erreur.
export function parseCommand(raw: unknown): Command {
  const c = record(raw);
  const only = (keys: string[]) => {
    for (const key of Object.keys(c)) if (!keys.includes(key)) throw new ContractError(`champ inconnu : ${key}`, key);
  };
  switch (c.kind) {
    case "verdict": {
      only(["kind", "task", "verdict", "note", "where"]);
      if (typeof c.task !== "string" || !TASK.test(c.task)) throw new ContractError("identifiant de tâche invalide", "task");
      // ÉCART LOCAL Guildery : `later` accepté (LOCAL-PATCHES.md).
      if (c.verdict !== "validate" && c.verdict !== "adjust" && c.verdict !== "reject" && c.verdict !== "later") throw new ContractError("verdict manquant ou inconnu", "verdict");
      if (c.note !== undefined && (typeof c.note !== "string" || c.note.length > MAX_DESCRIPTION)) throw new ContractError(`note : texte de ${MAX_DESCRIPTION} caractères au plus`, "note");
      // ÉCART LOCAL Guildery : `where` (local ou cloud), un Go seul (LOCAL-PATCHES.md n° 6).
      if (c.where !== undefined && ((c.where !== "local" && c.where !== "cloud") || c.verdict !== "validate")) throw new ContractError("where : local ou cloud, avec un Go", "where");
      return { kind: "verdict", task: c.task, verdict: c.verdict, ...(c.note === undefined ? {} : { note: c.note }), ...(c.where === undefined ? {} : { where: c.where }) };
    }
    case "board-mode": {
      only(["kind", "context", "mode", "default"]);
      if (typeof c.context !== "string" || c.context === "") throw new ContractError("contexte invalide", "context");
      if (c.mode !== "local" && c.mode !== "cloud" && c.mode !== "both") throw new ContractError("mode : local, cloud ou both", "mode");
      if (c.default !== undefined && c.default !== "local" && c.default !== "cloud") throw new ContractError("default : local ou cloud", "default");
      return { kind: "board-mode", context: c.context, mode: c.mode, ...(c.default === undefined ? {} : { default: c.default }) };
    }
    case "board-cards": {
      only(["kind", "context", "cards"]);
      if (typeof c.context !== "string" || c.context === "") throw new ContractError("contexte invalide", "context");
      if (c.cards !== "classic" && c.cards !== "orchestrated") throw new ContractError("cards : classic ou orchestrated", "cards");
      return { kind: "board-cards", context: c.context, cards: c.cards };
    }
    case "board-focus": {
      only(["kind", "context", "on"]);
      if (typeof c.context !== "string" || c.context === "") throw new ContractError("contexte invalide", "context");
      if (typeof c.on !== "boolean") throw new ContractError("on : true ou false", "on");
      return { kind: "board-focus", context: c.context, on: c.on };
    }
    case "problem": {
      only(["kind", "description", "context", "cardMode", "screen"]);
      if (c.cardMode !== undefined && c.cardMode !== "classic" && c.cardMode !== "orchestrated") throw new ContractError("cardMode : classic ou orchestrated", "cardMode");
      if (c.cardMode === "orchestrated" && c.context !== undefined && c.context !== "self") throw new ContractError("orchestrée : Auto-amélioration seulement", "cardMode");
      if (c.screen !== undefined && (typeof c.screen !== "string" || !/^\S{1,200}$/.test(c.screen))) throw new ContractError("screen : 200 caractères au plus, sans espace", "screen");
      if (c.screen !== undefined && c.context !== undefined && c.context !== "self") throw new ContractError("screen : Auto-amélioration seulement", "screen");
      if (c.context !== undefined && (typeof c.context !== "string" || c.context === "")) throw new ContractError("contexte invalide", "context");
      if (typeof c.description !== "string" || c.description.trim() === "") throw new ContractError("description vide", "description");
      if (c.description.trim().length > MAX_DESCRIPTION) throw new ContractError(`description trop longue (${MAX_DESCRIPTION} caractères max)`, "description");
      return { kind: "problem", description: c.description.trim(), ...(c.context === undefined ? {} : { context: c.context }), ...(c.cardMode === undefined ? {} : { cardMode: c.cardMode }), ...(c.screen === undefined ? {} : { screen: c.screen }) };
    }
    case "answer": {
      only(["kind", "task", "question", "optionId", "text"]);
      const task = taskOf(c);
      const question = itemOf(c.question, "question");
      if (c.optionId !== undefined) itemOf(c.optionId, "optionId");
      const text = c.text === undefined ? undefined : textOf(c.text, "text");
      if (c.optionId === undefined && text === undefined) throw new ContractError("une réponse demande une option ou un texte", "optionId");
      return { kind: "answer", task, question, ...(c.optionId === undefined ? {} : { optionId: c.optionId as string }), ...(text === undefined ? {} : { text }) };
    }
    case "answers": {
      only(["kind", "task", "answers"]);
      const task = taskOf(c);
      if (!Array.isArray(c.answers) || c.answers.length === 0) throw new ContractError("au moins une réponse attendue", "answers");
      if (c.answers.length > MAX_ANSWERS) throw new ContractError(`${MAX_ANSWERS} réponses au plus par lot`, "answers");
      const seen = new Set<string>();
      const answers = c.answers.map((raw, i): AnswerInput => {
        const field = (name: string) => `answers[${i}].${name}`;
        if (typeof raw !== "object" || raw === null || Array.isArray(raw)) throw new ContractError("une réponse est un objet", `answers[${i}]`);
        const x = raw as Record<string, unknown>;
        for (const key of Object.keys(x)) if (!["question", "optionId", "text"].includes(key)) throw new ContractError(`champ inconnu : ${key}`, field(key));
        const question = itemOf(x.question, field("question"));
        if (seen.has(question)) throw new ContractError(`une seule réponse par question : ${question}`, "answers");
        seen.add(question);
        if (x.optionId !== undefined) itemOf(x.optionId, field("optionId"));
        const text = x.text === undefined ? undefined : textOf(x.text, field("text"));
        if (x.optionId === undefined && text === undefined) throw new ContractError("une réponse demande une option ou un texte", field("optionId"));
        return { question, ...(x.optionId === undefined ? {} : { optionId: x.optionId as string }), ...(text === undefined ? {} : { text }) };
      });
      return { kind: "answers", task, answers };
    }
    case "close":
      only(["kind", "task"]);
      return { kind: "close", task: taskOf(c) };
    case "quota-refresh":
      only(["kind"]);
      return { kind: "quota-refresh" };
    case "relocate": {
      only(["kind", "session", "to"]);
      if (typeof c.session !== "string" || !SESSION_ID.test(c.session)) throw new ContractError("identifiant de session invalide", "session");
      if (c.to !== "local" && c.to !== "cloud") throw new ContractError("lieu invalide : local ou cloud", "to");
      return { kind: "relocate", session: c.session, to: c.to };
    }
    case "clarify": {
      only(["kind", "task", "question", "text"]);
      return { kind: "clarify", task: taskOf(c), question: itemOf(c.question, "question"), text: textOf(c.text, "text") };
    }
    case "choose-piste": {
      only(["kind", "task", "piste"]);
      return { kind: "choose-piste", task: taskOf(c), piste: itemOf(c.piste, "piste") };
    }
    case "comment": {
      only(["kind", "task", "comments"]);
      const task = taskOf(c);
      if (!Array.isArray(c.comments) || c.comments.length === 0) throw new ContractError("au moins un retour attendu", "comments");
      if (c.comments.length > MAX_COMMENTS) throw new ContractError(`${MAX_COMMENTS} retours au plus par lot`, "comments");
      const comments = c.comments.map((raw, i): DiffCommentInput => {
        const field = (name: string) => `comments[${i}].${name}`;
        const x = record(raw);
        for (const key of Object.keys(x)) if (!["file", "hunk", "line", "text"].includes(key)) throw new ContractError(`champ inconnu : ${key}`, field(key));
        if (typeof x.file !== "string" || x.file.trim() === "" || x.file.length > MAX_FILE || /[\u0000-\u001f]/.test(x.file)) throw new ContractError("fichier invalide", field("file"));
        const int = (v: unknown, max: number, name: string) => {
          if (typeof v !== "number" || !Number.isInteger(v) || v < 0 || v > max) throw new ContractError(`${name} : entier entre 0 et ${max}`, field(name));
          return v;
        };
        return { file: x.file, hunk: int(x.hunk, MAX_HUNK, "hunk"), line: int(x.line, MAX_LINE, "line"), text: textOf(x.text, field("text")) };
      });
      return { kind: "comment", task, comments };
    }
    case "message": {
      only(["kind", "task", "text"]);
      return { kind: "message", task: taskOf(c), text: textOf(c.text, "text") };
    }
    case "ask": {
      only(["kind", "task", "text"]);
      return { kind: "ask", task: taskOf(c), ...(c.text === undefined ? {} : { text: textOf(c.text, "text") }) };
    }
    case "proof-review": {
      only(["kind", "task", "key", "state", "note"]);
      if (c.state !== "ok" && c.state !== "retry") throw new ContractError("état de revue : ok ou retry", "state");
      const note = c.note === undefined ? undefined : textOf(c.note, "note");
      return { kind: "proof-review", task: taskOf(c), key: itemOf(c.key, "key"), state: c.state, ...(note === undefined ? {} : { note }) };
    }
    case "proof-comment": {
      only(["kind", "task", "key", "device", "lang", "theme", "x", "y", "text"]);
      const pick = <T extends string>(value: unknown, list: readonly T[], field: string): T => {
        if (typeof value !== "string" || !(list as readonly string[]).includes(value)) throw new ContractError(`${field} : une valeur parmi ${list.join(", ")}`, field);
        return value as T;
      };
      const pct = (value: unknown, field: string) => {
        if (typeof value !== "number" || !Number.isFinite(value) || value < 0 || value > 100) throw new ContractError(`${field} : nombre entre 0 et 100`, field);
        return value;
      };
      if ((c.x === undefined) !== (c.y === undefined)) throw new ContractError("x et y vont ensemble", c.x === undefined ? "x" : "y");
      return {
        kind: "proof-comment",
        task: taskOf(c),
        key: itemOf(c.key, "key"),
        device: pick(c.device, PROOF_DEVICES, "device"),
        lang: pick(c.lang, PROOF_LANGS, "lang"),
        theme: pick(c.theme, PROOF_THEMES, "theme"),
        ...(c.x === undefined ? {} : { x: pct(c.x, "x"), y: pct(c.y, "y") }),
        text: textOf(c.text, "text"),
      };
    }
    case "proof-regenerate": {
      only(["kind", "task", "key"]);
      return { kind: "proof-regenerate", task: taskOf(c), ...(c.key === undefined ? {} : { key: itemOf(c.key, "key") }) };
    }
    case "postmortem": {
      only(["kind", "task", "outcome", "observed", "wentWell", "toImprove", "followups"]);
      const task = taskOf(c);
      if (typeof c.outcome !== "string" || !(POSTMORTEM_OUTCOMES as readonly string[]).includes(c.outcome)) throw new ContractError(`issue : une valeur parmi ${POSTMORTEM_OUTCOMES.join(", ")}`, "outcome");
      const observed = textOf(c.observed, "observed");
      const texts = (value: unknown, field: string): string[] | undefined => {
        if (value === undefined) return undefined;
        if (!Array.isArray(value)) throw new ContractError(`${field} : une liste de textes`, field);
        if (value.length > MAX_LIST_ITEMS) throw new ContractError(`${field} : ${MAX_LIST_ITEMS} éléments au plus`, field);
        return value.map((item, i) => textOf(item, `${field}[${i}]`));
      };
      const wentWell = texts(c.wentWell, "wentWell");
      const toImprove = texts(c.toImprove, "toImprove");
      let followups: PostmortemFollowupInput[] | undefined;
      if (c.followups !== undefined) {
        if (!Array.isArray(c.followups)) throw new ContractError("followups : une liste", "followups");
        if (c.followups.length > MAX_FOLLOWUPS) throw new ContractError(`followups : ${MAX_FOLLOWUPS} suites au plus`, "followups");
        followups = c.followups.map((raw, i): PostmortemFollowupInput => {
          const field = (name: string) => `followups[${i}].${name}`;
          const x = record(raw);
          for (const key of Object.keys(x)) if (!["title", "kind"].includes(key)) throw new ContractError(`champ inconnu : ${key}`, field(key));
          if (typeof x.kind !== "string" || !(FOLLOWUP_KINDS as readonly string[]).includes(x.kind)) throw new ContractError(`kind : une valeur parmi ${FOLLOWUP_KINDS.join(", ")}`, field("kind"));
          return { title: textOf(x.title, field("title")), kind: x.kind as FollowupKind };
        });
      }
      return {
        kind: "postmortem",
        task,
        outcome: c.outcome as PostmortemOutcome,
        observed,
        ...(wentWell === undefined ? {} : { wentWell }),
        ...(toImprove === undefined ? {} : { toImprove }),
        ...(followups === undefined ? {} : { followups }),
      };
    }
    case "agents": {
      only(["kind", "state", "reason", "context"]);
      if (c.state !== "suspended" && c.state !== "active") throw new ContractError("état : suspended ou active", "state");
      const reason = c.reason === undefined ? undefined : textOf(c.reason, "reason");
      if (c.context !== undefined && (typeof c.context !== "string" || !TASK.test(c.context))) throw new ContractError("identifiant de contexte invalide", "context");
      return { kind: "agents", state: c.state, ...(reason === undefined ? {} : { reason }), ...(c.context === undefined ? {} : { context: c.context }) };
    }
    case "update":
      only(["kind"]);
      return { kind: "update" };
    case "retry":
      only(["kind", "task"]);
      return { kind: "retry", task: taskOf(c) };
    case "sessions-ceiling":
    case "quota-strategy":
    case "quota-reserve":
    case "profile-model":
    case "placement":
    case "max-turns":
    case "group-ceiling":
    case "alert-thresholds":
      return parseLever(c, only);
    case "session-pause": {
      only(["kind", "session", "paused"]);
      if (typeof c.paused !== "boolean") throw new ContractError("paused : un booléen", "paused");
      return { kind: "session-pause", session: sessionOf(c.session), paused: c.paused };
    }
    case "session-stop":
      only(["kind", "session"]);
      return { kind: "session-stop", session: sessionOf(c.session) };
    case "session-move": {
      only(["kind", "session", "place"]);
      return { kind: "session-move", session: sessionOf(c.session), place: placeOf(c.place) };
    }
    default:
      throw new ContractError(`commande inconnue : ${String(c.kind)}`, "kind");
  }
}

// Valide un snapshot reçu du cœur (côté console) : une version inconnue est refusée, pas devinée.
export function parseSnapshot(raw: unknown): Snapshot {
  const s = record(raw);
  if (s.v !== CONTRACT_VERSION) throw new ContractError(`version de contrat inconnue : ${String(s.v)} (attendu ${CONTRACT_VERSION})`, "v");
  for (const key of ["rev", "at", "contexts", "steps", "cards", "versions", "incidents", "capabilities", "unavailable"]) {
    if (!(key in s)) throw new ContractError(`snapshot incomplet : ${key} manquant`, key);
  }
  if (!Array.isArray(s.cards) || !Array.isArray(s.steps)) throw new ContractError("snapshot invalide : cards et steps attendus", "cards");
  return s as unknown as Snapshot;
}
