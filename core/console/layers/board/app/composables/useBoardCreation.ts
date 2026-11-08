// Demander un board depuis la console : le formulaire, la fenêtre ouverte ou non, l'envoi. Une session d'auteur écrit son fichier dans le
// dépôt de l'instance ; rend le nom de cette session, ou null si la passerelle a refusé (l'erreur est dans `failure`).
export function useBoardCreation() {
  const api = useBoardsApi();
  const form = ref(emptyNewBoard());
  const open = ref(false);
  const { busy, failure, run } = useAct();
  const ready = computed(() => canCreateBoard(form.value));

  async function submit(): Promise<string | null> {
    let session: string | null = null;
    const ok = await run(async () => { session = (await api.create(toBoardRequest(form.value))).name; });
    if (!ok) return null;
    open.value = false;
    form.value = emptyNewBoard();
    return session;
  }

  return { form, open, busy, failure, ready, submit };
}
