// Without Vue or Nuxt.
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import type { Tongue } from "../../../../app/utils/format.ts";
import { type CardView, type CardShelf, type CardZone, type CardFrame, type CardComment, cardArtifactPath } from "./cards.ts";
import { cardIsRecord } from "./cardDrafts.ts";
import type { MdOutlineEntry } from "../../../../app/utils/markdown.ts";
import { cardSpanText } from "./cardReview.ts";

/** The files themselves are not kept: a browser keeps none, so an item read back with names and no files lost them. A zone's item also says the `side` of its capture, which is told, not sent. */
export type CardFeedbackItem = CardComment & { type: string; version: number; quote?: string; side?: "before" | "after"; attached?: string[]; strike?: true };

export const cardFeedbackStore = (card: string) => `debussy:card:${card}:feedback`;

export function cardFeedbackRead(raw: string | null): CardFeedbackItem[] {
  try {
    const list: unknown = raw ? JSON.parse(raw) : [];
    if (!Array.isArray(list)) return [];
    const kept = list.filter((c): c is CardFeedbackItem => cardIsRecord(c) && Number.isInteger(c.artifact) && typeof c.text === "string" && typeof c.type === "string" && Number.isInteger(c.version) && (c.line == null || (Number.isInteger(c.line) && (c.line as number) >= 1)) && (c.end_line == null || (Number.isInteger(c.end_line) && (c.end_line as number) >= ((c.line as number | undefined) ?? 1))) && (c.zone == null || cardZoneValid(c.zone)) && (c.frame == null || (c.zone != null && cardFrameValid(c.frame))));
    return kept.map(({ validated, excerpt, nth, strike, ...c }: CardFeedbackItem & { validated?: boolean }) => {
      const whole: CardFeedbackItem = { ...c, ...(typeof excerpt === "string" && excerpt ? { excerpt } : {}), ...(Number.isInteger(nth) && (nth as number) >= 1 ? { nth } : {}), ...(strike === true ? { strike } : {}) };   // an excerpt that is no text, a rank that is not a whole number from 1, a strike that is not `true`, are dropped
      return validated && !whole.mark ? { ...whole, mark: "conform" as const } : whole;
    });
  } catch {
    return [];
  }
}

const cardFrameValid = (frame: unknown): frame is CardFrame =>
  cardIsRecord(frame) && [frame.w, frame.h].every((v) => Number.isInteger(v) && (v as number) >= 1 && (v as number) <= 10000);

export function cardZoneValid(zone: unknown): zone is CardZone {
  if (!cardIsRecord(zone)) return false;
  const { x, y, w, h } = zone;
  if (![x, y, w, h].every((v) => typeof v === "number" && v >= 0 && v <= 1)) return false;
  return (x as number) + (w as number) <= 1 + 1e-9 && (y as number) + (h as number) <= 1 + 1e-9;
}

/** Held in the image; a move of under 6 px is a point. */
export function cardZoneOf(start: { x: number; y: number }, end: { x: number; y: number }, rect: { left: number; top: number; width: number; height: number }): CardZone {
  const at = (v: number, from: number, size: number) => Math.min(1, Math.max(0, (v - from) / size));
  const round = (v: number) => Math.round(v * 1e4) / 1e4;
  const [x0, y0, x1, y1] = [at(start.x, rect.left, rect.width), at(start.y, rect.top, rect.height), at(end.x, rect.left, rect.width), at(end.y, rect.top, rect.height)];
  if (Math.hypot(end.x - start.x, end.y - start.y) < 6) return { x: round(x0), y: round(y0), w: 0, h: 0 };
  const [x, y] = [round(Math.min(x0, x1)), round(Math.min(y0, y1))];
  return { x, y, w: Math.min(round(Math.abs(x1 - x0)), round(1 - x)), h: Math.min(round(Math.abs(y1 - y0)), round(1 - y)) };
}

export type CardSeenZone = { index: number; key: string; config: string; src: string; zone: CardZone; where: string; place: string; text: string };
const round4 = (v: number) => String(+v.toFixed(4));
const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));
/** The crop is made in CSS on the capture's own URL (no file, no image size); the proportions are held so that the crop stays inside the image. */
export function cardZoneFrame(zone: CardZone): Record<string, string> {
  const cw = clamp(zone.w + 0.12, 0.25, 1), ch = cw * 0.6;   // the crop's box is a little wider than tall
  const half = (v: number, span: number) => clamp(v, span / 2, 1 - span / 2);
  return {
    "--sk-zt-s": round4(1 / cw),
    "--sk-zt-cx": round4(half(zone.x + zone.w / 2, cw)),
    "--sk-zt-cy": round4(half(zone.y + zone.h / 2, ch)),
    "--sk-zt-x": `${round4(zone.x * 100)}%`, "--sk-zt-y": `${round4(zone.y * 100)}%`, "--sk-zt-w": `${round4(zone.w * 100)}%`, "--sk-zt-h": `${round4(zone.h * 100)}%`,
  };
}
/** Never under the first zoom: a wide zone opens at 100 %, a point counts as a quarter of the image. */
export function cardZoneZoom(zone: CardZone, zooms: readonly number[]): number {
  const w = zone.w || 0.25;
  return [...zooms].reverse().find((z) => (w * z) / 100 <= 0.7) ?? zooms[0]!;
}

/** The brick's line says the same. */
export function cardZoneText(zone: CardZone, side: "before" | "after" | undefined, { t }: Tongue): string {
  const pct = (v: number) => Math.round(v * 100);
  const where = zone.w === 0 && zone.h === 0
    ? t("card.zone.point", { x: pct(zone.x), y: pct(zone.y) })
    : t("card.zone.area", { x1: pct(zone.x), x2: pct(zone.x + zone.w), y1: pct(zone.y), y2: pct(zone.y + zone.h) });
  return side ? `${side === "before" ? t("card.zone.before") : t("card.zone.after")}, ${where}` : where;
}

/** `draft` is the page's, never in `cardZones`. */
export type CardZoneEntry = { artifact: number; n: number; side?: "before" | "after"; state: "sent" | "pending" | "draft"; zone: CardZone; text: string; index?: number };
type ZoneShot = { id: number; side?: string; comments: readonly { id: number; text: string; zone?: CardZone | null }[] };
/** An artifact belongs to one version, so a zone of another one is never counted. */
export function cardZones(shots: readonly ZoneShot[], pending: readonly CardFeedbackItem[], type: string): CardZoneEntry[] {
  const sideOf = (shot: ZoneShot): "before" | "after" | undefined => (shot.side === "before" ? "before" : shot.side ? "after" : undefined);
  const sent = shots.flatMap((shot) => shot.comments.flatMap((c) => (c.zone ? [{ id: c.id, artifact: shot.id, side: sideOf(shot), zone: c.zone, text: c.text }] : []))).sort((a, b) => a.id - b.id);
  const waiting = pending.flatMap((item, index) => {
    const shot = item.zone && item.type === type ? shots.find((s) => s.id === item.artifact) : undefined;
    return shot ? [{ artifact: shot.id, side: sideOf(shot), zone: item.zone!, text: item.text, index }] : [];
  });
  return [
    ...sent.map(({ id: _id, ...z }, i): CardZoneEntry => ({ ...z, n: i + 1, state: "sent" })),
    ...waiting.map((z, i): CardZoneEntry => ({ ...z, n: sent.length + i + 1, state: "pending" })),
  ];
}

export const cardFeedbackIsBare = (i: { text?: string; files?: readonly File[]; attached?: readonly string[] }): boolean => !i.text?.trim() && !i.files?.length && !i.attached?.length;

/** A longer one is not sent, the comment falls back on its line. */
const CARD_EXCERPT_MAX = 2000;

/** The brick refuses a mark with words: a mark judges the line. */
const cardFeedbackWords = (item: Pick<CardFeedbackItem, "excerpt" | "mark">): string | undefined =>
  item.excerpt?.trim() && !item.mark && item.excerpt.length <= CARD_EXCERPT_MAX ? item.excerpt : undefined;

/** The one rule `toComment` (what goes) and « Ce que <handler> lira » (what is shown) both follow. A strike proposes to delete what it quotes (`excerpt`, else the first line quoted); it is a comment: the domain knows no deletion. */
export function cardFeedbackComment(item: Pick<CardFeedbackItem, "text" | "strike" | "excerpt" | "nth" | "quote" | "mark">, { t }: Tongue): { text: string; excerpt?: string; nth?: number } {
  const excerpt = cardFeedbackWords(item);
  const words = excerpt ? { excerpt, ...(item.nth !== undefined && item.nth > 1 ? { nth: item.nth } : {}) } : {};   // the rank goes with its words, past the first occurrence
  if (!item.strike) return { text: item.text, ...words };
  const says = t("card.feedback.strikeSays", { what: item.excerpt ?? item.quote ?? "" });
  return { text: item.text.trim() ? `${says} ${item.text.trim()}` : says, ...words };
}

export const CARD_FEEDBACK_KINDS = { comment: tk("card.feedback.kind.comment"), conform: tk("card.feedback.kind.conform"), adjust: tk("card.feedback.kind.adjust"), strike: tk("card.feedback.kind.strike") } as const;

export function cardFeedbackWhere(item: Pick<CardFeedbackItem, "zone" | "side" | "frame" | "line" | "end_line" | "box">, tongue: Tongue): string {
  const { t } = tongue;
  if (item.zone) return [item.frame && t("card.zone.frame", item.frame), cardZoneText(item.zone, item.side, tongue)].filter(Boolean).join(", ");
  if (item.line) return t("card.feedback.atLine", { line: cardSpanText({ line: item.line, end_line: item.end_line }) });
  return item.box ? t("card.feedback.box", { box: item.box }) : t("card.feedback.whole");
}

export const cardFeedbackReading = (items: readonly CardFeedbackItem[], tongue: Tongue): { anchor: string; text: string }[] =>
  items.map((i) => {
    const { t } = tongue;
    const { text, excerpt } = cardFeedbackComment(i, tongue);
    const says = text || tongue.label(CARD_FEEDBACK_KINDS[i.mark ?? "comment"]);
    return { anchor: cardFeedbackWhere(i, tongue), text: excerpt ? `${t("card.feedback.on", { what: excerpt.split(/\s+/).filter(Boolean).join(" ") })} · ${says}` : says };
  });

/** A place (a capture, or a line of a text) holds one mark in a batch (the service refuses two): a new mark takes the place of the one already there, whose item goes if it said nothing else. A strike and a mark exclude each other on a line the same way; two strikes may stand together: they quote other words. */
export function cardFeedbackAdded(items: readonly CardFeedbackItem[], item: CardFeedbackItem): CardFeedbackItem[] {
  if (!item.mark && !item.strike) return [...items, item];
  const kept = items.flatMap((i): CardFeedbackItem[] => {
    if (i.artifact !== item.artifact || (i.line ?? 0) !== (item.line ?? 0)) return [i];
    const clash = item.strike ? !!i.mark : !!i.mark || !!i.strike;
    if (!clash) return [i];
    if (cardFeedbackIsBare(i)) return [];
    const { mark: _replaced, strike: _struck, ...words } = i;
    return [words];
  });
  return [...kept, item];
}

/** `newer` says its version: it is said by `card.feedback.newer`. */
export const CARD_FEEDBACK_FLAGS: Readonly<Record<string, MessageKey>> = { pruned: tk("card.feedback.flag.pruned"), gone: tk("card.feedback.flag.gone"), lost: tk("card.feedback.flag.lost") };

/** `pruned` and `gone` are left out of the send; `lost` (its files did not survive a reload) is sent without them; `newer` is still sent. */
export type CardFeedbackFlag = "newer" | "pruned" | "gone" | "lost";
export type CardFeedbackRow = { index: number; item: CardFeedbackItem; flags: CardFeedbackFlag[]; sendable: boolean };
export type CardFeedbackGroup = { type: string; label: string; version: number; latest: number; rows: CardFeedbackRow[] };

export function cardFeedbackGroups(items: readonly CardFeedbackItem[], groups: readonly { types: readonly CardShelf[] }[]): CardFeedbackGroup[] {
  const shelves = groups.flatMap((g) => g.types);
  const out = new Map<string, CardFeedbackGroup & { order: number }>();
  items.forEach((item, index) => {
    const at = shelves.findIndex((s) => s.versions.some((v) => v.deposits.some((d) => d.id === item.artifact)));
    const shelf = shelves[at];
    const version = shelf?.versions.find((v) => v.deposits.some((d) => d.id === item.artifact));
    const deposit = version?.deposits.find((d) => d.id === item.artifact);
    const flags: CardFeedbackFlag[] = [];
    const latest = shelf?.versions.at(-1)?.n ?? item.version;
    if (!shelf || !deposit) flags.push("gone");
    else if (deposit.pruned) flags.push("pruned");
    if (version && version.n !== latest) flags.push("newer");
    if (item.attached?.length && !item.files?.length) flags.push("lost");
    const row: CardFeedbackRow = { index, item, flags, sendable: !flags.includes("gone") && !flags.includes("pruned") };
    const n = version?.n ?? item.version;
    const key = `${shelf?.type ?? item.type}:${n}:${shelf ? "" : "gone"}`;
    const group = out.get(key) ?? { type: shelf?.type ?? item.type, label: shelf?.label ?? item.type, version: n, latest, rows: [], order: shelf ? at : shelves.length };
    group.rows.push(row);
    out.set(key, group);
  });
  return [...out.values()].sort((a, b) => a.order - b.order || a.version - b.version).map(({ order: _order, ...g }) => g);
}

export const cardFeedbackTo = (handler: { label: string } | null | undefined, author: string): string => handler?.label || author || "";

export const cardFeedbackPath = (card: Pick<CardView, "id">, group: Pick<CardFeedbackGroup, "type" | "version">, item: Pick<CardFeedbackItem, "artifact" | "line">) =>
  `${cardArtifactPath(card, group.type, group.version)}?f=${item.artifact}${item.line ? `#L${item.line}` : ""}`;

/** One piece so that no component between the page and the text widens. */
export type CardReview = { items: readonly CardFeedbackItem[]; numbers: readonly number[]; focus: number | null; target: { index: number } | null; hover: (index: number | null) => void; reveal: (index: number) => void; pick?: (strike: (() => void) | null) => void; steps?: (step: CardSteps | null, own?: CardSteps) => void };

/** Taking it back names the one given, so that only its giver can. */
export type CardSteps = (by: 1 | -1) => void;

/** The same at the rail and in the text, in the order of the text: the latest version first, then by line (the whole artifact before any line), then in the order the items were made. */
export function cardFeedbackNumbers(items: readonly Pick<CardFeedbackItem, "version" | "line">[]): number[] {
  const order = items.map((_, i) => i).sort((a, b) => items[b]!.version - items[a]!.version || (items[a]!.line ?? 0) - (items[b]!.line ?? 0) || a - b);
  const numbers: number[] = [];
  order.forEach((index, n) => { numbers[index] = n + 1; });
  return numbers;
}

export function cardFeedbackByVersion(items: readonly Pick<CardFeedbackItem, "type" | "version">[], type: string): Record<number, number> {
  const counts: Record<number, number> = {};
  for (const i of items) if (i.type === type) counts[i.version] = (counts[i.version] ?? 0) + 1;
  return counts;
}

/** A section counts those of its sub-sections; an item on the whole file, on a line before the first section or on another file counts nowhere. */
export function cardFeedbackBySection(items: readonly Pick<CardFeedbackItem, "artifact" | "line">[], artifact: number, outline: readonly MdOutlineEntry[]): Record<string, number> {
  const flat = outline.flatMap((e) => [{ id: e.id, parent: e.id, from: e.from }, ...e.under.map((u) => ({ id: u.id, parent: e.id, from: u.from }))]);
  const counts: Record<string, number> = {};
  for (const i of items) {
    if (i.artifact !== artifact || !i.line) continue;
    const at = flat.findLast((s) => s.from <= i.line!);
    if (!at) continue;
    counts[at.id] = (counts[at.id] ?? 0) + 1;
    if (at.parent !== at.id) counts[at.parent] = (counts[at.parent] ?? 0) + 1;
  }
  return counts;
}
