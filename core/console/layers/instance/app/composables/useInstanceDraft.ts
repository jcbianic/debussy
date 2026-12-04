// The instance's draft, for the header's « Publier (N) »: what waits in it and how the last publication went (read again and again: a
// read of files, outside the ledger, so it keeps its period), and the one act, to ask its publication (the Director's alone; the
// `debussy start` that runs takes the ask). What the ask answers is shown at once, the next read then follows the engine.
export function useInstanceDraft() {
  const api = useInstanceApi();
  const asyncData = useRead("instance-draft", () => api.draft());
  const { data: draft } = asyncData;
  usePolling(async () => { draft.value = keepSame(draft.value, await api.draft()); }, { key: "instance-draft", outside: true });

  const asking = useAct();
  const publish = () => asking.run(async () => { draft.value = await api.publishDraft(); });

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return { ready, draft, publish, publishing: asking.busy, failure: asking.failure };
}
