// What a session does now (ADR 0104 D3): its detail with the last step of its latest run (`steps=1`, dearer than the conversation's), read when `signature` changes (what its owner
// knows of it: its status, what it last said), never on a timer. An empty `session` is none at rest: nothing is read. The run is drawn at `now`.
export function useSessionNow(session: MaybeRefOrGetter<string>, signature: MaybeRefOrGetter<string>, now: MaybeRefOrGetter<number>) {
  const api = useSessionsApi();
  const read = usePolledRead(() => `session-now-${toValue(session)}:${toValue(signature)}`, () => (toValue(session) ? api.glimpse(toValue(session)) : Promise.resolve(null)), { when: () => false });
  const run = computed(() => (toValue(session) ? sessionRunOf(read.data.value, toValue(now)) : null));
  return { run };
}
