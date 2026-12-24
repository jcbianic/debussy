/** How the runs of an answer stood: `null`, not read yet. */
const stand = (runs?: readonly { id: string; status: string }[]) => runs?.map((r) => `${r.id}:${r.status}`).join(",") ?? null;

export function useSessionConversation(id: MaybeRefOrGetter<string>) {
  const api = useSessionsApi();
  const tongue = useTongue();
  const key = computed(() => toValue(id));
  const detail = usePolledRead(...readOf(() => sessionReads(api).detail(key.value)), { when: () => !!key.value });
  const { data, refresh, error } = detail;
  const live = computed(() => !!data.value && isOngoing(data.value.session.status));
  const traced = usePolledRead(...readOf(() => sessionReads(api).trace(key.value)), { when: () => !!key.value && live.value, outside: true });   // a run's stream: nothing says it moved
  const trace = computed(() => traced.data.value ?? null);
  // A run that starts or ends changes what the trace says, even one that ends between the first two reads, after which nothing is live for the trace to follow: it is read again when
  // it was read with the runs standing otherwise than the session says.
  watch(() => stand(data.value?.runs), async (now) => {
    await readAnswered(traced.ready);
    if (now !== null && now === stand(data.value?.runs) && now !== stand(trace.value?.runs)) void traced.refresh();
  });

  const { persona, ready: known } = usePersona(() => data.value?.session.owner ?? "", detail.ready);
  const who = useChatWho(() => data.value?.messages);
  const chat = computed(() => (data.value ? buildChat(data.value, trace.value, persona.value, who.value, tongue.value) : null));

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = Promise.all([detail.ready, traced.ready, known]).then(() => undefined);
  return { ready, data, chat, persona, live, trace, error, refresh };
}
