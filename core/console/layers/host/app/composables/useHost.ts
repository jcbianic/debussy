// The machine now, read again every 10 s (cheap: the gateway reads /proc, or two quick commands on macOS, no ledger), shared under the key "host": the tab Machine and
// the header's card both read it.
export function useHost() {
  const api = useHostApi();
  const { ready, data: host, error } = usePolledRead("host", () => api.now(), { ms: 10_000, outside: true });   // the machine read now
  return { ready, host, error };
}
