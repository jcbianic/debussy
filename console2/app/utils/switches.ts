import type { BudgetMode, LineName, PaceName, PaceView, PoolView, ReleaseCommand, SwitchesView, SwitchName } from "../../contract-guildery/releases";

// Les interrupteurs de la v1 (Réglages › Interrupteurs), leurs libellés et ce qui demande une confirmation : la page de la v1 (bridge/console/app.js
// togglePause, toggleBuild, toggleVerify, toggleDiscord) confirme avant de couper la pause, l'orchestre et les Répétitions, pas Discord.
export type SwitchMeta = { label: string; on: string; off: string; cut: string; resume: string; confirm?: string };
export const SWITCHES: Record<SwitchName, SwitchMeta> = {
  pause: { label: "Pause de la Guildery", on: "En marche : les sessions démarrent.", off: "En pause : rien de nouveau ne démarre, les sessions en cours continuent.", cut: "Mettre en pause", resume: "Reprendre",
    confirm: "Mettre la Guildery en pause ? Rien de nouveau ne démarre (les sessions en cours continuent)." },
  build: { label: "Orchestre", on: "En marche : les concerts démarrent.", off: "À l'arrêt : aucun concert ne démarre, les conversations continuent.", cut: "Arrêter l'orchestre", resume: "Relancer l'orchestre",
    confirm: "Arrêter l'orchestre ? Aucun concert ne démarre (les sessions en cours finissent) ; les conversations continuent." },
  verify: { label: "Répétitions", on: "En marche : la file de vérification avance.", off: "À l'arrêt : le run en cours finit, les demandes attendent dans la file.", cut: "Arrêter les Répétitions", resume: "Relancer les Répétitions",
    confirm: "Arrêter les Répétitions ? Le run en cours finit, les demandes attendent dans la file." },
  discord: { label: "Discord", on: "Allumé : la Guildery écrit sur Discord.", off: "Éteint : les réponses restent dans la console.", cut: "Éteindre Discord", resume: "Rallumer Discord" },
};
export const SWITCH_ORDER: SwitchName[] = ["pause", "build", "verify", "discord"];

// Ce qui est à l'arrêt pour de bon (la page de la v1, halt()) : la pause du Directeur, ou l'arrêt dur du quota hebdomadaire ; « Reprendre » lève les deux.
export function haltOf(view: Pick<SwitchesView, "switches" | "hardstop">): { label: string; text?: string; since?: string } | null {
  const pause = view.switches.find((s) => s.name === "pause");
  if (pause && !pause.enabled) return { label: "En pause", text: pause.text, since: pause.since };
  if (view.hardstop.on) return { label: "Arrêt de quota", text: view.hardstop.text, since: view.hardstop.since };
  return null;
}

// L'orchestre à l'arrêt (operating/NO_BUILD) : rien ne démarre sur les boards tant qu'il l'est, alors que le header ne montre que le rythme. Les boards le disent et le relancent.
export function buildHalt(view: Pick<SwitchesView, "switches"> | null | undefined): { text?: string; since?: string } | null {
  const b = view?.switches.find((s) => s.name === "build");
  return b && !b.enabled ? { text: b.text, since: b.since } : null;
}

// La commande d'un interrupteur : `enabled` dit l'état voulu. « Reprendre » (pause) reste offert tant que l'arrêt dur dure.
export const switchCommand = (name: SwitchName, enabled: boolean): ReleaseCommand => ({ kind: "switch-set", name, enabled });

// Le sélecteur du header (proposition 2026-11-02-d1) : Pause · Lecture · Avance rapide, un geste sur PAUSE et operating/budget.json (`pace-set`).
// Pause et Avance rapide se confirment (Avance rapide peut vider le quota de la semaine) ; Lecture part tout de suite.
export type PaceMeta = { label: string; icon: string; hint: string; done: string; confirm?: string };
export const PACES: Record<PaceName, PaceMeta> = {
  pause: { label: "Pause", icon: "i-lucide-pause", hint: "Pause : rien de nouveau ne démarre, les sessions en cours continuent.", done: "La Guildery est en pause.",
    confirm: "Mettre la Guildery en pause ? Rien de nouveau ne démarre (les sessions en cours continuent)." },
  play: { label: "Lecture", icon: "i-lucide-play", hint: "Lecture : en marche, semaine et fenêtre de 5 h au rythme normal.", done: "En marche, au rythme normal." },
  ff: { label: "Avance rapide", icon: "i-lucide-fast-forward", hint: "Avance rapide : en marche, semaine et fenêtre de 5 h en « Tout consommer » (arrêt à 99 %).", done: "Avance rapide : on consomme le quota.",
    confirm: "Avance rapide ? Semaine et fenêtre de 5 h en « Tout consommer » jusqu'à leur échéance : le quota de la semaine peut être vidé (arrêt à 99 %)." },
};
export const PACE_ORDER: PaceName[] = ["pause", "play", "ff"];
export const PACE_CUSTOM = "Consigne de budget sur mesure (Réglages › Interrupteurs) : choisis un rythme pour la remplacer.";
export const paceCommand = (pace: PaceName): ReleaseCommand => ({ kind: "pace-set", pace });
// Un clic sur un segment : « ask » ouvre la confirmation (Pause, Avance rapide), « send » part tout de suite (Lecture) ; le segment en vigueur
// et un clic pendant un envoi ne font rien (le sélecteur est alors grisé, data-busy).
export function pacePick(p: PaceName, now: PaceView, sending: boolean): "ask" | "send" | null {
  if (sending || p === now) return null;
  return PACES[p].confirm ? "ask" : "send";
}
// Ce que dit le segment en vigueur : l'arrêt de quota se nomme, l'avance rapide donne ses échéances.
export function paceTitle(p: PaceName, view: Pick<SwitchesView, "switches" | "hardstop" | "budget"> & { pace?: PaceView }, when: (iso: string) => string): string {
  const h = haltOf(view);
  if (p === "pause" && view.pace === "pause" && h) return `${h.label}${h.text ? ` (${h.text})` : ""}`;
  if (p === "ff" && view.pace === "ff") {
    const u = [["semaine", view.budget?.week?.until], ["fenêtre de 5 h", view.budget?.fiveHour?.until]].filter(([, x]) => x).map(([k, x]) => `${k} jusqu'à ${when(x!)}`);
    return `Avance rapide${u.length ? ` : ${u.join(", ")}` : ""}`;
  }
  return PACES[p].hint;
}

// Les lignes de production (`SwitchesView.lines`, le nom vient de la passerelle) : le même interrupteur, l'arrêt se confirme. `improve` a ses mots ; une release (`release:<version>`) a les siens.
export const LINES: Record<"improve", Omit<SwitchMeta, "label">> = {
  improve: { on: "En marche : les améliorations démarrent et atterrissent.", off: "À l'arrêt : aucune amélioration ne démarre ni n'atterrit, les sessions en cours finissent.",
    cut: "Arrêter l'auto-amélioration", resume: "Relancer l'auto-amélioration",
    confirm: "Arrêter l'auto-amélioration ? Aucune amélioration ne démarre ni n'atterrit, les sessions en cours finissent." },
};
export const RELEASE_LINE_META: Omit<SwitchMeta, "label"> = {
  on: "En marche : ses sessions démarrent, ses étapes avancent.", off: "En pause : aucune session de cette release ne démarre, ses étapes et sa livraison attendent ; ses conversations continuent.",
  cut: "Mettre en pause", resume: "Relancer",
  confirm: "Mettre cette release en pause ? Aucune session ne démarre, ses étapes et sa livraison attendent (les sessions en cours finissent) ; ses conversations continuent.",
};
export const lineMeta = (line: LineName): Omit<SwitchMeta, "label"> => (line === "improve" ? LINES.improve : RELEASE_LINE_META);
export const lineCommand = (line: LineName, enabled: boolean): ReleaseCommand => ({ kind: "line-set", line, enabled });

// ── la consigne de budget (formulaire) ──
export const BUDGET_LEVELS = [{ key: "week", label: "Semaine" }, { key: "fiveHour", label: "Fenêtre de 5 h" }] as const;
export const BUDGET_CHOICES: Record<"week" | "fiveHour", { mode: BudgetMode; title: string; text: string }[]> = {
  week: [
    { mode: "burn", title: "Tout consommer", text: "Plus de rythme hebdo, arrêt à 99 %." },
    { mode: "normal", title: "Rythme normal", text: "Les règles de guildery.conf : 1/7 par jour, arrêt à 95 %." },
    { mode: "frugal", title: "Économe", text: "Plus de drive : la Guildery répond seulement. Plafond hebdo facultatif." },
  ],
  fiveHour: [
    { mode: "burn", title: "Tout consommer", text: "Drive à chaque tick : on lance jusqu'à 90 % de la fenêtre. Le rythme hebdo reste, sauf si la semaine brûle aussi." },
    { mode: "normal", title: "Règles normales", text: "On lance jusqu'à 90 % de la fenêtre, à toute heure." },
    { mode: "frugal", title: "Garder la fenêtre", text: "Plus de lancement passé un plafond de la fenêtre, à toute heure (40 % par défaut)." },
  ],
};
export type BudgetForm = { week: { mode: BudgetMode; until: string; cap: string }; fiveHour: { mode: BudgetMode; until: string; cap: string }; maxWorkers: string; note: string };

// « AAAA-MM-JJTHH:MM » à Paris -> ISO UTC (la même conversion que parisToIso de la v1).
export function parisToIso(local: string): string {
  const guess = new Date(`${local}:00Z`);
  const off = new Date(guess.toLocaleString("en-US", { timeZone: "Europe/Paris" })).getTime() - new Date(guess.toLocaleString("en-US", { timeZone: "UTC" })).getTime();
  return new Date(guess.getTime() - off).toISOString();
}
// ISO -> « AAAA-MM-JJTHH:MM » à Paris, pour un champ datetime-local.
export const isoToParis = (iso: string): string =>
  new Intl.DateTimeFormat("sv-SE", { timeZone: "Europe/Paris", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" }).format(new Date(iso)).replace(" ", "T");

// Le formulaire -> la commande ; une erreur dite en français quand une échéance manque (la v1 : « Choisis une échéance pour … »).
export function budgetCommand(f: BudgetForm): { command: ReleaseCommand } | { error: string } {
  const out: Record<string, unknown> = { kind: "budget-set" };
  let burn = false;
  for (const { key, label } of BUDGET_LEVELS) {
    const lv = f[key];
    if (lv.mode === "normal") continue;
    if (!lv.until) return { error: `Choisis une échéance pour « ${label} ».` };
    const cap = lv.mode === "frugal" && /^\d+$/.test(lv.cap.trim()) ? Math.max(1, Math.min(99, Number(lv.cap.trim()))) : undefined;
    out[key] = { mode: lv.mode, until: parisToIso(lv.until), ...cap !== undefined ? { capPct: cap } : {} };
    burn ||= lv.mode === "burn";
  }
  if (burn && /^\d+$/.test(f.maxWorkers.trim())) out.maxWorkers = Math.max(1, Math.min(24, Number(f.maxWorkers.trim())));
  if (f.note.trim()) out.note = f.note.trim();
  return { command: out as ReleaseCommand };
}

// Le formulaire au départ : ce qui est en vigueur (un niveau expiré compte pour normal), sinon l'échéance par défaut du niveau.
export function budgetForm(view: SwitchesView["budget"], defaults: { week: string; fiveHour: string }): BudgetForm {
  const level = (key: "week" | "fiveHour") => {
    const lv = view?.[key];
    return lv && lv.active && lv.until ? { mode: lv.mode, until: isoToParis(lv.until), cap: lv.capPct ? String(lv.capPct) : "" } : { mode: "normal" as BudgetMode, until: defaults[key], cap: "" };
  };
  return { week: level("week"), fiveHour: level("fiveHour"), maxWorkers: view?.maxWorkers ? String(view.maxWorkers) : "", note: view?.note ?? "" };
}

// Les places d'auto-amélioration (`SwitchesView.pool`, IMPROVE_MAX) : un pas de +1 ou -1, borné comme la passerelle (0 à pool - 1) ; null : le pas n'a pas lieu.
export const poolStep = (pool: Pick<PoolView, "max" | "improve">, delta: 1 | -1): number | null => {
  const next = pool.improve + delta;
  return next < 0 || next > pool.max - 1 ? null : next;
};
export const poolCommand = (improve: number): ReleaseCommand => ({ kind: "pool-set", improve });
// La jauge des places d'auto-amélioration : un segment par place (`improve`), pris tant que `running` le couvre, libre sinon ; les Go en attente (`queued`) se disent à part, pas en segments en plus.
export type PoolSegment = "taken" | "free";
export const poolGauge = (pool: Pick<PoolView, "improve" | "running" | "queued" | "full">): { segments: PoolSegment[]; queued: number; full: boolean } => ({
  segments: Array.from({ length: Math.max(0, pool.improve) }, (_, i): PoolSegment => (i < pool.running ? "taken" : "free")),
  queued: pool.queued,
  full: pool.full,
});
