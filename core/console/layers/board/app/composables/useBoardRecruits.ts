// The recruits of a board, how one more is recruited (a list of the agents it could recruit, a second step to choose the post), and the panel that converses with one: the agents that hold its posts (read once: their files are read, and
// again only when its definition changes), and, for the one whose panel is open, its conversations as the Agent brick says them (ADR 0050),
// each an assignment: the one shown, a new one begun, the read and the trace of the one shown through the Session brick's routes, the chat
// built from both by the Session layer's own rule (`buildChat`). Read while the panel is open only. The same panel as the agent's page
// draws (SessionTalk); the layer reads the same routes by its own relay, for a layer calls no other's composable.
/** `board`: the board's id; `changed`: what says its definition changed (its stamp), so the recruits are read again. */
export function useBoardRecruits(board: MaybeRefOrGetter<string>, changed: MaybeRefOrGetter<string>) {
  const api = useBoardsApi();
  const recruited = useAsyncData(() => `board-recruits-${toValue(board)}`, () => api.recruits(toValue(board)), {
    default: () => [], watch: [() => toValue(changed)],
  });
  const recruits = recruited.data;

  // Recruiting (card 3): the list of the agents the board could recruit, read each time it is opened, and for one that fits several posts,
  // the second step that asks which. A recruitment edits the board's file, then the recruits are read again and the new one is marked.
  const adding = ref(false);
  const options = ref<BoardRecruitable[]>([]);
  const step = ref<BoardRecruitable | null>(null);   // the agent whose post is being chosen
  const added = ref("");   // the agent recruited last
  const recruiting = useAct();
  const toggle = async () => {
    adding.value = !adding.value; step.value = null;
    if (adding.value) await recruiting.run(async () => { options.value = await api.recruitable(toValue(board)); });
  };
  const recruit = async (who: BoardRecruitable, post: string): Promise<boolean> => {
    if (!(await recruiting.run(() => api.recruitInto(toValue(board), who.agent, post)))) return false;
    adding.value = false; step.value = null; added.value = who.agent;
    await recruited.refresh();
    return true;
  };
  /** Choose an agent: it enters its only post at once, or the second step asks which of its posts. */
  const choose = async (who: BoardRecruitable) => { if (who.posts.length > 1) step.value = who; else await recruit(who, who.posts[0] ?? ""); };
  const back = () => { step.value = null; };

  const agent = ref("");   // the recruit whose panel is open; "": none
  const open = computed({ get: () => !!agent.value, set: (v: boolean) => { if (!v) agent.value = ""; } });
  const picked = ref("");   // a conversation's name; "": the agent's default
  const fresh = ref(false);   // a new conversation being begun
  const message = ref("");
  const telling = useAct();
  const { data: detail, refresh: reload } = useAsyncData(() => `board-recruit-${agent.value}`, () => (agent.value ? api.recruit(agent.value) : Promise.resolve(null)), { watch: [agent] });

  const conversations = computed(() => detail.value?.conversations ?? []);
  const session = computed(() => (fresh.value ? null : picked.value ? conversations.value.find((c) => c.name === picked.value)?.current ?? null : detail.value?.conversation?.current ?? null));
  const selected = computed(() => (fresh.value ? "" : picked.value || detail.value?.conversation?.name || ""));
  const target = computed<BoardRecruitTalk>(() => (fresh.value ? { new: true } : picked.value ? { conversation: picked.value } : {}));
  /** The panel's title: who is spoken to. */
  const title = computed(() => `Conversation · ${detail.value?.agent.name || agent.value}`);

  const id = computed(() => (open.value ? session.value?.id ?? "" : ""));
  const read = usePolledRead(() => `board-recruit-talk-${id.value}`, () => (id.value ? api.steward(id.value) : Promise.resolve(null)), { watch: [id], when: () => !!id.value });
  const live = computed(() => !!read.data.value && isOngoing(read.data.value.session.status));
  const traced = usePolledRead(() => `board-recruit-trace-${id.value}`, () => (id.value ? api.stewardTrace(id.value) : Promise.resolve(null)), { watch: [id], when: () => !!id.value && live.value });
  // A run that starts or ends changes what the trace says: it is read again then, even if nothing runs any more, and when the first read
  // finds the runs already over (under load, one may end between two reads: nothing is « live » then for the trace to follow).
  const runs = computed(() => read.data.value?.runs.map((r) => `${r.id}:${r.status}`).join(",") ?? "");
  watch(runs, (now, before) => { if (now && now !== before) void traced.refresh(); });
  const chat = computed(() => (read.data.value ? buildChat(read.data.value, traced.data.value ?? null) : null));

  /** Open the panel on a recruit, at its default conversation. */
  const show = (who: string) => { picked.value = ""; fresh.value = false; message.value = ""; agent.value = who; };
  const pick = (name: string) => { picked.value = name; fresh.value = false; };
  const begin = () => { fresh.value = true; };
  /** Say what is written to the conversation aimed at, then read the agent again: a conversation born by it is the one shown. */
  const tell = async (): Promise<boolean> => {
    if (!agent.value || !message.value.trim()) return false;
    if (!(await telling.run(() => api.recruitTell(agent.value, message.value, target.value)))) return false;
    message.value = "";
    await reload();
    if (fresh.value) { picked.value = conversations.value[0]?.name ?? ""; fresh.value = false; }
    await read.refresh();
    return true;
  };
  return { recruits, adding, options, step, added, recruiting, toggle, choose, recruit, back, ready: recruited.then(() => undefined), open, agent, title, message, fresh, conversations, selected, session, telling, chat, show, pick, begin, tell };
}
