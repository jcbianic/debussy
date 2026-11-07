// PROTOTYPE JETABLE (carte 2026-11-03-d3, étape 1) : le Journal retravaillé d'une carte, en 3 variantes switchables par ?variant=A|B|C.
// Question : quelle forme pour une chronologie unique (étapes, verdicts, Go, renvois, sessions) où chaque action du Director porte sa note citée ?
// Cette fusion se fait ici, côté client, à partir de ce que le détail sert déjà (journal + fil) : elle reviendra à la passerelle à l'étape 2.
// Pas de tests, pas de cas limites au-delà de ce qui fait tourner la carte réelle 2026-11-02-d1. À NE PAS LANDER.
import type { CardDetail, StepId } from "~/data/types";

export type Actor = "director" | "agent" | "engine" | "session";
export type ProtoEvent = {
  id: string; atMs: number; step: StepId; actor: Actor; who: string;
  action: string;          // ce qui s'est passé, en quelques mots
  note?: string;           // la note du Director (ou l'extrait d'une réponse d'agent), citée
  tone?: "go" | "refuse" | "reframe" | "message" | "idea" | "fail" | "neutral";
};
export type Day = { key: string; label: string; events: ProtoEvent[] };

const MIN = 60_000;
const WHO: Record<string, [Actor, string]> = { humain: ["director", "Toi"], moteur: ["engine", "Moteur"], cadreur: ["agent", "Cadreur"], improve: ["session", "Session improve"] };

// Une décision tapée dans la console : « Amélioration … **Refusée à la validation.** …\n\nNote : … » ; le gras dit l'action, « Note : » la note.
function parseDirector(text: string): { action: string; note?: string; tone: ProtoEvent["tone"] } {
  const note = text.match(/\n\nNote : ([\s\S]*)$/)?.[1]?.trim();
  if (/^(Go donné|Recadrage demandé|Plus tard|Carte fermée)/.test(text)) {
    const [action, ...rest] = text.split(" : ");
    return { action: action!, note: rest.join(" : ") || undefined, tone: action === "Go donné" ? "go" : action === "Recadrage demandé" ? "reframe" : "neutral" };
  }
  const bold = text.match(/\*\*(.+?)\.?\*\*/)?.[1];
  if (bold && text.startsWith("Amélioration ")) {
    const action = /Refusée à la validation/.test(bold) ? "Recalée à la validation" : bold;
    return { action, note, tone: /Refus|Recal|Rejet/.test(action) ? "refuse" : /Valid/.test(action) ? "go" : "neutral" };
  }
  return { action: "Message", note: text.trim(), tone: "message" };
}

export function protoEvents(d: CardDetail, nowMs: number): ProtoEvent[] {
  const out: ProtoEvent[] = [];
  const thread = d.thread ?? [];
  const firstHuman = thread.find((m) => m.from === "human");
  for (const e of d.journal) {
    if (e.kind === "verdict") continue;                                   // le fil le porte, avec sa note
    const [actor, who] = WHO[e.who] ?? ["engine", e.who];
    const idea = e.text === "Idée déposée" && firstHuman && Math.abs(firstHuman.atMin - e.atMin) < 1;
    out.push({ id: "j:" + e.id, atMs: nowMs - e.atMin * MIN, step: e.step, actor: idea ? "director" : actor, who: idea ? "Toi" : who,
      action: e.text.replace(/ : bin\/test failed, nothing merged:.*$/s, ""), ...(idea ? { note: firstHuman!.text, tone: "idea" as const } : { tone: /refusé|échec/.test(e.text) ? "fail" as const : "neutral" as const }) });
  }
  // L'étape d'un message : celle de l'événement du journal qui le précède.
  const stepAt = (ms: number): StepId => [...out].filter((e) => e.atMs <= ms).sort((a, b) => b.atMs - a.atMs)[0]?.step ?? "framing";
  for (const m of thread) {
    const atMs = nowMs - m.atMin * MIN;
    if (m === firstHuman && out.some((e) => e.tone === "idea")) continue;
    if (m.from === "human") {
      const p = parseDirector(m.text);
      out.push({ id: "t:" + m.id, atMs, step: p.tone === "refuse" && p.action.includes("validation") ? "validation" as StepId : p.tone === "go" || p.tone === "reframe" ? "awaiting-verdict" : stepAt(atMs), actor: "director", who: "Toi", action: p.action, ...(p.note ? { note: p.note } : {}), tone: p.tone });
    } else {
      out.push({ id: "t:" + m.id, atMs, step: stepAt(atMs), actor: "agent", who: m.author === "Agent" ? "AIOps" : m.author, action: "Réponse", note: m.text, tone: "neutral" });
    }
  }
  return out.sort((a, b) => b.atMs - a.atMs);                             // le plus récent d'abord
}

const DAY = new Intl.DateTimeFormat("fr-FR", { weekday: "long", day: "numeric", month: "long" });
const keyOf = (ms: number) => new Date(ms).toLocaleDateString("sv-SE");
export function byDay(events: ProtoEvent[], nowMs: number): Day[] {
  const today = keyOf(nowMs), yesterday = keyOf(nowMs - 864e5);
  const out: Day[] = [];
  for (const e of events) {
    const k = keyOf(e.atMs);
    let g = out[out.length - 1];
    if (!g || g.key !== k) out.push((g = { key: k, label: k === today ? "Aujourd'hui" : k === yesterday ? "Hier" : DAY.format(e.atMs), events: [] }));
    g.events.push(e);
  }
  return out;
}

export const time = (ms: number) => new Date(ms).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
export const NOTE_MAX = 240;
export const clip = (s: string, n = NOTE_MAX) => (s.length <= n ? s : s.slice(0, n).replace(/\s+\S*$/, "") + "…");
