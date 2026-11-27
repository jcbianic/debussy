// A card's relations in the console, without Vue or Nuxt: who is around the centre (the brick's `relations`, in its order, never sorted
// again here), the fixed layout of the star (one circle: the Director at 12 o'clock, the others from 1 to 6 o'clock, the centre's rings from 8 to 11), how a bubble is
// labelled, and an exchange as the Session layer's panel shows it (`PairView`, a type of that layer, taken as Nuxt gives it). The rules
// (who is a party, what an exchange is, a state) are the brick's: the console draws them. Tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import { hour, minutes, usd, type Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import { DIRECTOR, roleHue, roleHues } from "../../../../app/utils/role.ts";
import { EST, RM, placeRings, textWidth, trayColumn, type Anchor, type Box, type Obstacle, type Placed, type RingSubject, type RingsPlaced } from "./cardRings.ts";

export type CardRelationsRead = Schemas["CardRelations"];
export type CardRelationParty = Schemas["RelationParty"];
export type CardRelationMessage = Schemas["RelationMessage"];
export type CardRelationExchange = Schemas["RelationExchange"];
export type CardInstrumentsRead = Schemas["CardInstruments"];

/** The views of the talk tab; `?lecture=` keeps the one chosen. */
export type CardLecture = "chat" | "tree" | "relations";
export const cardLecture = (asked: unknown): CardLecture => (asked === "tree" || asked === "relations" ? asked : "chat");

const party = (r: CardRelationsRead, key: string) => r.parties.find((p) => p.key === key);
/** The colour of each role of the card, in the order its parties come (the Director's none, the others outside the card's, which the star does not draw
 * and the tree keeps without a role; a steward of the board takes the next slot after the missions, one role one colour): the very order of the tree's columns, so a role has one colour in both views (`roleHues`). */
export const cardHues = (r: CardRelationsRead | null | undefined): Map<string, string> => roleHues((r?.parties ?? []).map((p) => (p.kind === "assignment" || p.kind === "steward" ? p.role : "")));
/** The colour slot of a party: the Director's, or its role's as the card's `hues` gave it. */
export const cardPartyHue = (p: CardRelationParty | undefined, hues: Map<string, string>) => (p?.key === DIRECTOR ? "director" : hues.get(p?.role ?? "") ?? roleHue(p?.role ?? ""));
/** Where a party stands now: the last step of its function of time (the Director has none: ""). */
export const cardPartyState = (p: CardRelationParty): string => p.states.at(-1)?.state ?? "";
export const CARD_STATE_WORD: Record<string, MessageKey> = { running: tk("card.relations.state.running"), idle: tk("card.relations.state.idle"), done: tk("card.relations.state.done"), failed: tk("card.relations.state.failed"), archived: tk("card.relations.state.archived") };
/** How many of a party's missions run, read from the last step of each one's own states: at the instant shown (`cardRelationsAt` cuts them at the cursor). */
export const cardMissionsRunning = (p: CardRelationParty): number => (p.missions ?? []).filter((m) => m.states.at(-1)?.state === "running").length;
/** What a label says beside the name for the states that move: « ● actif », « en pause »; a stacked bubble counts the missions that run: « ● 2 en cours ». */
export const cardPartyMark = (p: CardRelationParty, { t }: Tongue) => (cardPartyState(p) === "running" ? ((p.missions ?? []).length > 1 ? t("card.relations.markRunningN", { n: cardMissionsRunning(p) }) : t("card.relations.markRunning")) : cardPartyState(p) === "idle" ? t("card.relations.markIdle") : "");
/** The badge of a stacked bubble: « 2 missions · 5 sessions »; « 3 sessions » for one mission; none for a single session. */
export const cardPartyBadge = (p: CardRelationParty, { label }: Tongue): string => (p.missions ?? []).length > 1 ? `${label(tk("card.relations.missionsN"), { n: p.missions.length })} · ${label(tk("card.relations.sessionsN"), { n: p.sessions })}` : p.sessions > 1 ? label(tk("card.relations.sessionsN"), { n: p.sessions }) : "";
/** « aussi sous X »: the parents of the other parties of the same agent, once each; none when the agent works under one parent alone. */
export function cardAlsoNote(r: CardRelationsRead, p: CardRelationParty, { t }: Tongue): string {
  const parents = [...new Set((p.also ?? []).flatMap((k) => { const o = party(r, k); return o ? [party(r, o.owner)?.name ?? o.owner_name] : []; }))];
  return parents.length ? t("card.relations.also", { parents: parents.join(", ") }) : "";
}
/** The exchange chosen, held above the star and the tree: its two ends in a fixed order (`a|b`), whichever is named first. */
export const cardPairKey = (a: string, b: string) => [a, b].sort().join("|");
/** What the star calls the exchange chosen from its centre: the other end of the pair, null when none is chosen or the pair is not the centre's. */
export const cardPickedOf = (pair: string | null, centre: string): string | null => {
  const ends = pair?.split("|") ?? [];
  return ends.length === 2 && ends.includes(centre) ? ends.find((k) => k !== centre) ?? null : null;
};
/** The agents that run now, whose reading is read again. */
export const cardRelationsRunning = (r: CardRelationsRead | null | undefined) => !!r?.parties.some((p) => cardPartyState(p) === "running");

/** The exchange of two parties, either way round. */
const exchangeOf = (r: CardRelationsRead, a: string, b: string) => r.exchanges.find((x) => (x.a === a && x.b === b) || (x.a === b && x.b === a));
/** What an exchange said, down (from the one above) and up. */
export const cardExchangeCounts = (r: CardRelationsRead, a: string, b: string) => ({ down: exchangeOf(r, a, b)?.down ?? 0, up: exchangeOf(r, a, b)?.up ?? 0 });

/** Who is around the centre: on top the one who set it off (the Director for the card's handler, its owner for a delegation), and
 * on the right the others it has talked to, in the order of the first message of their exchange. The parties outside the card (the
 * engine, another session) are drawn only for an exchange that has a contact beyond the handler (`lateral`): the Director's signal. */
export function cardRelationsAround(r: CardRelationsRead, centre: string): { top: CardRelationParty | undefined; right: CardRelationParty[] } {
  const owner = party(r, centre)?.owner ?? "";
  const top = party(r, centre === r.root ? DIRECTOR : owner) ?? party(r, DIRECTOR);
  const right: CardRelationParty[] = [];
  for (const x of r.exchanges) {
    const other = x.a === centre ? x.b : x.b === centre ? x.a : "";
    const p = other && other !== top?.key ? party(r, other) : undefined;
    if (p && (p.kind !== "other" || x.lateral > 0) && !right.includes(p)) right.push(p);
  }
  return { top, right };
}

/** The chain of owners from the card's handler down to the centre: the breadcrumb. Deduced from the centre alone, so it stays right
 * after a reload. A centre nobody knows is the handler. */
export function cardRelationsTrail(r: CardRelationsRead, centre: string): CardRelationParty[] {
  const chain: CardRelationParty[] = [];
  for (let p = party(r, centre); p && !chain.includes(p); p = party(r, p.owner)) { chain.unshift(p); if (p.key === r.root) break; }
  const root = party(r, r.root);
  return chain[0]?.key === r.root || !root ? chain : [root];
}
/** One step up: the owner of the centre; null at the handler (nothing above to go to). */
export const cardRelationsUp = (r: CardRelationsRead, centre: string): string | null => {
  const chain = cardRelationsTrail(r, centre);
  return chain.length > 1 ? chain.at(-2)!.key : null;
};
/** The centre the address asks for (`?centre=`, the name of an assignment, of any mission of a party): that delegation, else the handler, without a word. */
export const cardRelationsCentre = (r: CardRelationsRead, name: string): string =>
  (name && r.parties.find((p) => p.kind === "assignment" && (p.name === name || (p.missions ?? []).some((m) => m.name === name)))?.key) || r.root;
/** The sentence under a star that has no one on the right: the handler has asked no one yet; a delegation spoke only to its owner. */
export function cardRelationsNote(r: CardRelationsRead, centre: string, { t }: Tongue): string {
  const { top, right } = cardRelationsAround(r, centre), name = party(r, centre)?.name ?? "";
  if (right.length) return "";
  if (centre === r.root) return t("card.relations.noteHandler", { name });
  return t("card.relations.noteDelegate", { name, top: top?.name ?? t("card.relations.nobody") });
}
/** The legend of the colours: the roles present around the centre, once each (the Director's own). */
export function cardRelationsLegend(r: CardRelationsRead, centre: string, { t }: Tongue): { label: string; hue: string; post?: true }[] {
  const { top, right } = cardRelationsAround(r, centre), seen = new Map<string, { label: string; hue: string; post?: true }>(), hues = cardHues(r);
  const named = (p: CardRelationParty) => (p.kind === "steward" ? [cardPartyPersona(p) || p.persona, p.role].filter(Boolean).join(" · ") : cardPartyPersona(p) || p.role);
  for (const p of [party(r, centre), top, ...right]) if (p) seen.set(p.key === DIRECTOR ? t("card.relations.director") : p.role, { label: p.key === DIRECTOR ? t("card.relations.director") : named(p), hue: cardPartyHue(p, hues) });
  const steward = [...right, top, party(r, centre)].find((p) => p?.kind === "steward");
  return [...seen.values(), ...(steward ? [{ label: t("card.relations.legendPost"), hue: cardPartyHue(steward, hues), post: true as const }] : [])];
}

// ---------------------------------------------------------------- the layout

const RADIUS = 262, RADIUS_COMPACT = 215, ARC_FROM = -60, ARC_TO = 90, STEP_MAX = (ARC_TO - ARC_FROM) / 5, COMPACT_BELOW = 600;
const rad = (deg: number) => (deg * Math.PI) / 180;
export type CardLabelSide = "centre" | "top" | "right" | "below" | "inside";
/** A bubble's label: where it sits, on how many lines, its box as it is drawn in the state now (an estimate), and, moved `inside` the star's
 * circle (the sub-agent chosen), where its first line starts. */
export interface CardRelationsLabel { side: CardLabelSide; lines: number; box: Box; place?: { dx: number; dy: number; anchor: Anchor } }
export interface CardRelationsNode { key: string; slot: "centre" | "top" | "right"; x: number; y: number; r: number; label: CardRelationsLabel }
/** The pill on a line: « hors handler » (`off`, a contact beyond the handler) or « steward · landing » (`post`, a steward of the board). `text` is what it shows,
 * `full` the whole text (the title) when `text` is cut; `x`, `y` its centre, `w` its width, estimated from the text. */
export interface CardRelationsTag { text: string; full: string; x: number; y: number; w: number; kind: "post" | "off" }
export interface CardRelationsEdge { key: string; x1: number; y1: number; x2: number; y2: number; width: number; live: boolean; lateral: boolean; tag?: CardRelationsTag }
/** What a ring holds: tools, skills or the calls of MCP servers. */
export type CardInstrumentKind = "tools" | "skills" | "mcp";
/** The rings of a bubble: the instruments' three, and Artefacts, which is read in the relations and is no instrument. */
export type CardRingKind = CardInstrumentKind | "artifacts";
/** A ring (Tools, Skills): at the centre, or a mini one beside a delegate; `who` is the party it speaks of; `label` is where its text is. */
export interface CardRelationsRing { who: string; kind: CardRingKind; x: number; y: number; r: number; mini: boolean; label: Placed }
/** The ring that is unfolded (one at a time). */
export interface CardRingOpen { who: string; kind: CardRingKind }
export interface CardRelationsLayout { nodes: CardRelationsNode[]; edges: CardRelationsEdge[]; rings: CardRelationsRing[]; step: number; radius: number; compact: boolean; viewBox: [number, number, number, number] }

/** How a label sits: beside the bubble on the right of the circle, under it past 4 o'clock; on as many lines (3 to 0) as the room allows. */
function labelPlace(slot: CardRelationsNode["slot"], angle: number, step: number, compact = false): { side: CardLabelSide; lines: number } {
  if (slot !== "right") return { side: slot, lines: 3 };
  if (angle >= 45) return { side: "below", lines: Math.min(compact ? 1 : 2, step >= 15 || !step ? 2 : step >= 11 ? 1 : 0) };
  const room = step ? RADIUS * rad(step) * Math.cos(rad(angle)) : 99;
  const lines = room >= 46 ? 3 : room >= 30 ? 2 : room >= 15 ? 1 : 0;
  return { side: "right", lines: compact ? Math.min(1, lines) : lines };   // on a narrow stage the name alone, in a larger type
}

/** The box of a bubble's label on `lines` lines, estimated from the text the party gives (never measured): the room of what changes live is
 * reserved (« ● actif », the third line), so that the box does not move when it changes. Nothing for a label with no line. */
function labelBox(n: { slot: CardRelationsNode["slot"]; x: number; y: number; r: number; label: { side: CardLabelSide } }, p: CardRelationParty | undefined, lines: number, compact: boolean): Box {
  const f = compact ? 17 / 12.5 : 1, ascent = 11 * f, pitch = EST.line;
  if (n.slot === "centre") return { x: -125, y: n.r + 6, w: 250, h: 36 };
  const persona = p ? cardPartyPersona(p) || p.role : "";
  const first = n.slot === "top" ? (p?.key === DIRECTOR ? textWidth(9, EST.bold) : textWidth((p?.name.length ?? 0) + 3 + persona.length, EST.bold))
    : textWidth(p?.name.length ?? 0, EST.bold) * f + textWidth(EST.mark, EST.mono) * f + 6;
  const second = n.slot === "top" ? textWidth(EST.second, EST.regular) : textWidth(persona.length, EST.regular) * f;
  const third = n.slot === "top" ? textWidth(8, EST.mono) : textWidth(EST.third, EST.mono) * f;
  const w = Math.max(...[first, second, third].slice(0, lines)) + 2;
  const h = (lines - 1) * pitch + ascent + 5;
  if (n.label.side === "top") return { x: n.x - w / 2, y: n.y - n.r - 10 - (lines - 1) * pitch - ascent, w, h };
  if (n.label.side === "below") return { x: n.x - w / 2, y: n.y + n.r + 15 - ascent, w, h: h + 7 };   // 15 at rest, 22 while it runs
  return { x: n.x + n.r + 9, y: n.y + 4 - ((lines - 1) / 2) * pitch - ascent, w, h };
}

/** The label of a centre ring, beside it: Artefacts on the right of its ring, the others on the left. */
function centreLabel(kind: CardRingKind, g: { x: number; y: number; r: number }, compact: boolean): Placed {
  const start = kind === "artifacts", dx = start ? g.r + 8 : -g.r - 8, w = Math.max(textWidth(EST.words[kind] + 2, EST.bold), compact ? 0 : textWidth(EST.summary, EST.mono));
  return { dx, dy: -3, anchor: start ? "start" : "end", box: { x: g.x + (start ? dx : dx - w), y: g.y - 14, w, h: compact ? 18 : 30 } };
}

const TAG_AT = 0.58, TAG_CHARS = 18, TAG_CHAR_W = 6.1, TAG_CHAR_W_COMPACT = 7.8, TAG_PAD = 18;  // the text is 10px on the desktop, 13px in compact (card.css): 0.6 em a character
/** The pill a line carries, 58% of the way to the bubble (at the middle a slanting line bites the centre's label): « steward · <post> » for a steward, « hors handler » for a
 * lateral exchange, none else. Its width follows its text; a post name longer than 18 characters is cut with an ellipsis, the whole in `full`. */
function lineTag(p: CardRelationParty | undefined, e: CardRelationsEdge, tongue: Tongue, compact: boolean): CardRelationsTag | undefined {
  const { t } = tongue, post = p?.kind === "steward" ? cardStewardPost(p, tongue) : "";
  if (!post && !e.lateral) return undefined;
  const full = post ? t("card.relations.postTag", { post }) : t("card.relations.offHandlerTag");
  const text = post && post.length > TAG_CHARS ? t("card.relations.postTag", { post: `${post.slice(0, TAG_CHARS - 1)}…` }) : full;
  return { text, full, kind: post ? "post" : "off", x: e.x1 + TAG_AT * (e.x2 - e.x1), y: e.y1 + TAG_AT * (e.y2 - e.y1), w: Math.round(text.length * (compact ? TAG_CHAR_W_COMPACT : TAG_CHAR_W) + TAG_PAD) };
}

let remembered: { key: string; placed: RingsPlaced } | null = null;

/** The star around `centre`, for a drawing `width` px wide (narrower than 600: the compact one). The step between two bubbles is 30° up to
 * 6, then the arc closes so that all fit between 1 and 6 o'clock, and the bubbles shrink if the chord runs short. The rings of the
 * delegations are placed by `placeRings`, never according to `selected`: uniform outside the star on desktop, adjusted near the axis in compact. */
export function cardRelationsLayout(r: CardRelationsRead, centre: string, width: number, selected: string | null = null, tongue?: Tongue): CardRelationsLayout {
  const { top, right } = cardRelationsAround(r, centre);
  const compact = width > 0 && width < COMPACT_BELOW, R = compact ? RADIUS_COMPACT : RADIUS;
  const dearest = Math.max(0.01, ...r.parties.map((p) => p.cost_usd));
  const radius = (p: CardRelationParty) => (p.key === DIRECTOR ? 24 : (compact ? 20 : 18) + (compact ? 12 : 14) * Math.sqrt(p.cost_usd / dearest));
  const on = (a: number) => ({ x: R * Math.cos(rad(a)), y: R * Math.sin(rad(a)) });
  const n = right.length;
  const step = n > 1 ? Math.min(STEP_MAX, (ARC_TO - ARC_FROM) / (n - 1)) : 0;
  const biggest = Math.max(1, ...right.map(radius));
  const shrink = n > 1 ? Math.min(1, (2 * R * Math.sin(rad(step) / 2) - 8) / (2 * biggest)) : 1;
  const nodes: CardRelationsNode[] = [];
  const add = (key: string, slot: CardRelationsNode["slot"], at: { x: number; y: number }, r0: number, angle: number, steps: number) => {
    const p = party(r, key), node = { key, slot, ...at, r: r0, label: { ...labelPlace(slot, angle, steps, compact), box: { x: 0, y: 0, w: 0, h: 0 } } };
    node.label.box = labelBox(node, p, node.label.lines, compact);
    nodes.push(node);
  };
  add(centre, "centre", { x: 0, y: 0 }, compact ? 40 : 44, 0, 0);
  if (top) add(top.key, "top", on(-90), radius(top), -90, 0);
  right.forEach((p, i) => { const angle = ARC_FROM + i * step; add(p.key, "right", on(angle), radius(p) * shrink, angle, step); });
  const volume = (k: string) => { const c = cardExchangeCounts(r, centre, k); return c.down + c.up; };
  const busiest = Math.max(1, ...nodes.slice(1).map((p) => volume(p.key)));
  const rim = (a: CardRelationsNode, b: CardRelationsNode) => {
    const dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy) || 1;
    return { x1: a.x + (dx * a.r) / d, y1: a.y + (dy * a.r) / d, x2: b.x - (dx * (b.r + 2)) / d, y2: b.y - (dy * (b.r + 2)) / d };
  };
  const centreRuns = cardPartyState(party(r, centre) ?? ({ states: [] } as never)) === "running";
  const edges = nodes.slice(1).map((p): CardRelationsEdge => ({
    key: p.key, ...rim(nodes[0]!, p), width: 1 + 3.5 * Math.sqrt(volume(p.key) / busiest),
    live: cardPartyState(party(r, p.key) ?? ({ states: [] } as never)) === "running" || (centreRuns && p.slot === "top"),
    lateral: (exchangeOf(r, centre, p.key)?.lateral ?? 0) > 0,
  }));
  if (tongue) for (const e of edges) { const tag = lineTag(party(r, e.key), e, tongue, compact); if (tag) e.tag = tag; }
  // The centre's rings on the circle: MCP at 9 o'clock, Tools at 10, Skills at 11 and Artefacts at 8.
  const rings: CardRelationsRing[] = [];
  const ringR = compact ? 28 : 30;
  const circle = (kind: CardRingKind, a: number, who: string) => { const at = on(a), g = { ...at, r: ringR }; rings.push({ who, kind, ...at, r: ringR, mini: false, label: centreLabel(kind, g, compact) }); };
  for (const [kind, a] of [["tools", -150], ["skills", -120], ["mcp", -180]] as [CardInstrumentKind, number][]) circle(kind, a, centre);
  if (party(r, centre)?.kind === "assignment") circle("artifacts", 150, centre);
  const chosen = nodes.find((x) => x.slot !== "centre" && x.key === selected && x.key !== DIRECTOR);
  const ringed = nodes.filter((x) => x.slot !== "centre" && x.key !== DIRECTOR);
  // What a ring and a label of a bubble must not touch: the discs and what is pinned to them, the labels of the star's centre and of
  // the Director, its rings and their labels, the links.
  let placed: RingsPlaced;
  {
    const fixed: Obstacle[] = [], column = trayColumn(compact);
    for (const x of nodes) {
      const p = party(r, x.key), d = x.r * 0.74;
      fixed.push({ t: "c", x: x.x, y: x.y, r: x.r + (p && cardPartyState(p) === "running" ? 5 : 0) + (x.slot === "centre" ? 7 : 0), who: x.key });
      for (let k = 1; k <= Math.max(0, Math.min(2, (p?.missions ?? []).length - 1)); k++) fixed.push({ t: "c", x: x.x - 5 * k, y: x.y + 5 * k, r: x.r, who: x.key });
      if (p?.entered) fixed.push({ t: "c", x: x.x + d, y: x.y - d, r: 9, who: x.key });
      if (p && cardPartyState(p) === "done") fixed.push({ t: "c", x: x.x + d, y: x.y + d, r: 8, who: x.key });
      // the badge of sessions: « 5 sessions », or « 2 missions · 5 sessions » for a stacked bubble (the room of the figure is kept, not the badge's absence)
      const badge = p && (p.missions ?? []).length > 1 ? EST.badgeLong : p && p.sessions > 1 ? EST.badge : 0;
      if (badge) { const w = badge * 6 + 24; fixed.push({ t: "r", x: x.x - 0.5 * x.r - w / 2, y: x.y - x.r - 17, w, h: 18, who: x.key }); }
      if (x.slot === "top" && x.key !== DIRECTOR) fixed.push({ t: "r", x: x.x + x.r + 44 - 38, y: x.y - 9, w: 76, h: 18, who: x.key });
      if ((x.slot === "centre" || x.key === DIRECTOR) && x.label.lines) fixed.push({ t: "r", ...x.label.box, who: x.key, label: true });
    }
    for (const g of rings) { fixed.push({ t: "c", x: g.x, y: g.y, r: g.r }, { t: "r", ...g.label.box }); }
    for (const [i, e] of edges.entries()) fixed.push({ t: "s", ...e, w: e.width + 2, who: nodes[i + 1]!.key });
    const subjects: RingSubject[] = ringed.map((x) => ({
      key: x.key, x: x.x, y: x.y, r: x.r, full: x.label.lines ? x.label.box : null,
      short: x.label.lines ? (x.slot === "top" ? x.label.box : labelBox(x, party(r, x.key), 1, compact)) : null,   // the top label stays on its 3 lines
    }));
    const sizes = Object.fromEntries(subjects.map((s) => [s.key, s.full ? { w: s.full.w, h: s.full.h } : undefined]));
    const key = JSON.stringify([R, subjects, fixed]);
    if (remembered?.key !== key) remembered = { key, placed: placeRings(R, subjects, sizes, fixed, { x: column.x, y: -1000, w: column.w, h: 3000 }, compact) };
    placed = remembered.placed;
  }
  // The frame is read before the choice moves any label, so that it does not change with it.
  const [fx0, top0, fx1, bottom0] = compact ? [-295, -290, 395, 300] : [-515, -340, 590, 345];
  let y0 = top0, y1 = bottom0, x0 = fx0, x1 = fx1;
  for (const p of nodes) {
    y1 = Math.max(y1, p.y + p.r + (p.slot === "centre" ? 70 : p.label.side === "below" ? 60 : 26));
    y0 = Math.min(y0, p.y - p.r - (p.slot === "top" ? 56 : 14));
  }
  if (placed.extent) { x0 = Math.min(x0, placed.extent.x); y0 = Math.min(y0, placed.extent.y); x1 = Math.max(x1, placed.extent.x + placed.extent.w); y1 = Math.max(y1, placed.extent.y + placed.extent.h); }
  {
    // With a bubble chosen the others keep their name; on desktop its label is moved inside the star's circle.
    for (const x of nodes) {
      if (compact || x.slot !== "right" || x.key === chosen?.key || !chosen || x.label.lines < 2) continue;
      x.label = { ...x.label, lines: 1, box: labelBox(x, party(r, x.key), 1, compact) };
    }
    const moved = !compact && chosen && placed.inside[chosen.key];
    if (chosen && moved && chosen.label.lines) {
      const f = 11, anchor = moved.anchor, bx = moved.box;
      chosen.label = { ...chosen.label, side: "inside", box: bx, place: { dx: (anchor === "end" ? bx.x + bx.w - 1 : anchor === "start" ? bx.x + 1 : bx.x + bx.w / 2) - chosen.x, dy: bx.y + f - chosen.y, anchor } };
    }
    for (const x of ringed) {
      const set = placed.sets[x.key] ?? [];
      const mine = x.key === chosen?.key;
      for (const kind of ["tools", "skills", "mcp"] as CardInstrumentKind[]) {
        const m = set.find((s) => s.kind === kind);
        if (mine && m) rings.push({ who: x.key, kind, x: m.x, y: m.y, r: RM, mini: true, label: m.label });
      }
    }
    for (const x of ringed) {
      const m = (placed.sets[x.key] ?? []).find((s) => s.kind === "artifacts");
      if (m && party(r, x.key)?.kind === "assignment") rings.push({ who: x.key, kind: "artifacts", x: m.x, y: m.y, r: RM, mini: true, label: m.label });
    }
  }
  return { nodes, edges, rings, step, radius: R, compact, viewBox: [x0, y0, x1 - x0, y1 - y0] };
}

// ---------------------------------------------------------------- what a bubble says

/** What a party cost, as its bubble says it: a steward's cost is its card runs that served only the card, so when others are counted apart (shared with the
 * board's other work, or unpriced) it reads « $0.41 + sur le board », and « sur le board » alone when all of them are. */
export const cardPartyCost = (p: CardRelationParty, { t }: Tongue): string =>
  p.kind !== "steward" || !p.board_runs ? usd(p.cost_usd) : p.board_runs >= p.runs.length ? t("card.relations.onBoard") : `${usd(p.cost_usd)} + ${t("card.relations.onBoard")}`;
/** The post a steward holds, as a person reads it: the state's label (its id when the board no longer names it), « tâche » for a task steward. */
export const cardStewardPost = (p: CardRelationParty, { t }: Tongue): string => (p.post === "watch" ? t("card.relations.postWatch") : p.post_name || p.post.replace(/^stage:/, ""));

/** The line that says a party is a steward, for the tooltip and the screen reader: « steward du board · landing »; none for another party. */
export const cardPartyPost = (p: CardRelationParty, tongue: Tongue): string => (p.kind === "steward" ? tongue.t("card.relations.stewardContact", { post: cardStewardPost(p, tongue) }) : "");

/** The persona to say beside a party's name: none when the name (a label that already begins with its agent) says it. */
export function cardPartyPersona(p: CardRelationParty): string {
  return p.persona && !p.name.includes(p.persona) ? p.persona : "";
}

/** The lines of a bubble's label, from the most to the least important; the layout says how many fit (`label.lines`). */
export function cardRelationsLabel(r: CardRelationsRead, centre: string, key: string, zone: string, tongue: Tongue): string[] {
  const { t } = tongue;
  const p = party(r, key);
  if (!p) return [];
  const { down, up } = cardExchangeCounts(r, centre, key);
  const talk = `↓${down} ↑${up}`;
  if (key === centre) return [`${p.name}${cardPartyPersona(p) ? ` · ${cardPartyPersona(p)}` : ""}`, `${t("card.relations.runs", { n: p.runs.length })} · ${cardPartyCost(p, tongue)}`];
  if (p.kind === "other") return [p.name, t("card.relations.outside"), talk];
  if (key === DIRECTOR) return [t("card.relations.director"), t("card.relations.createsCard", { time: hour(r.start, zone) }), talk];
  if (key === cardRelationsAround(r, centre).top?.key) return [`${p.name} · ${cardPartyPersona(p) || p.role}`, t("card.relations.startedIt", { time: hour(exchangeOf(r, centre, key)?.first_at ?? p.first_at, zone) }), talk];
  const first = p.runs[0], last = p.runs.at(-1);
  const span = first ? `${hour(first.started_at, zone)}–${last?.ended_at ? hour(last.ended_at, zone) : ""}` : "";
  return [p.name, cardPartyPersona(p) || p.role, `${span} · ${talk} · ${cardPartyCost(p, tongue)}`];
}

/** What a screen reader hears of a bubble, whole. */
export function cardRelationsAria(r: CardRelationsRead, centre: string, key: string, tongue: Tongue): string {
  const { t, label } = tongue, p = party(r, key);
  if (!p) return "";
  const { down, up } = cardExchangeCounts(r, centre, key);
  const stateKey = CARD_STATE_WORD[cardPartyState(p)];
  const bits = [p.name, key === centre ? t("card.relations.atCentre") : "", cardPartyPersona(p), cardPartyPost(p, tongue), p.entered ? t("card.relations.enteredN", { n: p.entered }) : "", stateKey ? label(stateKey) : "", key === centre ? "" : `↓${down} ↑${up}`];
  return `${bits.filter(Boolean).join(", ")}. ${key === centre ? t("card.relations.spaceSummary") : t("card.relations.spaceExchange")}`;
}

// ---------------------------------------------------------------- an exchange, for the panel

/** The keys with whom the centre has an exchange to show, in the order of the star (the one on top, then the right). */
export function cardRelationsPartners(r: CardRelationsRead, centre: string): string[] {
  const { top, right } = cardRelationsAround(r, centre);
  return [top, ...right].flatMap((p) => (p && exchangeOf(r, centre, p.key) ? [p.key] : []));
}

/** The next (`by` 1) or the previous (-1) exchange of the centre, turning round. */
export function cardRelationsStep(r: CardRelationsRead, centre: string, key: string, by: number): string | null {
  const keys = cardRelationsPartners(r, centre), i = keys.indexOf(key);
  return keys.length && i >= 0 ? keys[(i + by + keys.length) % keys.length]! : null;
}

/** The exchange of the centre with `key`, word for word, as the panel of an exchange draws it; null when they said nothing to each other.
 * ↓ goes from the party above (the Director, the owner) to the other, ↑ comes back; a journal line is what the card's handler
 * wrote to the Director. Times are read in `zone`. */
export function cardExchangeView(r: CardRelationsRead, centre: string, key: string, zone: string, now: number | undefined, tongue: Tongue): PairView | null {
  const { t } = tongue;
  const x = exchangeOf(r, centre, key);
  const index = cardRelationsPartners(r, centre).indexOf(key);
  if (!x || index < 0) return null;
  const said = new Map(r.messages.map((m) => [m.id, m])), hues = cardHues(r);
  const items = x.messages.flatMap((id): ItemView[] => {
    const m = said.get(id);
    if (!m) return [];
    const down = m.sender === x.a, journal = m.kind === "journal";
    const outside = [x.a, x.b].some((k) => party(r, k)?.kind === "other" || party(r, k)?.kind === "steward");   // neither an order nor a report: a message
    const nature = journal ? t("card.relations.nature.journal") : x.a === DIRECTOR || outside ? t("card.relations.nature.message") : down ? t("card.relations.nature.order") : t("card.relations.nature.report");
    const waited = m.delivered_at ? minutes(m.at, m.delivered_at) : 0;
    const wait = m.delivered_at === null ? (now === undefined ? t("card.relations.waiting") : t("card.relations.waitingFor", { min: minutes(m.at, now) })) : waited >= 2 ? t("card.relations.readAt", { time: hour(m.delivered_at, zone), min: waited }) : "";
    return [{
      id: m.id, kind: journal ? "journal" : "msg", dir: down ? "↓" : "↑", time: hour(m.at, zone), wait, pending: m.delivered_at === null,
      route: `${m.sender_name} → ${journal ? `${t("card.relations.nature.journal")}${m.label ? ` · ${m.label}` : ""}` : m.to_name}${m.run ? ` · run ${m.run}` : ""} · ${nature}`,
      hue: cardPartyHue(party(r, m.sender), hues), body: m.text, ...(m.preamble ? { brief: { label: t("card.relations.birthBrief"), text: m.preamble } } : {}),
    }];
  });
  const other = party(r, x.a === centre ? x.b : x.a);
  const what = x.a === DIRECTOR ? t("card.relations.director") : other?.kind === "other" ? t("card.relations.outsideContact") : other?.kind === "steward" ? t("card.relations.stewardContact", { post: cardStewardPost(other, tongue) }) : t("card.relations.delegation");
  const entered = other?.entered ? ` · ${t("card.relations.enteredAt", { n: other.entered, time: hour(other.first_at, zone) })}` : "";
  return { index, total: cardRelationsPartners(r, centre).length, kind: x.a === DIRECTOR ? "director" : "link", title: `${x.a_name} ⇄ ${x.b_name}`, what, summary: `${what} · ↓${x.down} ↑${x.up}${entered}`, items };
}

// ---------------------------------------------------------------- off the handler

/** A contact beyond the handler as a line says it: who wrote (`from`, its name; `by` its key), to whom (`to_name`, `to` its key), what, and the
 * exchange it opens (`pair`). */
export interface CardOffHandler { id: string; at: string; from: string; by: string; to: string; to_name: string; text: string; pair: string }
/** The messages sent beyond their handler (the brick's `lateral`, never inferred here) by the centre or a party under it, in the reading's order. */
export function cardOffHandler(r: CardRelationsRead, centre: string): CardOffHandler[] {
  const under = new Set([centre]);
  for (let grew = true; grew;) {
    grew = false;
    for (const p of r.parties) if (!under.has(p.key) && p.kind === "assignment" && under.has(p.owner)) { under.add(p.key); grew = true; }
  }
  const of = new Map(r.exchanges.flatMap((x) => x.messages.map((id) => [id, x] as const)));
  return r.messages.flatMap((m) => {
    const x = of.get(m.id);
    return m.lateral && x && under.has(m.sender) ? [{ id: m.id, at: m.at, from: m.sender_name, by: m.sender, to: m.to, to_name: m.to_name, text: m.text, pair: cardPairKey(x.a, x.b) }] : [];
  });
}

// ---------------------------------------------------------------- tools and skills

const KIND_WORD: Record<CardInstrumentKind, { one: MessageKey; use: MessageKey }> = {
  tools: { one: tk("card.relations.tools"), use: tk("card.relations.calls") }, skills: { one: tk("card.relations.skills"), use: tk("card.relations.activations") },
  mcp: { one: tk("card.relations.servers"), use: tk("card.relations.calls") },
};
const held = (read: CardInstrumentsRead, kind: CardInstrumentKind) => (kind === "tools" ? read.tools : kind === "skills" ? read.skills : read.connectors);
const MCP_EMPTY: Record<string, MessageKey> = { none: tk("card.relations.mcpNone"), unused: tk("card.relations.mcpUnused"), unreadable: tk("card.relations.mcpUnreadable") };

/** What a ring says under its name: « 1 outil · 48 appels », « aucun », « illisibles », or « se lit… » while the reading is awaited. MCP says its calls,
 * its servers and « k en échec », or which of its three empty states it is in; `replay`, on a trace whose MCP calls are not all stamped, « MCP : total final ». */
export function cardInstrumentsSummary(read: CardInstrumentsRead | undefined, kind: CardInstrumentKind, { t, label }: Tongue, replay = false): string {
  if (!read) return t("card.relations.reading");
  if (kind === "mcp") {
    if (read.servers_of_board) {   // a steward's servers: the status of the latest `init` read, which is the board's, not the card's
      const used = read.mcp === "used" ? [label(KIND_WORD.mcp.use, { n: read.connectors.reduce((n, c) => n + c.calls, 0) }), label(KIND_WORD.mcp.one, { n: read.connectors.filter((c) => c.calls).length })] : [];
      return [...used, t("card.relations.onBoard")].join(" · ");
    }
    if (read.mcp !== "used") return MCP_EMPTY[read.mcp] ? label(MCP_EMPTY[read.mcp]!) : "";
    if (replay && !read.mcp_timed) return t("card.relations.mcpFinalTotal");
    const failing = read.connectors.filter((c) => c.failing).length, served = read.connectors.filter((c) => c.calls).length;
    return [label(KIND_WORD.mcp.use, { n: read.connectors.reduce((n, c) => n + c.calls, 0) }), label(KIND_WORD.mcp.one, { n: served }), ...(failing ? [t("card.relations.failing", { n: failing })] : [])].join(" · ");
  }
  const list = held(read, kind) as { uses: number }[], w = KIND_WORD[kind];
  if (!list.length) return onBoard(read.readable ? t("card.relations.none") : t("card.relations.unreadable"), read, t);
  return onBoard(`${label(w.one, { n: list.length })} · ${label(w.use, { n: list.reduce((n, x) => n + x.uses, 0) })}`, read, t);
}
/** A steward's tools and skills are those of its card runs alone: « + sur le board » says its shared runs are not in them. */
const onBoard = (said: string, read: CardInstrumentsRead, t: Tongue["t"]) => (read.board_runs ? `${said} + ${t("card.relations.onBoard")}` : said);

/** The sentence of an open ring that has nothing to list: being read, unreadable, no tool called, no skill activated by `name`; "" when there is something. */
export function cardInstrumentsEmpty(read: CardInstrumentsRead | undefined, kind: CardInstrumentKind, name: string, { t, label }: Tongue): string {
  const tools = kind === "tools";
  if (!read) return kind === "mcp" ? t("card.relations.mcpReading") : tools ? t("card.relations.toolsReading") : t("card.relations.skillsReading");
  if (kind === "mcp") return read.mcp === "used" ? "" : read.servers_of_board ? t("card.relations.onBoard") : MCP_EMPTY[read.mcp] ? label(MCP_EMPTY[read.mcp]!) : "";
  if (held(read, kind).length) return "";
  if (!read.readable) return onBoard(tools ? t("card.relations.toolsUnreadable") : t("card.relations.skillsUnreadable"), read, t);
  return onBoard(tools ? t("card.relations.noToolCalled") : t("card.relations.noSkillBy", { name }), read, t);
}

/** What the Artefacts ring says under its name: « 2 types · 3 dépôts », « aucun » when nothing was deposited. */
export function cardArtifactsSummary(p: CardRelationParty, { t, label }: Tongue, shown?: number): string {
  const n = shown ?? (p.artifacts ?? []).reduce((k, a) => k + a.deposits.length, 0);
  return n ? `${label(tk("card.relations.types"), { n: p.artifacts.length })} · ${label(tk("card.relations.deposits"), { n })}` : t("card.relations.none");
}
/** The pills of the Artefacts ring: « <label> v<version> » per type, in the order of the first deposit; `art:<type>` is what a click asks for. */
export function cardArtifactRows(p: CardRelationParty): CardInstrumentRow[] {
  const list = p.artifacts ?? [], most = Math.max(1, ...list.map((a) => a.deposits.length));
  return list.map((a) => ({ id: `art:${a.type}`, label: `${a.label} v${a.version}`, n: a.deposits.length, frac: a.deposits.length / most, sub: false, icon: "artifacts" as const }));
}

export interface CardInstrumentRow { id: string; label: string; n: number; frac: number; sub: boolean; icon?: "tools" | "skills" | "agent" | "mcp" | "artifacts"; tone?: "unused" | "bad"; empty?: boolean }
const COMMANDS_SHOWN = 8;

/** The pills of an open ring, in the order read (most used first): a pill per tool with its share of the busiest, a pill per command
 * under `Bash` (8 at most, then « + n autres »), `Agent` with its own icon; a pill per skill. */
export function cardInstrumentRows(read: CardInstrumentsRead | undefined, kind: CardInstrumentKind, { t, label }: Tongue): CardInstrumentRow[] {
  if (!read) return [];
  if (kind === "mcp") return mcpRows(read, t);
  const list = held(read, kind) as { name: string; uses: number }[], most = Math.max(1, ...list.map((x) => x.uses));
  // a steward's shared runs close the column, on a pill that is no button
  const board: CardInstrumentRow[] = read.board_runs ? [{ id: "board", label: label(tk("card.relations.boardRuns"), { n: read.board_runs }), n: read.board_runs, frac: 0, sub: false, empty: true }] : [];
  return [...list.flatMap((x): CardInstrumentRow[] => {
    const tool = x as { name: string; uses: number; commands?: { name: string; uses: number }[] };
    const head: CardInstrumentRow = { id: `${kind === "tools" ? "tool" : "skill"}:${x.name}`, label: x.name, n: x.uses, frac: x.uses / most, sub: false, icon: kind === "skills" ? "skills" : x.name === "Agent" ? "agent" : "tools" };
    const commands = x.name === "Bash" ? tool.commands ?? [] : [];
    const rest = commands.slice(COMMANDS_SHOWN);
    return [
      head,
      ...commands.slice(0, COMMANDS_SHOWN).map((c): CardInstrumentRow => ({ id: `cmd:${c.name}`, label: c.name, n: c.uses, frac: c.uses / x.uses, sub: true })),
      ...(rest.length ? [{ id: "tool:Bash", label: t("card.relations.others", { n: rest.length }), n: rest.reduce((n, c) => n + c.uses, 0), frac: 0, sub: true }] : []),
    ];
  }), ...board];
}

/** The MCP pills: a pill per server (the most called first, as read) with its tools under it; a server never called is grey, a failing one bad. */
function mcpRows(read: CardInstrumentsRead, t: Tongue["t"]): CardInstrumentRow[] {
  const most = Math.max(1, ...read.connectors.map((c) => c.calls));
  return read.connectors.flatMap((c): CardInstrumentRow[] => {
    const ours = !read.servers_of_board;   // a steward's: the status is the board's, said as such
    const tone = ours && c.failing ? "bad" : ours && !c.calls ? "unused" : undefined;
    const word = !ours ? ` · ${t("card.relations.onBoard")}` : c.failing ? ` · ${t("card.relations.failingOne")}` : c.calls ? "" : ` · ${t("card.relations.unused")}`;
    return [
      { id: `srv:${c.name}`, label: `${c.name}${word}`, n: c.calls, frac: c.calls / most, sub: false, icon: "mcp", ...(tone ? { tone } : {}) },
      ...c.tools.map((x): CardInstrumentRow => ({ id: `srv:${c.name}:${x.name}`, label: x.name, n: x.uses, frac: x.uses / c.calls, sub: true, ...(c.failing && ours ? { tone: "bad" as const } : {}) })),
    ];
  });
}

export interface CardRelationsTray { head: { label: string; x: number; y: number }; rows: (CardInstrumentRow & { x: number; y: number; w: number })[]; bottom: number }
/** The column of an open ring, on the left: its head, then its pills from top to bottom, the commands of Bash indented. A delegate's column
 * starts at its own height. Nothing open: no rows. `bottom` is the lowest pill, for the drawing to leave room. */
export function cardRelationsTray(layout: CardRelationsLayout, open: CardRingOpen | null, rows: CardInstrumentRow[], head: string): CardRelationsTray {
  const { x: x0, w } = trayColumn(layout.compact);
  if (!open) return { head: { label: "", x: x0, y: 0 }, rows: [], bottom: 0 };
  const anchor = layout.nodes.find((n) => n.key === open.who && n.slot !== "centre");
  const art = layout.rings.find((g) => g.kind === "artifacts" && !g.mini);   // compact: the column starts under the centre's Artefacts ring
  const base = layout.compact ? Math.max(128, (art ? art.y + art.r : 0) + 26) : (layout.rings[0]?.y ?? 0) + 66;
  let y = anchor ? Math.max(base, anchor.y - 30) : base;
  const label = { label: head, x: x0, y: y - 6 };
  y += 20;
  const placed = rows.map((row, i) => {
    const out = { ...row, x: row.sub ? x0 + 28 : x0, w: row.sub ? w - 28 : w, y };
    y += row.sub ? 26 : 33;
    if (row.sub && !rows[i + 1]?.sub) y += 8;
    return out;
  });
  return { head: label, rows: placed, bottom: placed.at(-1)?.y ?? label.y };
}

// ---------------------------------------------------------------- the replay

const stamp = (iso: string | null | undefined) => (iso ? Date.parse(iso) : NaN);

/** The card as it stood at `t` (ms), in the very shape of the reading, so that the star draws it unchanged: a party is there from its first
 * exchange (the Director, the handler and `keep` always), its state is the last step of its function up to `t`, its runs the ones begun
 * (one not over yet is running), the messages and exchanges what precedes `t`, and so ↓↑. No rule of state is here: the brick's `states` say. */
export function cardRelationsAt(r: CardRelationsRead, t: number, keep = ""): CardRelationsRead {
  const said = r.messages.filter((m) => stamp(m.at) <= t), ids = new Set(said.map((m) => m.id)), by = new Map(r.messages.map((m) => [m.id, m]));
  const there = (p: CardRelationParty) => p.key === DIRECTOR || p.key === r.root || p.key === keep || stamp(p.first_at) <= t;
  const exchanges = r.exchanges.flatMap((x) => {
    const own = x.messages.filter((id) => ids.has(id));
    if (!own.length) return [];
    const down = own.filter((id) => by.get(id)?.sender === x.a).length;
    return [{ ...x, messages: own, down, up: own.length - down, last_at: by.get(own.at(-1)!)?.at ?? x.last_at }];
  });
  const parties = r.parties.filter(there).map((p) => ({
    ...p,
    artifacts: (p.artifacts ?? []).flatMap((a) => {
      const own = a.deposits.filter((id) => ids.has(id)), last = by.get(own.at(-1) ?? "");
      return last ? [{ ...a, deposits: own, version: last.version ?? a.version }] : [];
    }),
    states: p.states.filter((s) => stamp(s.at) <= t),
    missions: (p.missions ?? []).map((m) => ({ ...m, states: m.states.filter((s) => stamp(s.at) <= t) })),
    runs: p.runs.filter((x) => stamp(x.started_at) <= t).map((x) => (stamp(x.ended_at) > t ? { ...x, status: "running", ended_at: null } : x)),
  }));
  return { ...r, live: r.live && t >= stamp(r.end), parties, messages: said, exchanges };
}

/** What a party had used by `t`: the calls and the activations that precede it, the uses recounted (and Bash's commands). */
export function cardInstrumentsAt(read: CardInstrumentsRead, t: number): CardInstrumentsRead {
  const tools = read.tools.flatMap((x) => {
    const calls = x.calls.filter((c) => stamp(c.at) <= t);
    if (!calls.length) return [];
    const commands = new Map<string, number>();
    for (const c of calls) if (c.command) commands.set(c.command, (commands.get(c.command) ?? 0) + 1);
    return [{ ...x, calls, uses: calls.length, commands: [...commands].map(([name, uses]) => ({ name, uses })).sort((a, b) => b.uses - a.uses) }];
  }).sort((a, b) => b.uses - a.uses);
  const skills = read.skills.flatMap((s) => { const at = s.at.filter((a) => stamp(a) <= t); return at.length ? [{ ...s, at, uses: at.length }] : []; });
  if (!read.mcp_timed) return { ...read, tools, skills };   // a call without a stamp of its own: the totals at any cursor
  const connectors = read.connectors.map((c) => {
    const served = c.tools.flatMap((x) => { const calls = x.calls.filter((k) => stamp(k.at) <= t); return calls.length ? [{ ...x, calls, uses: calls.length }] : []; }).sort((a, b) => b.uses - a.uses);
    return { ...c, tools: served, calls: served.reduce((n, x) => n + x.uses, 0) };
  }).sort((a, b) => Number(a.calls === 0) - Number(b.calls === 0) || b.calls - a.calls || a.name.localeCompare(b.name));
  return { ...read, tools, skills, connectors };
}

/** The runs begun after `t0` and up to `t1`, in time order, each with who set it off (`by`): the sign the star makes of them. Going back: none. */
export function cardActivations(r: CardRelationsRead, t0: number, t1: number): { key: string; by: string }[] {
  if (t1 <= t0) return [];
  return r.parties.flatMap((p) => p.runs.filter((x) => stamp(x.started_at) > t0 && stamp(x.started_at) <= t1).map((x) => ({ key: p.key, by: x.by, at: stamp(x.started_at) })))
    .sort((a, b) => a.at - b.at).map(({ key, by }) => ({ key, by }));
}

/** The deposits made after `t0` and up to `t1`, in time order, each with the party that made it and the type: the sign the star makes of them. Going back: none. */
export function cardDeposits(r: CardRelationsRead, t0: number, t1: number): { key: string; type: string; id: string }[] {
  if (t1 <= t0) return [];
  return r.messages.filter((m) => m.kind === "deposit" && stamp(m.at) > t0 && stamp(m.at) <= t1).map((m) => ({ key: m.sender, type: m.artifact ?? "", id: m.id }));
}

export interface CardFriezeMark { x: number; lateral: boolean }
export interface CardFriezeTick { key: string; n: number; name: string; hue: string; at: number; x: number; row: number }
export interface CardFriezeDeposit { key: string; hue: string; x: number; at: number; title: string }
export interface CardFrieze { start: number; end: number; marks: CardFriezeMark[]; deposits: CardFriezeDeposit[]; ticks: CardFriezeTick[] }
const TOUCH = 2.2;   // % of the frieze under which two rings touch
/** The frieze of a card, from its creation to `end` (ms): the place (in %) of each message, and a ring per entry (one whose first exchange has
 * no date has none), numbered, stacked on a row above when it touches the one before. */
export function cardFrieze(r: CardRelationsRead, end: number): CardFrieze {
  const start = stamp(r.start), span = Math.max(1, end - start), place = (t: number) => Math.max(0, Math.min(100, ((t - start) / span) * 100));
  let before = -99, row = 0;
  const hues = cardHues(r);
  const ticks = r.parties.filter((p) => p.entered > 0 && Number.isFinite(stamp(p.first_at))).sort((a, b) => a.entered - b.entered).map((p): CardFriezeTick => {
    const x = place(stamp(p.first_at));
    row = x - before < TOUCH ? row + 1 : 0;
    before = x;
    return { key: p.key, n: p.entered, name: p.name, hue: cardPartyHue(p, hues), at: stamp(p.first_at), x, row };
  });
  const deposits = r.messages.filter((m) => m.kind === "deposit").map((m): CardFriezeDeposit => ({ key: m.sender, hue: cardPartyHue(party(r, m.sender), hues), x: place(stamp(m.at)), at: stamp(m.at), title: `${m.sender_name} · ${m.label} v${m.version}` }));
  return { start, end, marks: r.messages.filter((m) => m.kind !== "deposit").map((m) => ({ x: place(stamp(m.at)), lateral: !!m.lateral })), deposits, ticks };
}

/** `10:15`, the time of a stamp in ms, in `zone`. */
export const cardClock = (t: number, zone: string) => hour(new Date(t).toISOString(), zone);

/** One step of a glide: each number of `cur` goes a share `k` (0 to 1) of the way to `target`, and lands on it when close; `busy` says it is not there yet. */
export function cardGlideStep(cur: Record<string, number>, target: Record<string, number>, k: number): { next: Record<string, number>; busy: boolean } {
  let busy = false;
  const next = Object.fromEntries(Object.entries(target).map(([p, goal]) => {
    const from = cur[p] ?? goal, d = goal - from;
    if (k >= 1 || Math.abs(d) <= 0.3) return [p, goal];
    busy = true;
    return [p, from + d * k];
  }));
  return { next, busy };
}

/** The session a party's conversation is held in: the one of its latest run. null for the Director, a party nobody knows and one with no run yet. */
export const cardPartySession = (r: CardRelationsRead | null | undefined, key: string | null): string | null =>
  key && key !== DIRECTOR ? r?.parties.find((p) => p.key === key)?.runs.at(-1)?.session ?? null : null;
