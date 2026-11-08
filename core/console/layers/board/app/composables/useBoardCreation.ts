// Créer un board depuis la console : le formulaire, la fenêtre ouverte ou non, l'envoi. Rend l'id du board créé, ou null si la passerelle
// a refusé (l'erreur est dans `failure`).
export function useBoardCreation() {
  const api = useBoardsApi();
  const form = ref(emptyNewBoard());
  const open = ref(false);
  const { busy, failure, run } = useAct();
  const ready = computed(() => canCreateBoard(form.value));

  async function submit(): Promise<string | null> {
    let id: string | null = null;
    const ok = await run(async () => { id = (await api.create(toBoardRequest(form.value))).id; });
    if (!ok) return null;
    open.value = false;
    form.value = emptyNewBoard();
    return id;
  }

  return { form, open, busy, failure, ready, submit };
}
