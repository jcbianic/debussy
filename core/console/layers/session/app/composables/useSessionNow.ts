export function useSessionNow(session: MaybeRefOrGetter<string>, signature: MaybeRefOrGetter<string>, now: MaybeRefOrGetter<number>) {
  const api = useSessionsApi();
  const read = usePolledRead(() => `session-now-${toValue(session)}:${toValue(signature)}`, () => (toValue(session) ? api.glimpse(toValue(session)) : Promise.resolve(null)), { when: () => false });
  const run = computed(() => (toValue(session) ? sessionRunOf(read.data.value, toValue(now)) : null));
  return { run };
}
