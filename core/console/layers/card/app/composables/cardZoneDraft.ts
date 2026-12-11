// (Named without `use`: a presenter may call it, the lint forbids it a `use<Brick>…`.) The zone being written on a surface the Director traces on (ADR 0033, carte 184; a prototype's frame, carte 460): a capture's image, a prototype's frame. The rules are one: a trace
// opens a draft numbered after the zones listed, Enter puts it in the buffer (a note empty says to write first), a zone of the buffer reopens to amend its note (nothing is said if it did not
// change), and leaving settles it (a written note goes to the buffer, an empty one is dropped). The surface says what it is traced on, the target (`artifact`, `type`, `version`, `quote`, and
// `side` or `frame` when it has them: all that an item carries but its `text` and its `zone`), and the composable says nothing of what it is: it has no effect, the page emits what it returns.
import type { CardZone } from "../utils/cards";
import type { CardFeedbackItem, CardZoneEntry } from "../utils/cardFeedback";

export type CardZoneTarget = Omit<CardFeedbackItem, "text" | "zone">;
type Draft = { target: CardZoneTarget; zone: CardZone; text: string; index?: number; was?: string };   // `index`: a zone of the buffer whose note is reopened

export function cardZoneDraft(by: {
  entries: () => readonly CardZoneEntry[];   // the zones as they stand (sent, in the buffer): the draft is added to them
  pending: () => readonly CardFeedbackItem[];   // the buffer: a zone reopened is read there
  buffer: (item: CardFeedbackItem) => void;
  amend: (index: number, text: string) => void;
  added?: () => void;   // a zone was added or amended: the surface forgets what it said before
}) {
  const draft = ref<Draft | null>(null);
  const emptyHit = ref(false);
  const zoned = ref(0);   // the number of the zone just added, said until the next move
  /** What the surface and the list draw: the zones as they stand, the draft among them under its own number (a reopened zone keeps its own). */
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
  /** The zone of the buffer at `index`, its note open: it is its own target. */
  function reopen(index: number) {
    const { text, zone, ...target } = by.pending()[index] ?? {};
    if (!zone) return;
    settle();
    emptyHit.value = false;
    draft.value = { target: { ...target, quote: target.quote ?? "" } as CardZoneTarget, zone, text: text ?? "", index, was: text };
  }
  const write = (text: string) => { if (draft.value) draft.value.text = text; emptyHit.value = false; };
  /** The note written goes to the buffer (a reopened zone is amended); an empty one says to write first. */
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
  /** Leaving the surface, or the mode: a written draft goes to the buffer, an empty one is dropped. */
  function settle() {
    if (draft.value?.text.trim()) commit();
    else draft.value = null;
  }
  const drop = () => { draft.value = null; emptyHit.value = false; };
  return { listed, emptyHit, zoned, draftOf, zonesOn, trace, reopen, write, commit, settle, drop };
}
