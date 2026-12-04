// The tuning of a card in the form that creates it (ADR 0115, card 353): the defaults of the agent that takes the card first, read once
// when the form opens (not polled; again if the board or the type changes: another agent, other defaults), and the draft the Director
// builds on them. What it gives to the page is `request`: only what was chosen.
import { emptyTuning, pickHarness as harness, pickValue as value, tuningRequest, tuningShown, type Tuned } from "../utils/cardTuning.ts";

export function useBoardTuning(board: MaybeRefOrGetter<string>, type: MaybeRefOrGetter<string>) {
  const api = useBoardsApi();
  const { data: tuned } = useRead<Tuned | null, null>(() => `board-tuning-${toValue(board)}-${toValue(type)}`, () => api.tuning(toValue(board), toValue(type)), { default: () => null, watch: [() => toValue(board), () => toValue(type)] });
  const draft = ref(emptyTuning());
  watch([() => toValue(board), () => toValue(type)], () => { draft.value = emptyTuning(); });
  const chosen = () => draft.value.harness;   // what a harness chosen does not hold of the agent's file: read when it is chosen, once
  const { data: warned } = useRead<Tuned | null, null>(() => `board-tuning-${toValue(board)}-${toValue(type)}-${chosen()}`, () => (chosen() ? api.tuning(toValue(board), toValue(type), chosen()) : Promise.resolve(null)), { default: () => null, watch: [chosen] });
  const unheld = computed(() => (chosen() ? (warned.value?.unheld ?? []) : []));
  const shown = computed(() => (tuned.value ? tuningShown(tuned.value, draft.value) : null));
  const request = computed(() => (tuned.value ? tuningRequest(tuned.value, draft.value) : undefined));
  const pickHarness = (id: string) => { if (tuned.value) draft.value = harness(draft.value, tuned.value, id); };
  const pickValue = (field: "model" | "effort", v: string) => { if (tuned.value) draft.value = value(draft.value, tuned.value, field, v); };
  const reset = () => { draft.value = emptyTuning(); };
  return { tuned, shown, unheld, request, pickHarness, pickValue, reset };
}
