// Without Vue or Nuxt. Where a piece stands on a card, said once: the rail, the bars, `[` `]` and « À vous » read it (card 650).
// Which pieces a card must or may be asked is the course's (module Cycle); where they are filed is the group of the card's type.
import { type CardDetail, type CardShelf, cardArtifactPath, cardArtifactHasPage, cardTabPath, CARD_DIFF_TAB } from "./cards.ts";
import { cardTryPrototype } from "./cardForYou.ts";

export type CardPieceState = "awaits" | "decided" | "deposited" | "expected" | "optional";
export type CardPieceLine = {
  type: string; label: string; form: string; version: number; open: number; state: CardPieceState;
  /** What the Director owes it, none when it owes nothing. */
  awaits: "" | "decision" | "answer";
  verdict: { label: string; option: string; green: boolean } | null;
  asked: "" | "optional" | "required"; ask: boolean; require: { state: string; label: string } | null; held: "" | "missing" | "answers" | "feedback";
};
export type CardPieceOffer = { type: string; label: string; form: string };
export type CardPieceGroup = { label: string; lines: CardPieceLine[]; offers: CardPieceOffer[] };
export type CardPieces = { groups: CardPieceGroup[]; at: number | null; count: number; prev: string | null; next: string | null };

export type CardPiecesOf = Pick<CardDetail, "course" | "groups"> & Partial<Pick<CardDetail, "type" | "artifacts_first" | "demands" | "ask_steps" | "held" | "card" | "codes">>;

/** A piece is there if it is deposited or if the course places it: a shelf with neither is a piece the card is spared. Placed with a shelf, a line; without, an offer, unless the card is archived. */
export function cardPieces(d: CardPiecesOf, tab: string): CardPieces {
  const placed = new Map<string, string[]>();   // type → its roles on the course
  const decided = new Map<string, NonNullable<CardPieceLine["verdict"]>>();
  for (const stage of d.course) {
    for (const x of stage.decisions) {
      for (const p of x.pieces) {
        if (p.role === "judged" && x.status === "taken") decided.set(p.type, { label: x.label, option: x.option_label, green: x.green });
      }
    }
    for (const p of [...stage.decisions.flatMap((x) => x.pieces), ...stage.pieces]) placed.set(p.type, [...(placed.get(p.type) ?? []), p.role]);
  }
  const open = !d.card?.archived_at;
  const prototype = cardTryPrototype(d)?.type;
  const line = (s: CardShelf): CardPieceLine => {
    const roles = placed.get(s.type) ?? [];
    const version = s.versions.at(-1)?.n ?? 0;
    const awaits = s.open > 0 || s.type === prototype ? "answer" : s.awaited && s.count > 0 ? "decision" : "";
    // A version nobody judged says nothing of the decision taken on the one before.
    const verdict = s.versions.at(-1)?.decision ? decided.get(s.type) ?? null : null;
    const state: CardPieceState = s.awaited || s.open > 0 ? "awaits" : !s.count ? (roles.some((r) => r === "judged" || r === "entry") ? "expected" : "optional") : verdict ? "decided" : "deposited";
    const of = version ? [] : (d.demands ?? []).filter((x) => x.type === s.type);
    const asked = of.some((x) => x.required) ? "required" : of.length ? "optional" : "";
    const step = asked === "optional" && open ? d.ask_steps?.find((x) => x.demandable.includes(s.type)) : undefined;
    // Why the Gate is shut on this piece, when it is: absent, deposited before the answers (`count` 0) or before the Director's feedback.
    const why = (d.held ?? []).flatMap((x) => x.reasons).find((x) => x.type === s.type && (x.kind === "missing" || x.kind === "stale"));
    const held = !why ? "" : why.kind === "missing" ? "missing" : why.count > 0 ? "feedback" : "answers";
    return { type: s.type, label: s.label, form: s.form, version, open: s.open, state, awaits, verdict, asked, ask: open && !version && !asked, require: step ? { state: step.state, label: step.label } : null, held };
  };

  const declared = d.type?.artifacts ?? [];
  // A board that files no artifact has one plain list: what the domain names a group by then is a state (card 650).
  const flat = d.type?.grouped === false;
  const groups = new Map<string, CardPieceGroup>();
  const group = (of: string) => { const label = flat ? "" : of; return groups.get(label) ?? groups.set(label, { label, lines: [], offers: [] }).get(label)!; };
  for (const a of declared) group(a.group);
  const shelved = new Set<string>();
  for (const g of d.groups) {
    for (const s of g.types) {
      shelved.add(s.type);
      if (s.count > 0 || placed.has(s.type)) group(g.label).lines.push(line(s));
    }
  }
  if (open) for (const a of declared) if (placed.has(a.id) && !shelved.has(a.id)) group(a.group).offers.push({ type: a.id, label: a.label, form: a.form });

  // The type's order, then `[artifacts] first` at the head of each group (both sorts are stable).
  const at = (list: readonly string[], type: string) => { const i = list.indexOf(type); return i < 0 ? list.length : i; };
  const ids = declared.map((a) => a.id), first = d.artifacts_first ?? [];
  const ranked = [...groups.values()].filter((g) => g.lines.length || g.offers.length).sort((a, b) => Number(!a.label) - Number(!b.label));
  for (const g of ranked) g.lines.sort((a, b) => at(first, a.type) - at(first, b.type) || at(ids, a.type) - at(ids, b.type));

  const deposited = ranked.flatMap((g) => g.lines.filter((l) => l.version > 0).map((l) => l.type));
  const here = deposited.indexOf(tab);
  return { groups: ranked, at: here < 0 ? null : here + 1, count: deposited.length, prev: deposited[here - 1] ?? null, next: here < 0 ? null : deposited[here + 1] ?? null };
}

/** The card's own views (the Échange, the Journal, the Timeline, the Metrics, the Contract) and a piece still expected are not artifacts. */
export function cardIsArtifact(d: Pick<CardDetail, "groups"> & Partial<Pick<CardDetail, "codes">>, tab: string): boolean {
  return (tab === CARD_DIFF_TAB && d.codes !== false) || d.groups.some((g) => g.types.some((s) => s.type === tab && s.versions.length > 0));
}

/** `[` and `]`: along the deposited pieces; from a view that is none of them, the first or the last. */
export function cardArtifactStep(d: CardPiecesOf, tab: string, by: number): string | null {
  const bar = cardPieces(d, tab);
  if (bar.at !== null) return by > 0 ? bar.next : bar.prev;
  const all = bar.groups.flatMap((g) => g.lines.filter((l) => l.version > 0).map((l) => l.type));
  return (by > 0 ? all[0] : all.at(-1)) ?? null;
}

export function cardArtifactTarget(d: Pick<CardDetail, "card" | "groups">, tab: string): string {
  const shelf = d.groups.flatMap((g) => g.types).find((s) => s.type === tab);
  const last = shelf?.versions.at(-1);
  return shelf && last && cardArtifactHasPage(shelf) ? cardArtifactPath(d.card, tab, last.n) : cardTabPath(d.card, tab);
}
