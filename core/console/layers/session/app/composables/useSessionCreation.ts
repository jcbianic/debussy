// Create a session from the console: the form, the dialog open or not, the sending. The owner is the Director (the gateway derives
// it). Returns the name of the session created, or null if the gateway refused (the error is in `failure`).
export function useSessionCreation() {
  const api = useSessionsApi();
  const form = ref(emptyNewSession());
  const open = ref(false);
  const { busy, failure, run } = useAct();
  const ready = computed(() => canStart(form.value));

  async function submit(): Promise<string | null> {
    let name: string | null = null;
    const ok = await run(async () => { name = (await api.create(toRequest(form.value))).name; });
    if (!ok) return null;
    open.value = false;
    form.value = emptyNewSession();
    return name;
  }

  return { form, open, busy, failure, ready, submit };
}
