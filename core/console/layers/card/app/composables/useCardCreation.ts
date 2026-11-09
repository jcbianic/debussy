// Create a card from the console: the form, the dialog open or not, the sending. Returns the number of the card created, or null if the
// gateway refused (the error is in `failure`).
export function useCardCreation() {
  const api = useCardsApi();
  const form = ref(emptyNewCard());
  const open = ref(false);
  const { busy, failure, run } = useAct();
  const ready = computed(() => canCreateCard(form.value));

  async function submit(): Promise<number | null> {
    let id: number | null = null;
    const ok = await run(async () => { id = (await api.create(toCardRequest(form.value))).id; });
    if (!ok) return null;
    open.value = false;
    form.value = emptyNewCard();
    return id;
  }

  return { form, open, busy, failure, ready, submit };
}
