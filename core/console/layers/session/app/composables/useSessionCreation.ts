// Create a session from the console: the form, the dialog open or not, the sending. The owner is the Director (the gateway derives
// it). Returns the id of the session created (its page's key), or null if the gateway refused (the error is in `failure`).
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
