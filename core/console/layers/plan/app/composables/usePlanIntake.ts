// the panel opens on one intake and reads the load of its board then, once, never again on a tick
import type { PlanArming } from "../utils/plan";

export function usePlanIntake() {
  const api = usePlanApi();
  const label = useLabel();
  const toast = useToast();
  const { busy, failure, run } = useAct();
  const { refresh } = usePlanRead();
  const arming = useState<string>("plan:arming", () => "");
  const load = useState<PlanArming | null>("plan:arming-load", () => null);

  async function open(key: string) {
    load.value = null;
    const done = await run(async () => { load.value = await api.arming(key); });
    arming.value = done ? key : "";
    if (!done) toast.add({ title: failure.value, color: "error" });
    return done;
  }

  const cancel = () => { arming.value = ""; load.value = null; failure.value = ""; };

  async function confirm() {
    const key = arming.value;
    if (!key || busy.value) return false;
    const done = await run(async () => {
      const card = await api.arm(key);
      toast.add({ title: label(tk("plan.arm.done"), { id: card.id, board: load.value?.board_name ?? card.board }) });
      await refresh();
    });
    if (done) cancel();
    return done;
  }

  return { arming, load, busy, failure, open, cancel, confirm };
}
