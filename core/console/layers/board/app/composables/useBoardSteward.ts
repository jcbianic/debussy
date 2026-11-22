// The board's steward as its panel draws it: its conversations (each an assignment: the one shown, a new one begun, the archived ones when
// asked), whether the panel is open, the read and the trace of the one shown, through the Session brick's routes, and the chat built from
// both by the Session layer's own rule (`buildChat`). Read while the panel is open only (but the default steward's persona, read once): its read again and again, its trace while a run
// goes and when a run starts or ends. Which conversation a message reaches by default is the gateway's rule: nothing is picked until the
// Director picks one.
/** `detail`: the board as read; `reload`: reads it again (after an archiving). */
export function useBoardSteward(detail: Ref<BoardDetail | null | undefined>, reload: () => Promise<unknown>) {
  const tongue = useTongue();
  const api = useBoardsApi();
  const open = ref(false);
  const picked = ref("");   // a conversation's name; "": the board's default
  const fresh = ref(false);   // a new conversation being begun
  const archived = ref(false);   // the archived conversations drawn too
  const archiving = useAct();
  const retitling = useAct();

  const conversations = computed(() => detail.value?.conversations ?? []);
  const session = computed(() => (fresh.value ? null : picked.value ? conversations.value.find((c) => c.name === picked.value)?.current ?? null : detail.value?.steward ?? null));
  /** The name of the conversation shown ("": a new one, or none yet). */
  const selected = computed(() => (fresh.value ? "" : picked.value || conversations.value.find((c) => !!c.current && c.current.id === session.value?.id)?.name || ""));
  /** The conversations in the order the panel draws them (newest first; the archived ones when asked): what `[` and `]` walk. */
  const walkable = computed(() => conversations.value.filter((c) => archived.value || !c.archived));
  /** How many conversations wait: messages told to a live one, or a session held for a place. Counted on what the board already says. */
  const waiting = computed(() => conversations.value.filter((c) => !c.archived && !!c.current && (c.current.pending > 0 || c.current.status === "held")).length);
  /** Who a message from the panel is for. */
  const target = computed<BoardTalk | undefined>(() => (fresh.value ? { new: true } : picked.value ? { conversation: picked.value } : undefined));

  const id = computed(() => (open.value ? session.value?.id ?? "" : ""));
  const read = usePolledRead(() => `board-steward-${id.value}`, () => (id.value ? api.steward(id.value) : Promise.resolve(null)), {
    watch: [id], when: () => !!id.value,
  });
  const live = computed(() => !!read.data.value && isOngoing(read.data.value.session.status));
  const traced = usePolledRead(() => `board-steward-trace-${id.value}`, () => (id.value ? api.stewardTrace(id.value) : Promise.resolve(null)), {
    watch: [id], when: () => !!id.value && live.value, outside: true,   // a run's stream: nothing says it moved
  });
  // A run that starts or ends changes what the trace says: it is read again then, even if nothing runs any more.
  const runs = computed(() => (read.data.value ? read.data.value.runs.map((r) => `${r.id}:${r.status}`).join(",") : null));   // null: not read yet
  watch(runs, (now, before) => { if (changed(before, now)) void traced.refresh(); });

  const { persona } = usePersona(() => read.data.value?.session.owner ?? "");
  // The default steward's, for the pill and the rail: read once, whether the panel is open or not.
  const { persona: stewardPersona } = usePersona(() => detail.value?.steward?.owner ?? "");
  const who = useChatWho(() => read.data.value?.messages);
  const chat = computed(() => (read.data.value ? buildChat(read.data.value, traced.data.value ?? null, persona.value, who.value, tongue.value) : null));
  /** Show a conversation of the board's. */
  const pick = (name: string) => { picked.value = name; fresh.value = false; };
  /** Show the conversation `by` rows below the one shown (above when negative), stopping at the ends; with none shown, the first. */
  const step = (by: number) => {
    const rows = walkable.value;
    const at = rows.findIndex((c) => c.name === selected.value);
    const next = rows[at < 0 ? 0 : Math.min(rows.length - 1, Math.max(0, at + by))];
    if (next) pick(next.name);
  };
  /** Begin another one: its first message makes it born. */
  const begin = () => { fresh.value = true; };
  /** Read again now: after a message told to a conversation outside the panel. */
  const refresh = () => read.refresh();
  /** After a message told from the panel: a new conversation, born by it, is the one shown. */
  const told = async () => {
    if (fresh.value) { picked.value = conversations.value[0]?.name ?? ""; fresh.value = false; }
    await read.refresh();
  };
  /** A conversation archived (its session is): it leaves the list, its name is free, a message naming it wakes it. */
  const archive = (name: string) => archiving.run(async () => {
    const found = conversations.value.find((c) => c.name === name);
    if (!found?.current) return;
    await api.archiveSteward(found.current.id);
    if (picked.value === name) picked.value = "";
    await reload();
  });
  /** The conversation shown retitled by the Director: the board (rail and list) and the conversation are read again. */
  const retitle = (title: string) => retitling.run(async () => {
    if (!session.value) return;
    await api.annotateSteward(session.value.id, title);
    await Promise.all([reload(), read.refresh()]);
  });
  return { retitling, retitle, open, fresh, stewardPersona, conversations, walkable, waiting, selected, session, target, archived, archiving, chat, pick, step, begin, refresh, told, archive };
}
