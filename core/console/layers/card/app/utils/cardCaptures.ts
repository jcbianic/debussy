// A card's captures, without Vue or Nuxt: the keys of a set of proofs, the steps the Director appraises one by one, their tally, and how a
// configuration is said. Tested by `pnpm test`.
import type { Tongue } from "../../../../app/utils/format.ts";
import type { CardProof, CardMark } from "./cards.ts";
import type { CardFeedbackItem } from "./cardFeedback.ts";
import { cardTabPath, cardArtifactIsVideo } from "./cards.ts";

/** A key of a proof plan, with the configs the plan asks it in (each a proof, with its two sides). */
export type CardCaptureKey = { key: string; label: string; expect: string; proofs: readonly CardProof[] };

/** The keys of a version's proofs, in the plan's order, each with its configs. */
export function cardCaptureKeys(proofs: readonly CardProof[]): CardCaptureKey[] {
  const keys: { key: string; label: string; expect: string; proofs: CardProof[] }[] = [];
  for (const p of proofs) {
    const found = keys.find((k) => k.key === p.key);
    if (found) found.proofs.push(p);
    else keys.push({ key: p.key, label: p.label, expect: p.expect, proofs: [p] });
  }
  return keys;
}

/** One stop of the walk through the captures: a config of a key. */
export type CardCaptureStep = { key: CardCaptureKey; proof: CardProof };
/** The order of the walk: the keys in their order and, in a key, the config of reference then the others, as the pills show them. */
export function cardCaptureSteps(keys: readonly CardCaptureKey[]): CardCaptureStep[] {
  return keys.flatMap((key) => {
    const reference = key.proofs.find((p) => p.reference) ?? key.proofs[0];
    return [reference, ...key.proofs.filter((p) => p !== reference)].flatMap((proof) => (proof ? [{ key, proof }] : []));
  });
}

/** What a config will be once the review is sent: `mark` is the latest mark that waits (`waiting`, in the order it was added), else the
 *  proof's own, as the brick says it (the console does not redo « the last one counts »); `pending` says that mark waits, `note` that a text does. */
export type CardStepState = { mark?: CardMark | null; pending: boolean; note: boolean };
export function cardStepState(proof: Pick<CardProof, "mark">, waiting: readonly CardFeedbackItem[]): CardStepState {
  const waits = [...waiting].reverse().find((i) => i.mark);
  return { mark: waits?.mark ?? proof.mark ?? undefined, pending: !!waits, note: waiting.some((i) => !i.mark) };
}

/** A stop of the walk as the bar and « Tout vu » draw it: its place in the walk, its key, the config said and its state. */
export type CardStepRow = { pos: number; key: string; keyLabel: string; where: string; state: CardStepState };
/** A state said in words, for a label: « conforme, en attente d'envoi ». */
export const cardStepSaid = (s: CardStepState, { t }: Tongue) => [s.mark === "conform" ? t("card.captures.markConform") : s.mark === "adjust" ? t("card.captures.markAdjust") : t("card.captures.noMark"), s.pending ? t("card.captures.waitingSend") : "", s.note ? t("card.captures.noteWaiting") : ""].filter(Boolean).join(", ");

/** A key of the walk as the list of keys draws it: its number, its label, the place of its first config (the reference), its configs' states and how many are appraised. */
export type CardCaptureKeyRow = { n: number; key: string; label: string; pos: number; configs: number; appraised: number; states: CardStepState[] };
export function cardCaptureKeyRows(rows: readonly CardStepRow[]): CardCaptureKeyRow[] {
  const keys: CardCaptureKeyRow[] = [];
  for (const r of rows) {
    const last = keys[keys.length - 1];
    if (last?.key === r.key) {
      last.configs++;
      last.states.push(r.state);
      if (r.state.mark) last.appraised++;
    } else keys.push({ n: keys.length + 1, key: r.key, label: r.keyLabel, pos: r.pos, configs: 1, appraised: r.state.mark ? 1 : 0, states: [r.state] });
  }
  return keys;
}

const plain = (s: string) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
/** The keys the filter finds: its text in their label, accents and case ignored, or the start of their number; empty, all. */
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

/** The count of the walk: configs by mark (`none`: no mark) and how many have something waiting to be sent. */
export function cardStepsTally(states: readonly CardStepState[]) {
  const tally = { conform: 0, adjust: 0, none: 0, pending: 0 };
  for (const s of states) {
    tally[s.mark ?? "none"]++;
    if (s.pending || s.note) tally.pending++;
  }
  return tally;
}

/** Where a pointer at `x` puts the sweep's curtain: a per cent of the frame, rounded and kept in 0–100 (50 for a frame with no width). */
export function cardSweepAt(x: number, rect: { left: number; width: number }): number {
  if (rect.width <= 0) return 50;
  return Math.min(100, Math.max(0, Math.round(((x - rect.left) / rect.width) * 100)));
}

/** A config as a person reads it: « device=mobile,theme=dark » → « mobile · dark »; « sans axe » for none. */
export const cardConfigText = (config: string, { t }: Tongue) => config ? config.split(",").map((c) => c.split("=")[1] ?? c).join(" · ") : t("card.captures.noAxis");

/** A config as the identity line draws it, one entry per axis value: an icon for the common values (a table of presentation, not a grammar: the axes stay the board's), the text itself for any other. No axis: none. */
const CONFIG_ICONS: Record<string, string> = { desktop: "i-lucide-monitor", bureau: "i-lucide-monitor", mobile: "i-lucide-smartphone", light: "i-lucide-sun", clair: "i-lucide-sun", dark: "i-lucide-moon", sombre: "i-lucide-moon" };
export function cardConfigIcons(config: string): ({ icon: string } | { text: string })[] {
  return config ? config.split(",").map((c) => c.split("=")[1] ?? c).map((v) => { const icon = CONFIG_ICONS[v.toLowerCase()]; return icon ? { icon } : { text: v }; }) : [];
}

/** The configs the identity line shows (`limit` at most) and those behind « +n »; the one `current` stays shown, in the last visible place when it falls past the limit. */
export function cardConfigsShown<T>(proofs: readonly T[], current: T | undefined, limit: number): { shown: T[]; rest: T[] } {
  if (proofs.length <= limit) return { shown: [...proofs], rest: [] };
  const at = current === undefined ? -1 : proofs.indexOf(current);
  const shown = at >= limit ? [...proofs.slice(0, limit - 1), proofs[at]!] : proofs.slice(0, limit);
  return { shown, rest: proofs.filter((p) => !shown.includes(p)) };
}

/** How many of a version's proofs have both sides. */
export const cardProofsPaired = (proofs: readonly CardProof[]) => proofs.filter((p) => p.before && p.after).length;

/** The address of a step of the captures' walk (card 309): the card's page on the type's tab, the hash naming the version, the key and the config. */
export const cardShotPath = (card: number, s: { type: string; version: number; key: string; config: string }) =>
  `${cardTabPath({ id: card }, s.type)}#shot=${s.version}:${encodeURIComponent(s.key)}:${encodeURIComponent(s.config)}`;

/** The step a hash names (`#shot=<version>:<key>:<config>`, read back as `cardShotPath` wrote it), or null when it names none. */
export function cardShotAt(hash: string): { version: number; key: string; config: string } | null {
  const m = /^#shot=(\d+):([^:]+):([^:]*)$/.exec(hash);
  if (!m) return null;
  try {
    return { version: Number(m[1]), key: decodeURIComponent(m[2]!), config: decodeURIComponent(m[3]!) };
  } catch {
    return null;   // a hash edited by hand or cut short: it names no step
  }
}

/** What a proof's panes offer (card 507): `clip` when a side or a pane is a video (told by its name, as the player is); the curtain only with two
 *  images (`sweepWhy` says why not: a side `missing`, or a `clip`); a zone only on an image, never over a clip. */
export type CardCaptureOffer = { clip: boolean; sweepWhy: "" | "missing" | "clip"; zones: boolean };
export function cardCaptureOffer(proof: Pick<CardProof, "before" | "after"> | undefined, panes: readonly { shot?: { name: string } | null }[]): CardCaptureOffer {
  const clip = [proof?.before, proof?.after, ...panes.map((p) => p.shot)].some((s) => !!s && cardArtifactIsVideo(s));
  return { clip, sweepWhy: clip ? "clip" : proof?.before && proof?.after ? "" : "missing", zones: !clip && panes.some((p) => !!p.shot) };
}

/** A clip's note (card 507): while the draft is empty or only the last seed, it follows the instant shown (`next`, « à 0:12 : » or nothing at 0);
 *  a text the Director wrote is never touched. */
export const cardClipNote = (text: string, seed: string, next: string) => (!text.trim() || text === seed ? next : text);
