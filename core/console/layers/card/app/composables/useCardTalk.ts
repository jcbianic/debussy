// The conversation with a card's orchestrator as its tab draws it: its read and its trace, through the Session brick's routes, and the
// conversation built from both by the Session layer's own rule (`buildChat`). Read while the tab is open only: its read again and
// again, its trace while a run goes and when a run starts or ends.
/** `id`: the orchestrator's session id ("": none yet); `open`: whether its tab is the open one; `card`: the card whose tree is drawn
 *  (none for the author of an artifact, who has no tree to draw). */
export function useCardTalk(id: () => string, open: () => boolean, card: () => string = () => "") {
  const api = useCardsApi();
  const shown = computed(() => (open() ? id() : ""));
  const detail = usePolledRead(() => `card-talk-${shown.value}`, () => (shown.value ? api.orchestrator(shown.value) : Promise.resolve(null)), {
    watch: [shown], when: () => !!shown.value,
  });
  const live = computed(() => !!detail.data.value && isOngoing(detail.data.value.session.status));
  const traced = usePolledRead(() => `card-talk-trace-${shown.value}`, () => (shown.value ? api.orchestratorTrace(shown.value) : Promise.resolve(null)), {
    watch: [shown], when: () => !!shown.value && live.value,
  });
  // A run that starts or ends changes what the trace says: it is read again then, even if nothing runs any more.
  const runs = computed(() => (detail.data.value ? detail.data.value.runs.map((r) => `${r.id}:${r.status}`).join(",") : null));   // null: not read yet
  watch(runs, (now, before) => { if (changed(before, now)) void traced.refresh(); });

  // The card's tree, for the tree view: read again while a session of it runs.
  const drawn = computed(() => (shown.value ? card() : ""));
  const family = usePolledRead(() => `card-talk-tree-${drawn.value}`, () => (drawn.value ? api.cardTree(drawn.value) : Promise.resolve(null)), {
    watch: [drawn], when: (t) => !!t && t.sessions.some((s) => isRunning(s.status)),
  });
  watch(runs, (now, before) => { if (changed(before, now)) void family.refresh(); });

  const { persona } = usePersona(() => (shown.value ? detail.data.value?.session.owner ?? "" : ""));
  const who = useChatWho(() => (shown.value ? detail.data.value?.messages : undefined));
  const chat = computed(() => (shown.value && detail.data.value ? buildChat(detail.data.value, traced.data.value ?? null, persona.value, who.value) : null));
  /** Read again now: after a message told to it. */
  const refresh = () => detail.refresh();
  return { chat, session: computed(() => (shown.value ? detail.data.value?.session ?? null : null)), tree: computed(() => (drawn.value ? family.data.value ?? null : null)), refresh };
}
