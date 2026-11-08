// Extension Guildery au contrat de la passerelle : les interrupteurs, la machine et le budget (Debussy n'a pas ces notions). Ce fichier n'est PAS vendu :
// il appartient à Guildery, à côté de `contract/` (vendu, debussy@791c1b0, intouchable). Il suit les mêmes règles : des types plats, des optionnels pour
// ce que Guildery ne sait pas dire (jamais simulé). Implémenté par console2/gateway/guildery_gateway/{switches,switch_commands,services_commands,extension_commands}.py.
//
// Lecture : GET /api/switches (`SwitchesView`). Écriture : voir `ExtensionCommand` ; `SwitchesView.commands` nomme les `kind` que la passerelle sert.

import { ContractError } from "../contract/contract.ts";

export type ExtensionCommand =
  | { kind: "switch-set"; name: SwitchName; enabled: boolean }                                 // = /api/pause|build : enabled = la chose marche (false : pause posée, orchestre coupé...)
  | { kind: "line-set"; line: LineName; enabled: boolean }                                     // = /api/improve (improve : l'auto-amélioration) ; enabled = elle tourne (false : arrêtée)
  | { kind: "wake" }                                                                          // = /api/wake : le governor cherche du travail maintenant
  | { kind: "quota-reread" }                                                                 // = /api/quota/refresh : relire le quota sans attendre le cache (autre kind que le `quota-refresh` du contrat vendu, que la passerelle ne sert pas)
  | { kind: "budget-set"; week?: BudgetLevelSet; fiveHour?: BudgetLevelSet; maxWorkers?: number; note?: string } // = /api/budget : un niveau absent est « normal » ; tout normal efface la consigne
  | { kind: "pace-set"; pace: PaceName }                                                       // le sélecteur du header (proposition 2026-11-02-d1) : pause = PAUSE ; play = ni PAUSE ni consigne ; ff = ni PAUSE, semaine et fenêtre en burn
  | { kind: "pool-set"; improve: number }                                                    // les places d'auto-amélioration (IMPROVE_MAX, operating/workers.json) : un entier de 0 à pool - 1
  | { kind: "services-restart"; units: ServiceUnit[]; build?: true };                                  // redémarrer la console v2 et/ou la passerelle : un sous-ensemble sans doublon de SERVICE_UNITS (le tick se réveille par `wake`)
// Les kinds du courrier (ask-answer, ask-brief, mail-send) sont dans mail.ts : la passerelle ne les sert plus.
export const SERVICE_UNITS = ["console2", "gateway"] as const;
export type ServiceUnit = (typeof SERVICE_UNITS)[number];
export const SWITCH_NAMES = ["pause", "build", "vpn"] as const;
export type SwitchName = (typeof SWITCH_NAMES)[number];
export type LineName = "improve";   // improve : l'auto-amélioration
export const PACE_NAMES = ["pause", "play", "ff"] as const;
export type PaceName = (typeof PACE_NAMES)[number];
export type PaceView = PaceName | "custom";   // custom : une consigne sur mesure (un niveau économe, un seul niveau qui brûle), aucun des trois
export const BUDGET_MODES = ["burn", "frugal", "normal"] as const;
export type BudgetMode = (typeof BUDGET_MODES)[number];
export type BudgetLevelSet = { mode: BudgetMode; until?: string; capPct?: number };   // until : date ISO, dans le futur, 8 jours au plus (refus de la v1 sinon)
export type ExtensionCommandKind = ExtensionCommand["kind"];
export const EXTENSION_COMMAND_KINDS: readonly ExtensionCommandKind[] = ["switch-set", "line-set", "wake", "quota-reread", "budget-set", "pace-set", "pool-set", "services-restart"];
export const isExtensionCommandKind = (kind: unknown): kind is ExtensionCommandKind => typeof kind === "string" && (EXTENSION_COMMAND_KINDS as readonly string[]).includes(kind);

export const BUDGET_NOTE_MAX = 1000;                    // clean(note, 1000) de la v1

// Valide une commande de l'extension reçue de l'extérieur. Refuse, ne corrige pas (comme parseCommand) : une clé inconnue est une erreur.
export function parseExtensionCommand(raw: unknown): ExtensionCommand {
  if (typeof raw !== "object" || raw === null || Array.isArray(raw)) throw new ContractError("commande attendue : un objet");
  const c = raw as Record<string, unknown>;
  if (!isExtensionCommandKind(c.kind)) throw new ContractError("commande inconnue", "kind");
  const kind = c.kind;
  const only = (keys: string[]) => { for (const key of Object.keys(c)) if (!["kind", ...keys].includes(key)) throw new ContractError(`champ inconnu : ${key}`, key); };
  const text = (field: string, max: number, required = false): string | undefined => {
    const v = c[field];
    if (v === undefined) { if (required) throw new ContractError(`${field} manquant`, field); return undefined; }
    if (typeof v !== "string" || (required && v.trim() === "")) throw new ContractError(`${field} : texte${required ? " non vide" : ""} attendu`, field);
    if (v.length > max) throw new ContractError(`${field} : ${max} caractères au plus`, field);
    return v;
  };
  switch (kind) {
    case "switch-set": {
      only(["name", "enabled"]);
      if (!(SWITCH_NAMES as readonly unknown[]).includes(c.name)) throw new ContractError("name : pause, build ou vpn", "name");
      if (typeof c.enabled !== "boolean") throw new ContractError("enabled : true ou false", "enabled");
      return { kind, name: c.name as SwitchName, enabled: c.enabled };
    }
    case "line-set": {
      only(["line", "enabled"]);
      if (c.line !== "improve") throw new ContractError("line : improve", "line");
      if (typeof c.enabled !== "boolean") throw new ContractError("enabled : true ou false", "enabled");
      return { kind, line: c.line as LineName, enabled: c.enabled };
    }
    case "wake": case "quota-reread": {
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
  lines: LineView[];       // les lignes de production, chacune arrêtée et relancée par line-set (operating/NO_IMPROVE pour l'auto-amélioration)
  budget?: BudgetView;
  pool?: PoolView;                   // le pool en vigueur et sa part d'auto-amélioration (pool-set) ; absent d'une passerelle qui ne le sert pas
  pace?: PaceView;                   // le sélecteur du header (pace-set), lu des mêmes fichiers ; absent d'une passerelle qui ne le sert pas
  commands?: ExtensionCommandKind[];   // ceux de ces kinds que la passerelle sert
};
