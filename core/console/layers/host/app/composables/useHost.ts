// shared under the key "host" by the Machine tab and the header's card; cheap to read (no ledger)
export function useHost() {
  const api = useHostApi();
  const { ready, data: host, error } = usePolledRead("host", () => api.now(), { ms: 10_000, outside: true });
  return { ready, host, error };
}
