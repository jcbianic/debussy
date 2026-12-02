// The arming of a ready intake: the panel opens on one intake and reads the load of its board then, once, never before and never again on a
// tick; confirming arms it (Card's creation makes the card), tells the card in a toast and reads the plan again, where the intake now sits in
// « En cours ». Nothing here undoes an arming: Z does not (the plan's decisions never touch a card).
import type { PlanArming } from "../utils/plan";

export function usePlanIntake() {
  const api = usePlanApi();
  const label = useLabel();
  const toast = useToast();
  const { busy, failure, run } = useAct();
  const { refresh } = usePlanRead();
  const arming = useState<string>("plan:arming", () => "");
  const load = useState<PlanArming | null>("plan:arming-load", () => null);

  /** The panel opened on `key`: the load of its board read now. A refusal (not ready, armed already) is told and the panel stays shut. */
  async function open(key: string) {
    load.value = null;
    const done = await run(async () => { load.value = await api.arming(key); });
    arming.value = done ? key : "";
    if (!done) toast.add({ title: failure.value, color: "error" });
    return done;
  }

  const cancel = () => { arming.value = ""; load.value = null; failure.value = ""; };

  /** The intake in the panel armed: its card told in a toast, the plan read again, the panel closed. A refusal stays in the panel. */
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
