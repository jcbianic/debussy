/** `board`: the board's id; `changed`: what says its definition changed (its stamp), so the recruits are read again; `bounded`: whether its
 *  file already says `recruits` (the brick says so), which the first recruitment changes and the panel then warns of. */
export function useBoardRecruits(board: MaybeRefOrGetter<string>, changed: MaybeRefOrGetter<string>, bounded: MaybeRefOrGetter<boolean> = true, boardName: MaybeRefOrGetter<string> = "") {
  const tongue = useTongue();
  const api = useBoardsApi();
  const recruited = useRead(() => `board-recruits-${toValue(board)}`, () => api.recruits(toValue(board)), { default: () => [] });
  watch(() => toValue(changed), (now, was) => { if (was) void recruited.refresh(); });
  const recruits = recruited.data;

  // Recruiting: the list of the agents the board could recruit, read each time it is opened; a click recruits into the
  // team, no post to choose. A recruitment or a dismissal edits the board's file (not committed), then the recruits are read again: the
  // brick says where it wrote (`written`), and a first recruitment on a board whose file had no `recruits` says the team now bounds (`warned`).
  const adding = ref(false);
  const options = ref<BoardRecruitable[]>([]);
  const added = ref("");
  const written = ref("");
  const warned = ref(false);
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

  const agent = ref("");
  const tab = ref<BoardAgentTab>("work");
  const open = computed({ get: () => !!agent.value, set: (v: boolean) => { if (!v) agent.value = ""; } });
  watch(agent, (now, was) => { if (was && !now) void recruited.refresh(); });
  const { data: detail, refresh: reload } = useRead(() => `board-recruit-${agent.value}`, () => (agent.value ? api.recruitTalks(toValue(board), agent.value) : Promise.resolve(null)), { watch: [agent] });

  const conversations = computed(() => detail.value?.conversations ?? []);
  const { fresh, session, selected, target, pick, begin, reset, born } = useSessionChoice(conversations);
  const spoken = computed(() => recruits.value.find((r) => r.agent === agent.value)?.agent_name || agent.value);
  const title = computed(() => boardTalkTitle(spoken.value, toValue(boardName) || toValue(board)));
  /** What the panel says of the rights: the brick's word (`read_only`), not decided here; "" until it is read. */
  const context = computed(() => (detail.value ? boardTalkContext(detail.value.read_only, tongue.value) : ""));

  const show = (who: string) => { reset(); agent.value = who; tab.value = boardAgentTab(recruits.value.find((r) => r.agent === who) ?? { awaits: false }); };
  const talk = (who: string) => { show(who); tab.value = "talk"; };
  const tell = async (text: string): Promise<void> => {
    if (!agent.value) throw new Error("nobody is shown: nothing to tell");
    await api.recruitTell(toValue(board), agent.value, text, target.value);
    await reload();
    born();
  };
  return { reload, recruits, adding, options, added, written, warned, recruiting, toggle, recruit, dismiss, ready: recruited.then(() => undefined), open, agent, tab, talk, title, context, fresh, conversations, selected, session, show, pick, begin, tell };
}
