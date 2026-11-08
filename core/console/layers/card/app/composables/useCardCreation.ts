// Créer une carte depuis la console : le formulaire, la fenêtre ouverte ou non, l'envoi. Rend le numéro de la carte créée, ou null si la
// passerelle a refusé (l'erreur est dans `failure`).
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
