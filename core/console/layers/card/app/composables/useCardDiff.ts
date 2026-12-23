// Read under `card-diff-<n>` (useCardDiffRead), when the tab opens and while it is open when the card moves, never on a tick: a diff asks `git`, which the console does not poll.
// The review's comments are queued here, kept in `sessionStorage` per card; nothing is asked of the gateway until `send` puts them all in one batch.
import { cardDiffActs } from "../utils/cardCommands";
import type { CardChange, CardDiffSource } from "../utils/cards";

import { cardDiffSaidText, type CardDiffAct, type CardDiffSaid } from "../utils/cardDiffMove";
import { useCardDiffReading } from "./useCardDiffReading";
import { useCardReview } from "./useCardReview";

export function useCardDiff(card: () => string) {
  const tongue = useTongue();
  const route = useRoute();
  const pull = () => { const n = Number(route.query.pull); return Number.isInteger(n) && n > 0 ? n : 0; };
  const read = useCardDiffRead(card, pull);
  const files = computed(() => read.diff.value?.files ?? null);
  const branch = computed(() => read.diff.value?.branch ?? null);
  const sources = computed(() => read.diff.value?.sources ?? []);
  const failure = computed(() => (read.error.value ? errorText(read.error.value, tongue.value) : ""));
  const review = useCardReview(card, () => read.refresh());
  const { queue } = review;
  const { said: tell } = useNotify();
  const reader = useCardDiffReading(card, files as Ref<CardChange[] | null>, sources as Ref<CardDiffSource[]>, queue);
  const { contents, selected, select, step, by, filter } = reader;
  const said = (s: CardDiffSaid | null) => { if (s && s !== "first" && s !== "last") tell(cardDiffSaidText(s, tongue.value)); };
  const seenNext = () => said(reader.seenNext());
  const act = (a: CardDiffAct) => said(reader.act(a));
  const hunk = (move: 1 | -1) => said(reader.act({ move: { hunk: move } }));
  const note = (move: 1 | -1) => said(reader.act({ move: { note: move } }));
  const reading = computed(() => ({ contents: contents.value, by: by.value, filter: filter.value, focus: reader.focus.value }));
  onMounted(() => { if (read.stale.value && !read.busy.value) void read.refresh(); });
  watch(read.moved, () => { if (read.stale.value) void read.refresh(); });
  const walk = () => (files.value?.length ? { step: files.value.length > 1 ? reader.step : undefined, seen: seenNext, hunk, note } : undefined);
  useCommands(() => cardDiffActs(walk()));
  return { pull, codeless: read.codeless, files, branch, sources, read: read.refresh, busy: read.busy, failure, selected, select, step, seenNext, hunk, note, reading, act, queue, enqueue: review.enqueue, amend: review.amend, discard: review.discard, send: review.send, sending: review.sending, sendFailure: review.sendFailure };
}
