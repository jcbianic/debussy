// Without Vue or Nuxt.
import type { Tongue } from "../../../../app/utils/format.ts";
import type { CardProof, CardMark } from "./cards.ts";
import type { CardFeedbackItem } from "./cardFeedback.ts";
import { cardTabPath, cardArtifactIsVideo } from "./cards.ts";

export type CardCaptureKey = { key: string; label: string; expect: string; proofs: readonly CardProof[] };

export function cardCaptureKeys(proofs: readonly CardProof[]): CardCaptureKey[] {
  const keys: { key: string; label: string; expect: string; proofs: CardProof[] }[] = [];
  for (const p of proofs) {
    const found = keys.find((k) => k.key === p.key);
    if (found) found.proofs.push(p);
    else keys.push({ key: p.key, label: p.label, expect: p.expect, proofs: [p] });
  }
  return keys;
}

export type CardCaptureStep = { key: CardCaptureKey; proof: CardProof };
/** The order of the walk: the keys in their order and, in a key, the config of reference then the others, as the pills show them. */
export function cardCaptureSteps(keys: readonly CardCaptureKey[]): CardCaptureStep[] {
  return keys.flatMap((key) => {
    const reference = key.proofs.find((p) => p.reference) ?? key.proofs[0];
    return [reference, ...key.proofs.filter((p) => p !== reference)].flatMap((proof) => (proof ? [{ key, proof }] : []));
  });
}

/** The values looked at, by axis. An axis it does not name keeps the reference's value: `{}` is the reference. */
export type CardConfigChoice = Readonly<Record<string, readonly string[]>>;
export type CardConfigAxis = { axis: string; values: { value: string; count: number; on: boolean }[] };
/** `axes` holds those with two values or more, the only ones that filter; `absent` the first capture of each screen with none kept; `reference` says the choice is the reference's. */
export type CardConfigSplit = { axes: CardConfigAxis[]; kept: CardCaptureStep[]; aside: CardCaptureStep[]; absent: CardCaptureStep[]; reference: boolean };

const axesOf = (config: string): Record<string, string> => Object.fromEntries(config.split(",").filter(Boolean).map((c) => c.split("=")));
export function cardConfigSplit(steps: readonly CardCaptureStep[], choice: CardConfigChoice): CardConfigSplit {
  const said = steps.map((s) => axesOf(s.proof.config));
  let reference = true;
  const axes = [...new Set(said.flatMap((c) => Object.keys(c)))].flatMap((axis) => {
    const values = [...new Set(said.flatMap((c) => c[axis] ?? []))];
    if (values.length < 2) return [];
    const of = values.filter((v) => said.some((c, i) => steps[i]!.proof.reference && c[axis] === v));
    const usual = of.length ? of : values;
    const wanted = values.filter((v) => choice[axis]?.includes(v));
    const on = wanted.length ? wanted : usual;
    reference &&= on.length === usual.length && on.every((v) => usual.includes(v));
    return [{ axis, values: values.map((value) => ({ value, count: said.filter((c) => c[axis] === value).length, on: on.includes(value) })) }];
  });
  const keeps = (c: Record<string, string>) => axes.every((a) => a.values.every((v) => v.on || c[a.axis] !== v.value));
  const kept = steps.filter((_, i) => keeps(said[i]!));
  const aside = steps.filter((_, i) => !keeps(said[i]!));
  const absent = aside.filter((s, i) => aside.findIndex((o) => o.key === s.key) === i && !kept.some((o) => o.key === s.key));
  return { axes, kept, aside, absent, reference };
}

const choiceOf = (axes: readonly CardConfigAxis[]): Record<string, string[]> => Object.fromEntries(axes.map((a) => [a.axis, a.values.filter((v) => v.on).map((v) => v.value)]));
/** A value added or removed; the last one of its axis stays. */
export function cardConfigToggled(axes: readonly CardConfigAxis[], axis: string, value: string): CardConfigChoice {
  const choice = choiceOf(axes);
  const on = choice[axis] ?? [];
  const next = on.includes(value) ? on.filter((v) => v !== value) : [...on, value];
  return next.length ? { ...choice, [axis]: next } : choice;
}
export const cardConfigAll = (axes: readonly CardConfigAxis[]): CardConfigChoice => Object.fromEntries(axes.map((a) => [a.axis, a.values.map((v) => v.value)]));

/** `mark` is the latest mark that waits, else the proof's own, as the brick says it (the console does not redo « the last one counts »). */
export type CardStepState = { mark?: CardMark | null; pending: boolean; note: boolean };
export function cardStepState(proof: Pick<CardProof, "mark">, waiting: readonly CardFeedbackItem[]): CardStepState {
  const waits = [...waiting].reverse().find((i) => i.mark);
  return { mark: waits?.mark ?? proof.mark ?? undefined, pending: !!waits, note: waiting.some((i) => !i.mark) };
}

/** `pos` is its place in the walk, `n` its screen's number in the demo; `aside`, a capture the choice sets aside, in the walk while it is open. */
export type CardStepRow = { pos: number; n: number; key: string; keyLabel: string; where: string; config: string; aside: boolean; state: CardStepState };
export const cardStepSaid = (s: CardStepState, { t }: Tongue) => [s.mark === "conform" ? t("card.captures.markConform") : s.mark === "adjust" ? t("card.captures.markAdjust") : t("card.captures.noMark"), s.pending ? t("card.captures.waitingSend") : "", s.note ? t("card.captures.noteWaiting") : ""].filter(Boolean).join(", ");

export type CardCaptureKeyRow = { n: number; key: string; label: string; pos: number; configs: number; appraised: number; states: CardStepState[] };
export function cardCaptureKeyRows(rows: readonly CardStepRow[]): CardCaptureKeyRow[] {
  const keys: CardCaptureKeyRow[] = [];
  for (const r of rows) {
    const last = keys[keys.length - 1];
    if (last?.key === r.key) {
      last.configs++;
      last.states.push(r.state);
      if (r.state.mark) last.appraised++;
    } else keys.push({ n: r.n, key: r.key, label: r.keyLabel, pos: r.pos, configs: 1, appraised: r.state.mark ? 1 : 0, states: [r.state] });
  }
  return keys;
}

const plain = (s: string) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
export function cardCaptureKeyMatches(keys: readonly CardCaptureKeyRow[], q: string): CardCaptureKeyRow[] {
  const needle = plain(q.trim());
  return needle ? keys.filter((k) => plain(k.label).includes(needle) || String(k.n).startsWith(needle)) : [...keys];
}

/** Where ⇧← (`by` -1) or ⇧→ (+1) goes from `pos`: the reference config of the previous or next key; past the last key, « Tout vu » (`rows.length`); from « Tout vu », back, the last key. */
export function cardCaptureKeyJump(rows: readonly CardStepRow[], pos: number, by: 1 | -1): number {
  const keys = cardCaptureKeyRows(rows);
  if (!keys.length) return pos;
  if (pos >= rows.length) return by < 0 ? keys[keys.length - 1]!.pos : rows.length;
  const at = keys.findIndex((k) => k.key === rows[pos]?.key);
  if (by < 0) return keys[Math.max(0, pos === keys[at]!.pos ? at - 1 : at)]!.pos;
  return at + 1 >= keys.length ? rows.length : keys[at + 1]!.pos;
}

export function cardStepsTally(states: readonly CardStepState[]) {
  const tally = { conform: 0, adjust: 0, none: 0, pending: 0 };
  for (const s of states) {
    tally[s.mark ?? "none"]++;
    if (s.pending || s.note) tally.pending++;
  }
  return tally;
}

/** Rounded and kept in 0–100 (50 for a frame with no width). */
export function cardSweepAt(x: number, rect: { left: number; width: number }): number {
  if (rect.width <= 0) return 50;
  return Math.min(100, Math.max(0, Math.round(((x - rect.left) / rect.width) * 100)));
}

export const cardConfigText = (config: string, { t }: Tongue) => config ? config.split(",").map((c) => c.split("=")[1] ?? c).join(" · ") : t("card.captures.noAxis");

/** The common values get an icon (a table of presentation, not a grammar: the axes stay the board's), any other value its text. */
const CONFIG_ICONS: Record<string, string> = { desktop: "i-lucide-monitor", bureau: "i-lucide-monitor", mobile: "i-lucide-smartphone", light: "i-lucide-sun", clair: "i-lucide-sun", dark: "i-lucide-moon", sombre: "i-lucide-moon" };
export function cardConfigIcons(config: string): ({ icon: string } | { text: string })[] {
  return config ? config.split(",").map((c) => c.split("=")[1] ?? c).map((v) => { const icon = CONFIG_ICONS[v.toLowerCase()]; return icon ? { icon } : { text: v }; }) : [];
}

export const cardShotPath = (card: number, s: { type: string; version: number; key: string; config: string }) =>
  `${cardTabPath({ id: card }, s.type)}#shot=${s.version}:${encodeURIComponent(s.key)}:${encodeURIComponent(s.config)}`;

/** Read back as `cardShotPath` wrote it. */
export function cardShotAt(hash: string): { version: number; key: string; config: string } | null {
  const m = /^#shot=(\d+):([^:]+):([^:]*)$/.exec(hash);
  if (!m) return null;
  try {
    return { version: Number(m[1]), key: decodeURIComponent(m[2]!), config: decodeURIComponent(m[3]!) };
  } catch {
    return null;   // a hash edited by hand or cut short: it names no step
  }
}

/** `clip` when a side or a pane is a video (told by its name, as the player is); the curtain only with two images (`sweepWhy` says why not); never a zone over a clip. */
export type CardCaptureOffer = { clip: boolean; sweepWhy: "" | "missing" | "clip" };
export function cardCaptureOffer(proof: Pick<CardProof, "before" | "after"> | undefined, panes: readonly { shot?: { name: string } | null }[]): CardCaptureOffer {
  const clip = [proof?.before, proof?.after, ...panes.map((p) => p.shot)].some((s) => !!s && cardArtifactIsVideo(s));
  return { clip, sweepWhy: clip ? "clip" : proof?.before && proof?.after ? "" : "missing" };
}

/** While the draft is empty or only the last seed, it follows the instant shown (`next`); a text the Director wrote is never touched. */
export const cardClipNote = (text: string, seed: string, next: string) => (!text.trim() || text === seed ? next : text);
