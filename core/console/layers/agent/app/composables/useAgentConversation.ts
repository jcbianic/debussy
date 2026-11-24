// The Director's conversation with an agent as its panel draws it (ADR 0050): its conversations (each an assignment: the one shown, a
// new one begun), whether the panel is open, what is being said, the read and the trace of the one shown, through the Session brick's
// routes, and the chat built from both by the Session layer's own rule (`buildChat`). Read while the panel is open only: its read again
// and again, its trace while a run goes and when a run starts or ends. Which conversation a message reaches by default is the brick's
// (`AgentDetail.conversation`): nothing is picked until the Director picks one.
// With `about = "steward"` it is the discussion about the agent with the instance's steward: its threads (`AgentDetail.discussions`,
// `discussion` by default), told through its own route; the agent's own conversations are left alone.
/** `detail`: the agent as read; `reload`: reads it again (after a conversation is born); `about`: who is spoken to, the agent or the steward. */
export function useAgentConversation(detail: Ref<AgentDetail | null | undefined>, reload: () => Promise<unknown>, about: "agent" | "steward" = "agent") {
  const tongue = useTongue();
  const api = useAssignmentsApi();
  const open = ref(false);
  const message = ref("");
  const files = ref<File[]>([]);
  const picked = ref("");   // a conversation's name; "": the agent's default
  const fresh = ref(false);   // a new conversation being begun
  const telling = useAct();
  const retitling = useAct();

  // The agent's page lists every conversation, with its place; the panel holds the Director's own (ADR 0050), the only ones a message by name reaches here.
  const conversations = computed(() => (about === "steward" ? detail.value?.discussions : detail.value?.conversations.filter((c) => c.owner === "director")) ?? []);
  const byDefault = computed(() => (about === "steward" ? detail.value?.discussion : detail.value?.conversation) ?? null);
  const session = computed(() => (fresh.value ? null : picked.value ? conversations.value.find((c) => c.name === picked.value)?.current ?? null : byDefault.value?.current ?? null));
  /** The name of the conversation shown ("": a new one, or none yet). */
  const selected = computed(() => (fresh.value ? "" : picked.value || byDefault.value?.name || ""));
  /** Who a message from the panel is for. */
  const target = computed<AgentTalk>(() => (fresh.value ? { new: true } : picked.value ? { conversation: picked.value } : {}));

  const id = computed(() => (open.value ? session.value?.id ?? "" : ""));
  const read = usePolledRead(() => `agent-talk-${id.value}`, () => (id.value ? api.conversation(id.value) : Promise.resolve(null)), {
    watch: [id], when: () => !!id.value,
  });
  const live = computed(() => !!read.data.value && isOngoing(read.data.value.session.status));
  const traced = usePolledRead(() => `agent-talk-trace-${id.value}`, () => (id.value ? api.conversationTrace(id.value) : Promise.resolve(null)), {
    watch: [id], when: () => !!id.value && live.value, outside: true,   // a run's stream: nothing says it moved
  });
  // A run that starts or ends changes what the trace says: it is read again then, even if nothing runs any more.
  const runs = computed(() => (read.data.value ? read.data.value.runs.map((r) => `${r.id}:${r.status}`).join(",") : null));   // null: not read yet
  watch(runs, (now, before) => { if (changed(before, now)) void traced.refresh(); });

  const who = useChatWho(() => read.data.value?.messages);
  const chat = computed(() => (read.data.value ? buildChat(read.data.value, traced.data.value ?? null, null, who.value, tongue.value) : null));
  /** Show a conversation of the agent's. */
  const pick = (name: string) => { picked.value = name; fresh.value = false; };
  /** Open the panel on one of the agent's threads, by name (the page's tables lead here). */
  const show = (name: string) => { picked.value = name; fresh.value = false; open.value = true; };
  /** Begin another one: its first message makes it born. */
  const begin = () => { fresh.value = true; };
  /** Say what is written to the conversation aimed at (`doc`: a document the agent keeps, which it is about, ADR 0068), then read the agent again: a conversation born by it is the one shown. */
  const tell = async (id_: string, doc = ""): Promise<boolean> => {
    if (!message.value.trim() && !files.value.length) return false;
    if (!(await telling.run(async () => (about === "steward" ? api.discuss : api.talk)(id_, message.value, doc ? { ...target.value, document: doc } : target.value, await Promise.all(files.value.map(toUpload)))))) return false;
    message.value = ""; files.value = [];
    await reload();
    if (fresh.value) { picked.value = conversations.value[0]?.name ?? ""; fresh.value = false; }
    await read.refresh();
    return true;
  };
  /** The conversation shown retitled by the Director: the agent and the conversation are read again. */
  const retitle = (title: string) => retitling.run(async () => {
    if (!session.value) return;
    await api.annotate(session.value.id, title);
    await Promise.all([reload(), read.refresh()]);
  });
  return { open, message, files, fresh, conversations, selected, session, target, telling, retitling, retitle, chat, pick, show, begin, tell };
}
