// The plan, read again when the ledger moves (cheap: the ledger alone). The sidebar's badge and the page share this one read (same key).
export function usePlanRead() {
  const api = usePlanApi();
  const { ready, data, error, refresh } = usePolledRead("plan", () => api.read());
  return { ready, plan: data, error, refresh };
}
