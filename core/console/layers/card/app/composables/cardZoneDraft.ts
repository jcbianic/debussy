// Named without `use`: a presenter may call it, the lint forbids it a `use<Brick>…`. The zone being written on a surface the Director traces on (ADR 0033): a trace opens a draft numbered after the zones listed, Enter puts it in the buffer, a zone of the buffer reopens to amend its note, and leaving settles it.
// The composable has no effect: the page emits what it returns.
import type { CardZone } from "../utils/cards";
import type { CardFeedbackItem, CardZoneEntry } from "../utils/cardFeedback";

export type CardZoneTarget = Omit<CardFeedbackItem, "text" | "zone">;
type Draft = { target: CardZoneTarget; zone: CardZone; text: string; index?: number; was?: string };

export function cardZoneDraft(by: {
  entries: () => readonly CardZoneEntry[];
  pending: () => readonly CardFeedbackItem[];
  buffer: (item: CardFeedbackItem) => void;
  amend: (index: number, text: string) => void;
  added?: () => void;
}) {
  const draft = ref<Draft | null>(null);
  const emptyHit = ref(false);
  const zoned = ref(0);
  const listed = computed<CardZoneEntry[]>(() => {
    const d = draft.value, entries = by.entries();
    if (!d) return [...entries];
    const mine = (e: CardZoneEntry) => d.index !== undefined && e.index === d.index;
    const entry = { artifact: d.target.artifact, side: d.target.side, state: "draft" as const, zone: d.zone, text: d.text };
    return d.index === undefined ? [...entries, { ...entry, n: entries.length + 1 }] : entries.map((e) => (mine(e) ? { ...e, ...entry } : e));
  });
  const draftOf = (artifact?: number) => { const e = listed.value.find((z) => z.state === "draft" && z.artifact === artifact); return e && draft.value ? { n: e.n, zone: e.zone, text: e.text } : null; };
  const zonesOn = (artifact?: number) => listed.value.filter((z) => z.artifact === artifact && z.state !== "draft");
  function trace(target: CardZoneTarget, zone: CardZone) {
    settle();
    emptyHit.value = false;
    draft.value = { target, zone, text: "" };
  }
  function reopen(index: number) {
    const item = by.pending()[index];
    if (!item?.zone) return;
    const { text, zone, ...target } = item;
    settle();
    emptyHit.value = false;
    draft.value = { target: { ...target, quote: target.quote ?? "" }, zone, text, index, was: text };
  }
  const write = (text: string) => { if (draft.value) draft.value.text = text; emptyHit.value = false; };
  function commit() {
    const d = draft.value;
    if (!d) return;
    const text = d.text.trim();
    if (!text) { emptyHit.value = true; return; }
    const n = listed.value.find((z) => z.state === "draft")?.n ?? 0;
    draft.value = null;
    if (d.index !== undefined) { if (text !== d.was) by.amend(d.index, text); }
    else by.buffer({ ...d.target, text, zone: d.zone });
    by.added?.();
    zoned.value = n;
  }
  function settle() {
    if (draft.value?.text.trim()) commit();
    else draft.value = null;
  }
  const drop = () => { draft.value = null; emptyHit.value = false; };
  return { listed, emptyHit, zoned, draftOf, zonesOn, trace, reopen, write, commit, settle, drop };
}
