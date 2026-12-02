// The road: the plan read at a cut (the ledger alone, read again when it moves), and the placing of an intake in an horizon, after another:
// it changes its horizon and its place and nothing else, and no card. The toast tells it and offers to give it back.
import type { PlanChange } from "../utils/plan";

export function usePlanRoadmap(cut: MaybeRefOrGetter<PlanCut>) {
  const api = usePlanApi();
  const label = useLabel();
  const toast = useToast();
  const tongue = useTongue();
  const { busy, failure, run } = useAct();
  const plain = () => Object.keys(planCutQuery(toValue(cut))).length === 0;
  const { ready, data, error, refresh } = usePolledRead(() => (plain() ? "plan" : `plan:${planCutQuery(toValue(cut)).coupe}`), () => api.read(toValue(cut)));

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

  /** `key` placed in `horizon` after `after` (empty: first). The toast offers the placement that puts it back. */
  async function place(key: string, horizon: string, after: string) {
    if (busy.value) return false;
    const back: { change?: PlanChange } = {};
    const done = await run(async () => {
      back.change = (await api.change(key, { kind: "placed", horizon, after })).before;
      await refresh();
    });
    if (done && back.change) {
      const undo = back.change;
      toast.add({ title: label(tk("plan.road.moved"), { horizon: planHorizonWord(tongue.value, horizon) }), actions: [{ label: label(tk("plan.done.undo")), onClick: () => void send(key, { ...undo }) }] });
    }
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
      const undo = back.change;
      const name = releases.value.find((r) => r.key === release)?.name ?? "";
      toast.add({ title: release ? label(tk("plan.road.filed"), { release: name }) : label(tk("plan.road.unfiled")), actions: [{ label: label(tk("plan.done.undo")), onClick: () => void send(key, { ...undo }) }] });
    }
    return done;
  }

  return { ready, error, columns, rows, releases, problem, empty, busy, failure, place, file, refresh };
}
