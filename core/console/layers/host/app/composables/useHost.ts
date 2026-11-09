// The machine now, read again every 10 s (cheap: the gateway reads /proc, or two quick commands on macOS, no ledger), shared under the key "host": the tab Machine and
// the header's card both read it.
export function useHost() {
  const api = useHostApi();
  const asyncData = useAsyncData("host", () => api.now());
  const { data: host, error, refresh } = asyncData;
  usePolling(refresh, { key: "host", ms: 10_000 });
  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return { ready, host, error };
}
