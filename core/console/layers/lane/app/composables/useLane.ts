// An open lane: its read (read again and again) and its acts (change its state, archive it, tell its orchestrator). The detail page speaks to the gateway
// only through here.
export function useLane(id: Ref<string>) {
  const api = useLanesApi();
  const { ready, data, error, refresh } = usePolledRead(() => `lane-${id.value}`, () => api.detail(id.value), { watch: [id] });

  const { busy, failure, run } = useAct();
  /** Returns true when the state is changed; otherwise its board's refusal is in `failure`. */
  const setState = (to: string) => run(async () => { await api.setState(id.value, to); await refresh(); });
  /** Archived, the lane stays on its page, which says so: its state no longer changes. */
  const archive = (reason: string) => run(async () => { await api.archive(id.value, reason); await refresh(); });

  const telling = useAct();
  const message = ref("");
  const files = ref<File[]>([]);
  /** The first message starts its orchestrator; it is read again once told. */
  const tell = () => telling.run(async () => { await api.tell(id.value, message.value, await Promise.all(files.value.map(toUpload))); message.value = ""; files.value = []; await refresh(); });

  return { ready, data, error, busy, failure, refresh, setState, archive, telling, message, files, tell };
}
