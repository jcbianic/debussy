// An act sent to the gateway from the console: `busy` while it goes, `failure` (the readable message) if it fails. Every
// brick goes through here so that the buttons and the errors behave the same everywhere.
export function useAct() {
  const tongue = useTongue();
  const busy = ref(false);
  const failure = ref("");
  /** Runs `fn`; an error becomes `failure` (nothing is retried). Returns true when the act went through. */
  async function run(fn: () => Promise<unknown>): Promise<boolean> {
    busy.value = true; failure.value = "";
    try { await fn(); return true; } catch (e) { failure.value = errorText(e, tongue.value); return false; } finally { busy.value = false; }
  }
  return { busy, failure, run };
}
