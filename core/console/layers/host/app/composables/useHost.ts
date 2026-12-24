// shared under the key "host" by the Machine tab and the header's card; cheap to read (no ledger)
export function useHost() {
  const { ready, data: host, error } = usePolledRead(...readOf(hostReads().now()), { ms: 10_000, outside: true });
  return { ready, host, error };
}
