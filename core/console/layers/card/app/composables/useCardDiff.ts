// What a card changed, and the file of it that is open on the right, for the Diff tab's region (ADR 0104 D3): read under `card-diff-<n>` (useCardDiffRead), when the tab opens,
// again when it opens after the card moved, and again while it is open when the card moves (a run ended, a cost came in, its journal grew), never on a tick: a diff asks `git`,
// which the console does not poll. And the Director's review: the comments on lines are queued here, kept in `sessionStorage` per card, and nothing is asked of the gateway
// until `send` puts them all in one batch. It gives the tab's commands (`v`, `J` and `K`, `m` and `M`, the next file) to the page while it is mounted.
import { cardDiffActs } from "../utils/cardCommands";
import type { CardChange, CardDiffSource } from "../utils/cards";

import { cardDiffSaidText, type CardDiffAct, type CardDiffSaid } from "../utils/cardDiffMove";
import { useCardDiffReading } from "./useCardDiffReading";
import { useCardReview } from "./useCardReview";

export function useCardDiff(card: () => string) {
  const tongue = useTongue();
  const route = useRoute();
  /** The pull request chosen, in the address (`?pull=<artifact>`): an integer above 0, else 0, the default read. */
  const pull = () => { const n = Number(route.query.pull); return Number.isInteger(n) && n > 0 ? n : 0; };
  const read = useCardDiffRead(card, pull);
  const files = computed(() => read.diff.value?.files ?? null);   // null: not read yet
  const branch = computed(() => read.diff.value?.branch ?? null);   // the branch read, "" when the card has none; null: not read yet
  const sources = computed(() => read.diff.value?.sources ?? []);   // what each repository was read on, and what is missing there
  const failure = computed(() => (read.error.value ? errorText(read.error.value, tongue.value) : ""));
  const review = useCardReview(card, () => read.refresh());
  const { queue } = review;
  const toast = useToast();
  const reader = useCardDiffReading(card, files as Ref<CardChange[] | null>, sources as Ref<CardDiffSource[]>, queue);
  const { contents, selected, select, step, by, filter } = reader;
  /** What a walk that could not go on (to the next unseen file, to the next hunk) says is told in a toast; the other moves stay as they were. */
  const said = (s: CardDiffSaid | null) => { if (s && s !== "first" && s !== "last") toast.add({ title: cardDiffSaidText(s, tongue.value) }); };
  const seenNext = () => said(reader.seenNext());
  const act = (a: CardDiffAct) => said(reader.act(a));
  const hunk = (move: 1 | -1) => said(reader.act({ move: { hunk: move } }));
  const note = (move: 1 | -1) => said(reader.act({ move: { note: move } }));
  const reading = computed(() => ({ contents: contents.value, by: by.value, filter: filter.value, focus: reader.focus.value }));
  // Opened after the card moved, or moving while it is open: read again.
  onMounted(() => { if (read.stale.value && !read.busy.value) void read.refresh(); });
  watch(read.moved, () => { if (read.stale.value) void read.refresh(); });
  const walk = () => (files.value?.length ? { step: files.value.length > 1 ? reader.step : undefined, seen: seenNext, hunk, note } : undefined);
  useCommands(() => cardDiffActs(walk()));
  return { pull, files, branch, sources, read: read.refresh, busy: read.busy, failure, selected, select, step, seenNext, hunk, note, reading, act, queue, enqueue: review.enqueue, amend: review.amend, discard: review.discard, send: review.send, sending: review.sending, sendFailure: review.sendFailure };
}
