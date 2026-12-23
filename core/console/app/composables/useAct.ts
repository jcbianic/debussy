export function useAct() {
  const tongue = useTongue();
  const busy = ref(false);
  const failure = ref("");
  async function run(fn: () => Promise<unknown>): Promise<boolean> {
    busy.value = true; failure.value = "";
    const end = LEDGER.acting();   // what it wakes waits for what it reads itself
    try { await fn(); return true; } catch (e) { failure.value = errorText(e, tongue.value); return false; } finally { busy.value = false; end(); }
  }
  return { busy, failure, run };
}
