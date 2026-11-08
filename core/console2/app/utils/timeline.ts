// Le Journal d'une carte orchestrée : la chronologie servie par la passerelle (`timeline`, durées en secondes) mise en phrases,
// en barres à trois temps et en blocs de phases. Fonctions pures, aucune horloge lue : tout vient de la chronologie reçue.
// Trois temps : travail (plein), attente du Directeur (hachuré), système (pointillé) ; ils font toujours le total.
import type { TimelineAgentView, TimelineAttemptView, TimelineCheckView, TimelinePhaseView, TimelineSignalKind, TimelineSignalView, TimelineView, TimelineWaitView } from "@contract";
import { clock, fmtCost } from "./format.ts";

export type TimeKind = "work" | "wait" | "system";
export type TimeSplit = Record<TimeKind, number>;

const pad = (n: number) => String(n).padStart(2, "0");
const finite = (n: number | undefined): n is number => typeof n === "number" && Number.isFinite(n) && n > 0;

// 1 → « 1 ligne », 7 → « 7 lignes » (le français met le singulier à 1).
export const fmtLines = (n: number): string => `${n} ${n === 1 ? "ligne" : "lignes"}`;

// 8 → « 8 s », 155 → « 2 min 35 s », 2940 → « 49 min », 4320 → « 1 h 12 », 11880 → « 3 h 18 ».
export function fmtSec(sec: number | undefined): string {
  if (typeof sec !== "number" || !Number.isFinite(sec) || sec < 0) return "";
  const s = Math.round(sec);
  if (s < 60) return `${s} s`;
  if (s < 600) { const r = s % 60; return r ? `${Math.floor(s / 60)} min ${pad(r)} s` : `${s / 60} min`; }
  const min = Math.round(s / 60);
  if (min < 60) return `${min} min`;
  if (min < 1440) return `${Math.floor(min / 60)} h ${pad(min % 60)}`;
  return `${Math.floor(min / 1440)} j ${Math.floor((min % 1440) / 60)} h`;
}
// Pour une ligne dense : « 3 min 02 s » devient « 3 min 02 ».
const fmtShort = (sec: number | undefined) => fmtSec(sec).replace(/( min \d\d) s$/, "$1");

// Pourcentages entiers du travail, de l'attente et du système : ils font 100 (plus fort reste), 0 partout quand il n'y a rien à répartir.
export function barSplit(work: number, wait: number, system: number): TimeSplit {
  const v = [work, wait, system].map((n) => (finite(n) ? n : 0));
  const total = v[0]! + v[1]! + v[2]!;
  if (total <= 0) return { work: 0, wait: 0, system: 0 };
  const raw = v.map((n) => (n * 100) / total);
  const out = raw.map(Math.floor);
  let rest = 100 - out.reduce((a, n) => a + n, 0);
  for (const i of raw.map((r, i) => i).sort((a, b) => (raw[b]! - Math.floor(raw[b]!)) - (raw[a]! - Math.floor(raw[a]!)) || a - b)) {
    if (rest <= 0) break;
    if (v[i]! > 0) { out[i]!++; rest--; }
  }
  return { work: out[0]!, wait: out[1]!, system: out[2]! };
}

// Largeur du bloc d'une phase (en % de la plus longue) : la frise se lit en durée ; jamais sous 2 % pour rester visible.
export const phaseWidth = (sec: number, maxSec: number): number => (finite(sec) && finite(maxSec) ? Math.min(100, Math.max(2, Math.round((sec * 100) / maxSec))) : 0);

export type SummaryPart = { text: string; bold?: boolean };
export const summaryText = (parts: SummaryPart[]) => parts.map((p) => p.text).join("");

export type SummaryContext = { delivered: boolean; blocked?: string };

// La phrase de tête : où en est la carte, puis où est passé le temps.
export function summaryOf(t: TimelineView, ctx: SummaryContext): SummaryPart[] {
  const cost = finite(t.costUsd) ? fmtCost(t.costUsd) : "";
  const out: SummaryPart[] = [];
  if (ctx.blocked) {
    out.push({ text: "Bloquée après " }, { text: fmtSec(t.totalSec), bold: true });
    if (cost) out.push({ text: ", " }, { text: cost, bold: true });
    out.push({ text: ` : ${ctx.blocked}.` });
    return out;
  }
  out.push({ text: t.live ? "En cours depuis " : ctx.delivered ? "Livrée en " : "Arrêtée après " }, { text: fmtSec(t.totalSec), bold: true });
  if (cost) out.push({ text: ", " }, { text: cost, bold: true });
  out.push({ text: "." });
  if (t.live) {
    const open = t.phases.flatMap((p) => p.waits).find((w) => w.open);
    if (open) out.push({ text: " Elle t'attend depuis " }, { text: fmtSec(open.seconds), bold: true }, { text: "." });
    return out;
  }
  const pct = barSplit(t.workSec, t.waitSec, t.systemSec);
  const bits: SummaryPart[][] = [];
  if (t.waitSec > 0) bits.push([{ text: "attendu ta réponse " }, { text: fmtSec(t.waitSec), bold: true }, { text: ` (${pct.wait} %)` }]);
  if (t.workSec > 0) bits.push([{ text: "travaillé " }, { text: fmtSec(t.workSec), bold: true }, { text: ` (${pct.work} %)` }]);
  if (t.systemSec > 0) bits.push([{ text: "attendu le système " }, { text: fmtSec(t.systemSec), bold: true }, { text: ` (${pct.system} %)` }]);
  if (!bits.length) return out;
  out.push({ text: " Elle a " });
  bits.forEach((b, i) => out.push(...(i > 0 ? [{ text: i === bits.length - 1 ? " et " : ", " }] : []), ...b));
  out.push({ text: "." });
  return out;
}

export type FrictionChip = { kind: TimelineSignalKind; text: string; tone: "bad" | "warn" | "plain"; icon: string };
const s = (n: number, one: string, many: string) => `${n} ${n > 1 ? many : one}`;
const CHIP: Record<TimelineSignalKind, { tone: FrictionChip["tone"]; icon: string; text: (n: number, heldSec: number) => string }> = {
  refused: { tone: "bad", icon: "i-lucide-circle-x", text: (n) => s(n, "livraison refusée", "livraisons refusées") },
  held: { tone: "warn", icon: "i-lucide-hourglass", text: (n, h) => `${s(n, "pool plein", "pools pleins")}${h > 0 ? ` · ${fmtSec(h)}` : ""}` },
  resume: { tone: "plain", icon: "i-lucide-rotate-cw", text: (n) => s(n, "reprise de session", "reprises de session") },
  long_wait: { tone: "warn", icon: "i-lucide-clock", text: (n) => (n > 1 ? `${n} attentes du Directeur > 20 min` : "Attente du Directeur > 20 min") },
  free_text: { tone: "warn", icon: "i-lucide-message-square", text: (n) => s(n, "message hors verdict", "messages hors verdict") },
};
export const frictionChips = (t: TimelineView): FrictionChip[] =>
  t.friction.filter((f) => f.count > 0 && CHIP[f.kind]).map((f) => ({ kind: f.kind, tone: CHIP[f.kind].tone, icon: CHIP[f.kind].icon, text: CHIP[f.kind].text(f.count, t.heldSec) }));

export type TimelineRow = {
  key: string; at: string; time: string; icon: string; text: string; small?: string;
  chip?: { text: string; kind: TimeKind }; cost?: string;
  tone: TimeKind | "plain"; fric: boolean; refusal: boolean; conv?: boolean;
};

const LONG_WAIT_S = 20 * 60;
const WAIT_TEXT: Record<TimelineWaitView["kind"], string> = { frame: "Attente du Directeur : le Go du cadrage", ask: "Attente du Directeur : une réponse" };

const waitRow = (w: TimelineWaitView, i: number): TimelineRow => ({
  key: `w${i}`, at: w.start, time: clock(w.start), icon: "i-lucide-hourglass", text: w.open ? `${WAIT_TEXT[w.kind]} (en cours)` : WAIT_TEXT[w.kind],
  chip: { text: fmtSec(w.seconds), kind: "wait" }, tone: "wait", fric: w.seconds > LONG_WAIT_S, refusal: false,
});
const landRow = (a: TimelineAttemptView, i: number): TimelineRow => {
  const head = a.outcome === "ok" ? "Livré sur main" : a.outcome === "held" ? "Livraison retenue" : "Livraison refusée";
  const small = [a.outcome === "ok" ? "" : `code ${a.code}`, a.detail].filter(Boolean).join(" · ");
  return {
    key: `l${i}`, at: a.at, time: clock(a.at), icon: a.outcome === "ok" ? "i-lucide-git-merge" : "i-lucide-circle-x",
    text: a.reason && a.outcome !== "ok" ? `${head} : ${a.reason}` : head, ...(small ? { small } : {}),
    ...(finite(a.testsSec) ? { chip: { text: fmtSec(a.testsSec), kind: "work" as const } } : {}),
    tone: a.outcome === "ok" ? "work" : "plain", fric: a.outcome !== "ok", refusal: a.outcome === "refused",
  };
};
const checkRow = (c: TimelineCheckView, i: number): TimelineRow => ({
  key: `c${i}`, at: c.at, time: clock(c.at), icon: c.ok === false ? "i-lucide-circle-x" : "i-lucide-circle-check", text: c.label,
  ...(finite(c.durationSec) ? { chip: { text: fmtSec(c.durationSec), kind: "work" as const } } : {}), tone: "work", fric: false, refusal: c.ok === false,
});
const agentRow = (a: TimelineAgentView, i: number, fallbackAt: string): TimelineRow => ({
  key: `a${i}`, at: a.start ?? fallbackAt, time: clock(a.start ?? fallbackAt), icon: "i-lucide-bot", text: a.label && a.label !== a.type ? `${a.type} · ${a.label}` : a.type,
  ...(finite(a.durationSec) ? { chip: { text: fmtSec(a.durationSec), kind: "work" as const } } : {}), ...(finite(a.costUsd) ? { cost: fmtCost(a.costUsd) } : {}),
  tone: "work", fric: false, refusal: false,
});
// Les refus et les attentes longues sont déjà dits par les essais et les attentes : leurs signaux ne les redisent pas.
const signalRow = (g: TimelineSignalView, i: number): TimelineRow | null => {
  if (g.kind === "refused" || g.kind === "long_wait") return null;
  const base = { key: `s${i}`, at: g.at, time: clock(g.at), fric: true, refusal: false };
  if (g.kind === "resume") return { ...base, icon: "i-lucide-rotate-cw", text: `Reprise de session : ${g.label}`, tone: "work", fric: false };
  if (g.kind === "held") return { ...base, icon: "i-lucide-hourglass", text: g.label && g.label !== "pool plein" ? `Pool plein : ${g.label}` : "Pool plein", ...(finite(g.seconds) ? { chip: { text: fmtSec(g.seconds), kind: "system" as const } } : {}), tone: "system" };
  return { ...base, icon: "i-lucide-message-square", text: `« ${g.label} »`, small: "message libre, pas un verdict", tone: "plain", conv: true };
};

function rowsOf(p: TimelinePhaseView): TimelineRow[] {
  const hasLands = p.lands.length > 0;
  const rows: TimelineRow[] = [
    ...p.waits.map(waitRow), ...p.lands.map(landRow), ...p.checks.map(checkRow), ...p.agents.map((a, i) => agentRow(a, i, p.start)),
    ...p.signals.filter((g) => !(g.kind === "refused" && hasLands)).map((g, i) => (g.kind === "refused" ? { key: `s${i}`, at: g.at, time: clock(g.at), icon: "i-lucide-circle-x", text: `Livraison refusée : ${g.label}`, tone: "plain" as const, fric: true, refusal: true } : signalRow(g, i))).filter((r): r is TimelineRow => r !== null),
  ];
  return rows.map((r, i) => [r, i] as const).sort((a, b) => Date.parse(a[0].at) - Date.parse(b[0].at) || a[1] - b[1]).map(([r]) => r);
}

// La ligne d'une phase repliée : ses agents regroupés par type (« implementer ×7 : 41 min 10 (≈ 2,86 $) »), sinon ses vérifications.
function compactOf(p: TimelinePhaseView): string {
  const groups = new Map<string, { n: number; sec: number; cost: number; hasCost: boolean }>();
  for (const a of p.agents) {
    const g = groups.get(a.type) ?? { n: 0, sec: 0, cost: 0, hasCost: false };
    g.n++; g.sec += finite(a.durationSec) ? a.durationSec : 0;
    if (finite(a.costUsd)) { g.cost += a.costUsd; g.hasCost = true; }
    groups.set(a.type, g);
  }
  const parts = [...groups].map(([type, g]) => {
    const dur = g.sec > 0 ? fmtShort(g.sec) : "";
    const head = g.n > 1 ? `${type} ×${g.n}${dur ? ` : ${dur}` : ""}` : `${type}${dur ? ` ${dur}` : ""}`;
    return g.hasCost ? `${head} (≈ ${fmtCost(g.cost)})` : head;
  });
  if (p.checks.length) parts.push(s(p.checks.length, "vérification", "vérifications"));
  return parts.join(" · ");
}

const TINT: Record<string, string> = { cadrage: "framing", conception: "framing", plan: "go-sent", "implémentation": "building", revue: "review", preuves: "validation", validation: "awaiting-verdict", livraison: "delivering", atterrissage: "delivering" };
const cap = (x: string) => x.charAt(0).toUpperCase() + x.slice(1);

export type PhaseModel = {
  key: string; label: string; tint: string; duration: string; window: string; cost?: string; width: number; split: TimeSplit;
  secs: TimeSplit; compact: string; rows: TimelineRow[]; fric: boolean; open: boolean;
};
export type TimelineModel = {
  summary: SummaryPart[]; split: TimeSplit; secs: TimeSplit; chips: FrictionChip[]; phases: PhaseModel[];
  waitSub: string; systemSub: string; cost?: string; total: string;
};

const window = (p: TimelinePhaseView) => `${clock(p.start)} → ${clock(p.end)}`;

export function timelineModel(t: TimelineView | undefined, ctx: SummaryContext): TimelineModel | null {
  if (!t) return null;
  const longest = Math.max(0, ...t.phases.map((p) => p.durationSec));
  const waits = t.phases.flatMap((p) => p.waits);
  const longestWait = Math.max(0, ...waits.map((w) => w.seconds));
  return {
    summary: summaryOf(t, ctx), split: barSplit(t.workSec, t.waitSec, t.systemSec), secs: { work: t.workSec, wait: t.waitSec, system: t.systemSec },
    chips: frictionChips(t), total: fmtSec(t.totalSec), ...(finite(t.costUsd) ? { cost: fmtCost(t.costUsd) } : {}),
    waitSub: waits.length ? `${s(waits.length, "attente", "attentes")}, la plus longue ${fmtShort(longestWait)}` : "",
    systemSub: t.heldSec > 0 ? `pool plein ${fmtSec(t.heldSec)}` : "",
    phases: t.phases.map((p, i): PhaseModel => {
      const fric = p.signals.some((g) => g.kind !== "resume") || p.lands.some((a) => a.outcome !== "ok") || p.waits.some((w) => w.seconds > LONG_WAIT_S);
      return {
        key: `${i}-${p.label}`, label: cap(p.label), tint: p.label in TINT ? `var(--st-${TINT[p.label]})` : "var(--sk-sunk)", duration: fmtSec(p.durationSec), window: window(p),
        ...(finite(p.costUsd) ? { cost: fmtCost(p.costUsd) } : {}), width: phaseWidth(p.durationSec, longest), split: barSplit(p.workSec, p.waitSec, p.systemSec),
        secs: { work: p.workSec, wait: p.waitSec, system: p.systemSec }, compact: compactOf(p), rows: rowsOf(p), fric, open: fric,
      };
    }),
  };
}
