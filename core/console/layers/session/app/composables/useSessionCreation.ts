export function useSessionCreation() {
  const api = useSessionsApi();
  const form = ref(emptyNewSession());
  const open = ref(false);
  const { busy, failure, run } = useAct();
  const ready = computed(() => canStart(form.value));

  async function submit(): Promise<string | null> {
    let id: string | null = null;
    const ok = await run(async () => { id = (await api.create(toRequest(form.value), form.value.files)).session; });
    if (!ok) return null;
    open.value = false;
    form.value = emptyNewSession();
    return id;
  }

  return { form, open, busy, failure, ready, submit };
}
