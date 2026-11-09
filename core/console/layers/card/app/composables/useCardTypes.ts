// Every board's card types, each with its cards counted by outcome, read again and again: the brick reads them from the ledger alone,
// in one grouped count, cheap enough to poll.
export function useCardTypes() {
  const api = useCardsApi();
  const asyncData = useAsyncData("card-types", () => api.types());
  usePolling(asyncData.refresh, { key: "card-types" });
  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return { ready, data: asyncData.data, error: asyncData.error };
}
