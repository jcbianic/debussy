// Créer une session depuis la console : le formulaire, la fenêtre ouverte ou non, l'envoi. L'owner est le Directeur (la passerelle
// le dérive). Rend le nom de la session créée, ou null si la passerelle a refusé (l'erreur est dans `failure`).
export function useSessionCreation() {
  const api = useSessionsApi();
  const form = reactive(emptyNewSession());
  const open = ref(false);
  const { busy, failure, run } = useAct();
  const ready = computed(() => !!form.name && !!form.text);

  async function submit(): Promise<string | null> {
    let name: string | null = null;
    const ok = await run(async () => { name = (await api.create({ ...form })).name; });
    if (!ok) return null;
    open.value = false;
    Object.assign(form, emptyNewSession());
    return name;
  }

  return { form, open, busy, failure, ready, submit };
}
