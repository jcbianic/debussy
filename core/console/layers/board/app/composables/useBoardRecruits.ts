// The recruits of a board, how one more is recruited or sent away (a list of the agents it could recruit, one click), and the panel that converses with one: the agents that hold its posts (read once: their files are read, and
// again only when its definition changes), and, for the one whose panel is open, its conversations as the Agent brick says them (ADR 0050),
// each an assignment: the one shown, a new one begun, and the chat of the one shown (`useBoardSessionChat`). Read while the panel is open only. The same panel as the agent's page
// draws (SessionTalk); the layer reads the same routes by its own relay, for a layer calls no other's composable.
/** `board`: the board's id; `changed`: what says its definition changed (its stamp), so the recruits are read again; `bounded`: whether its
 *  file already says `recruits` (the brick says so), which the first recruitment changes and the panel then warns of. */
export function useBoardRecruits(board: MaybeRefOrGetter<string>, changed: MaybeRefOrGetter<string>, bounded: MaybeRefOrGetter<boolean> = true, boardName: MaybeRefOrGetter<string> = "") {
  const tongue = useTongue();
  const api = useBoardsApi();
  const recruited = useAsyncData(() => `board-recruits-${toValue(board)}`, () => api.recruits(toValue(board)), { default: () => [] });
  // A change of its definition reads them again; its first stamp (the board read once the page opens) is none.
  watch(() => toValue(changed), (now, was) => { if (was) void recruited.refresh(); });
  const recruits = recruited.data;

  // Recruiting (cards 3 and 42): the list of the agents the board could recruit, read each time it is opened; a click recruits into the
  // team, no post to choose. A recruitment or a dismissal edits the board's file (not committed), then the recruits are read again: the
  // brick says where it wrote (`written`), and a first recruitment on a board whose file had no `recruits` says the team now bounds (`warned`).
  const adding = ref(false);
  const options = ref<BoardRecruitable[]>([]);
  const added = ref("");   // the agent recruited last
  const written = ref("");   // the file the last edit wrote, as the brick says it; "": none yet
  const warned = ref(false);   // that edit created the team's bound
  const recruiting = useAct();
  const toggle = async () => {
    adding.value = !adding.value;
    if (adding.value) await recruiting.run(async () => { options.value = await api.recruitable(toValue(board)); });
  };
  const recruit = async (who: BoardRecruitable): Promise<boolean> => {
    const first = !toValue(bounded);
    let view: BoardView | undefined;
    if (!(await recruiting.run(async () => { view = await api.recruitInto(toValue(board), who.agent); }))) return false;
    adding.value = false; added.value = who.agent; written.value = view?.file ?? ""; warned.value = warned.value || first;
    await recruited.refresh();
    return true;
  };
  /** Send a recruit away: the team's line of the file only; a holder is refused, the reason kept in `failure`. */
  const dismiss = async (who: string): Promise<boolean> => {
    let view: BoardView | undefined;
    if (!(await recruiting.run(async () => { view = await api.dismiss(toValue(board), who); }))) return false;
    added.value = ""; written.value = view?.file ?? "";
    await recruited.refresh();
    return true;
  };

  const agent = ref("");   // the recruit whose panel is open; "": none
  const tab = ref<BoardAgentTab>("work");   // what the panel shows: what the agent does, or the conversation with it
  const open = computed({ get: () => !!agent.value, set: (v: boolean) => { if (!v) agent.value = ""; } });
  // A panel closed reads the recruits again: what was said in it changes who waits for the Director, which decides the tab the next opening takes.
  watch(agent, (now, was) => { if (was && !now) void recruited.refresh(); });
  const picked = ref("");   // a conversation's name; "": the agent's default
  const fresh = ref(false);   // a new conversation being begun
  const message = ref("");
  const telling = useAct();
  const retitling = useAct();
  const { data: detail, refresh: reload } = useAsyncData(() => `board-recruit-${agent.value}`, () => (agent.value ? api.recruitTalks(toValue(board), agent.value) : Promise.resolve(null)), { watch: [agent] });

  const conversations = computed(() => detail.value?.conversations ?? []);
  // The conversation by default is the newest not archived (the brick lists them newest first), as `tell` aims at it.
  const latest = computed(() => conversations.value.find((c) => !c.archived) ?? null);
  const session = computed(() => (fresh.value ? null : picked.value ? conversations.value.find((c) => c.name === picked.value)?.current ?? null : latest.value?.current ?? null));
  const selected = computed(() => (fresh.value ? "" : picked.value || latest.value?.name || ""));
  const target = computed<BoardRecruitTalk>(() => (fresh.value ? { new: true } : picked.value ? { conversation: picked.value } : {}));
  /** The panel's title: who is spoken to, and where (the board's name). */
  const spoken = computed(() => recruits.value.find((r) => r.agent === agent.value)?.agent_name || agent.value);
  const title = computed(() => boardTalkTitle(spoken.value, toValue(boardName) || toValue(board)));
  /** What the panel says of the rights: the brick's word (`read_only`), not decided here; "" until it is read. */
  const context = computed(() => (detail.value ? boardTalkContext(detail.value.read_only, tongue.value) : ""));

  const id = computed(() => (open.value ? session.value?.id ?? "" : ""));
  const { read, chat } = useBoardSessionChat(id, "board-recruit");

  /** Open the panel on a recruit, at its default conversation. */
  const show = (who: string) => { picked.value = ""; fresh.value = false; message.value = ""; agent.value = who; tab.value = boardAgentTab(recruits.value.find((r) => r.agent === who) ?? { awaits: false }); };
  /** Open the panel on the conversation, whatever the agent waits on. */
  const talk = (who: string) => { show(who); tab.value = "talk"; };
  const pick = (name: string) => { picked.value = name; fresh.value = false; };
  const begin = () => { fresh.value = true; };
  /** Say what is written to the conversation aimed at, then read the agent again: a conversation born by it is the one shown. */
  const tell = async (): Promise<boolean> => {
    if (!agent.value || !message.value.trim()) return false;
    if (!(await telling.run(() => api.recruitTell(toValue(board), agent.value, message.value, target.value)))) return false;
    message.value = "";
    await reload();
    if (fresh.value) { picked.value = conversations.value[0]?.name ?? ""; fresh.value = false; }
    await read.refresh();
    return true;
  };
  /** The conversation shown retitled by the Director: the recruit's conversations and the chat are read again. */
  const retitle = (title: string) => retitling.run(async () => {
    if (!session.value) return;
    await api.annotateSteward(session.value.id, title);
    await Promise.all([reload(), read.refresh()]);
  });
  return { retitling, retitle, recruits, adding, options, added, written, warned, recruiting, toggle, recruit, dismiss, ready: recruited.then(() => undefined), open, agent, tab, talk, title, context, message, fresh, conversations, selected, session, telling, chat, show, pick, begin, tell };
}
