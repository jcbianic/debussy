// it changes its horizon and its place and nothing else, and no card
import type { PlanChange } from "../utils/plan";

export function usePlanRoadmap(cut: MaybeRefOrGetter<PlanCut>) {
  const api = usePlanApi();
  const label = useLabel();
  const { said } = useNotify();
  const tongue = useTongue();
  const { busy, failure, run } = useAct();
  const { ready: planReady, plan: data, error, refresh } = usePlanRead(cut);
  const boards = usePlanBoards();
  const ready = Promise.all([planReady, boards.ready]).then(() => undefined);

  // What the grid is cut by is said by the answer it draws, never by the address: while another cut is read, the columns are still those of the last one.
  const shown = computed(() => data.value?.cut ?? toValue(cut));
  const stale = computed(() => !!data.value && planCutKey(shown.value) !== planCutKey(toValue(cut)));
  const columns = computed(() => data.value?.columns ?? []);
  const rows = computed(() => data.value?.rows ?? []);
  const problem = computed(() => data.value?.problem ?? "");
  const releases = computed(() => data.value?.releases ?? []);
  const empty = computed(() => columns.value.every((c) => c.tiles.length === 0));

  async function send(key: string, change: PlanChange) {
    return run(async () => {
      const changed = await api.change(key, change);
      await refresh();
      return changed;
    });
  }

  /** A move or a filing, with its « Annuler »: one toast a feature, which the confirmed undo takes over. */
  function offer(key: string, title: string, undo: PlanChange) {
    const slot = `plan:${key}`;
    const back = async () => { if (await send(key, { ...undo })) said(label(tk("plan.done.undone")), { slot }); };
    said(title, { action: { label: label(tk("plan.done.undo")), onClick: () => void back() }, slot });
  }

  async function place(key: string, horizon: string, after: string) {
    if (busy.value) return false;
    const back: { change?: PlanChange } = {};
    const done = await run(async () => {
      back.change = (await api.change(key, { kind: "placed", horizon, after })).before;
      await refresh();
    });
    if (done && back.change) offer(key, label(tk("plan.road.moved"), { horizon: planHorizonWord(tongue.value, horizon) }), back.change);
    return done;
  }

  /** The feature `key` filed in `release` (empty: taken out of its release): its horizon becomes the release's, and nothing else changes. The toast offers to give it back. */
  async function file(key: string, release: string) {
    if (busy.value) return false;
    const back: { change?: PlanChange } = {};
    const done = await run(async () => {
      back.change = (await api.change(key, { kind: "filed", release })).before;
      await refresh();
    });
    if (done && back.change) {
      const name = releases.value.find((r) => r.key === release)?.name ?? "";
      offer(key, release ? label(tk("plan.road.filed"), { release: name }) : label(tk("plan.road.unfiled")), back.change);
    }
    return done;
  }

  return { ready, error, shown, stale, columns, rows, releases, looks: boards.looks, problem, empty, busy, failure, place, file, refresh };
}
