// Ask for a board from the console: the form, the dialog open or not, the sending. Its Board Steward is born and writes its file in the
// instance's repository; returns its session's id (its page's key), or null if the gateway refused (the error is in `failure`).
export function useBoardCreation() {
  const api = useBoardsApi();
  const form = ref(emptyNewBoard());
  const open = ref(false);
  const { busy, failure, run } = useAct();
  const ready = computed(() => canCreateBoard(form.value));

  async function submit(): Promise<string | null> {
    let session: string | null = null;
    const ok = await run(async () => { session = (await api.create(toBoardRequest(form.value), form.value.files)).session; });
    if (!ok) return null;
    open.value = false;
    form.value = emptyNewBoard();
    return session;
  }

  return { form, open, busy, failure, ready, submit };
}
