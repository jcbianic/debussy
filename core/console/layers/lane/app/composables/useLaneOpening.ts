import type { LaneView } from "../utils/lanes";

// Open a lane from the console: the form, the dialog open or not, the sending. The lane is born in its board's first state, of its
// board's first lane type, landing in the trunk; once opened, the page leads to it. A refusal of the brick stays in `failure`.
export function useLaneOpening(board: Ref<string>) {
  const api = useLanesApi();
  const form = ref(emptyNewLane());
  const open = ref(false);
  const { busy, failure, run } = useAct();
  const ready = computed(() => canOpenLane(form.value));

  /** Returns true when the lane is opened. */
  async function submit(): Promise<boolean> {
    let lane: LaneView | null = null;
    if (!(await run(async () => { lane = await api.open(toLaneRequest(board.value, form.value)); }))) return false;
    open.value = false;
    form.value = emptyNewLane();
    await navigateTo(lanePath(lane!));
    return true;
  }

  return { form, open, busy, failure, ready, submit };
}
