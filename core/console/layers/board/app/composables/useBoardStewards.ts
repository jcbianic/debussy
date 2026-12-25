import type { BoardKeeper, BoardStewards, BoardStewardState, BoardStewardsView } from "../utils/boardStewards";

export function useBoardStewards(board: MaybeRefOrGetter<string>, problem: () => boolean) {
  const api = useBoardsApi();
  const asked = () => boardReads(api).stewards(toValue(board));
  const read = usePolledRead<BoardStewards | null>(() => asked().key, () => (problem() ? Promise.resolve(null) : asked().fetch()), { watch: [() => problem()], ms: 60_000 });
  const stewards = computed<BoardStewardState[]>(() => read.data.value?.stewards ?? []);
  /** Its watch (who keeps which stalled card, at which try), what the tiles badge: from this read, none read apart (ADR 0040). */
  const watch = computed(() => boardWatchOf(read.data.value));
  const watchedByCard = computed(() => boardWatchByCard(watch.value));
  const atWork = computed<string[] | null>(() => read.data.value?.at_work ?? null);

  const switching = useAct();
  const relieving = useAct();
  const asking = ref<"" | "relieve" | "suspend" | "resume">("");   // the confirmation open over the panel: its menu's relief, suspension or resumption
  const reason = ref("");   // the Director's why of a relief, required by the brick
  const relieveName = ref("");   // the keeper to relieve, among a task steward's
  const relieved = ref<{ keeper: string; at: string; from: string; reason: string } | null>(null);   // the last relief, said in « Maintenant » until the panel closes
  const switchSteward = async (post: string, on: boolean) => {
    const done = await switching.run(async () => { read.data.value = await api.switchSteward(toValue(board), post, on); });
    if (done) asking.value = "";
    return done;
  };

  const shown = ref("");
  const view = ref<BoardStewardsView>("activity");
  const keeperName = ref("");   // the keeper chosen (its name); "": the one at work, else the one that failed, else the first
  const current = computed(() => stewards.value.find((m) => m.id === shown.value));
  const open = computed({
    get: () => !!shown.value,
    set: (v: boolean) => { if (!v) { shown.value = ""; keeperName.value = ""; view.value = "activity"; asking.value = ""; reason.value = ""; relieved.value = null; } },
  });
  const show = (key: string, by = "") => { shown.value = key; keeperName.value = by; view.value = "activity"; };
  /** A tile's keeper: the panel of the post whose agent is named `by` (a stage steward's, found among what the brick already paired, the name never cut here), the task steward's by default, with that keeper chosen, its queue filtered and its conversation the one to open. */
  const keeper = (_card: number, by: string) => show(stewards.value.find((m) => m.agents.some((a) => a.name === by))?.id ?? "watch", by);
  const choose = (name: string) => { keeperName.value = keeperName.value === name ? "" : name; };

  const target = computed<BoardKeeper | undefined>(() => (current.value ? boardKeeperShown(current.value, keeperName.value) : undefined));
  const session = computed(() => (target.value?.session ? { id: target.value.session, name: target.value.name } : null));

  const ask = (what: "relieve" | "suspend" | "resume") => {
    switching.failure.value = ""; relieving.failure.value = "";
    if (what === "relieve") { reason.value = ""; relieveName.value = target.value?.name ?? ""; }
    asking.value = what;
  };
  const relieve = async (): Promise<boolean> => {
    const e = current.value;
    if (!e || !reason.value.trim()) return false;
    const name = relieveName.value, why = reason.value.trim();
    const former = e.agents.find((a) => a.name === name)?.current?.name ?? "";
    if (!(await relieving.run(async () => { await api.relieveSteward(toValue(board), e.id, why, name); await read.refresh(); }))) return false;
    relieved.value = { keeper: name, at: new Date().toISOString(), from: former, reason: why };
    if (e.kind === "task") keeperName.value = name;
    asking.value = ""; reason.value = "";
    return true;
  };

  // The keeper at work or failed, whose run « Maintenant » shows (the Session layer's region reads it): its session and what changes it (its status or what it last said, as the
  // stewards say it), so the run is read when that changes, never on a timer. A keeper at rest, or a suspended post, has none.
  const at = computed(() => (current.value?.status !== "off" && (target.value?.status === "running" || target.value?.status === "failed") ? target.value : undefined));
  const live = computed(() => (at.value?.session ? { session: at.value.session, signature: `${at.value.session}:${at.value.status}:${at.value.last_said}` } : null));

  const talk = () => { if (session.value) view.value = "talk"; };
  return { refresh: read.refresh, stewards, watch, watchedByCard, atWork, switching, switchSteward, relieving, asking, reason, relieveName, relieved, ask, relieve, ready: read.ready, shown, view, keeperName, open, current, show, keeper, choose, target, session, live, talk };
}
