// The instance's upkeep, for its page: what the gateway says of it (read again and again: its sessions, its definition, the restart,
// the pause, and what waits for the Director), and the acts: start a session of the instance (the page then opens it), restart Debussy,
// update it (the Director alone), check the Product, change its icon. A restart or an update is followed (`transition`): asked, then
// going on while the gateway and the console no longer answer (the reads fail, silently), then back: what runs is read again, its name
// and version may have changed.
import { instanceSessionPath, nextInstanceTransition, type Transition } from "../utils/instance";

export function useInstanceUpkeep() {
  const api = useInstanceApi();
  const asyncData = useAsyncData("instance-upkeep", () => api.upkeep());
  const { data: upkeep } = asyncData;
  const transition = ref<Transition | null>(null);
  async function poll() {
    const u = await api.upkeep().catch(() => null);
    const next = nextInstanceTransition(transition.value, u);
    const back = next?.phase === "back" && transition.value?.phase !== "back";
    transition.value = next;
    if (u) upkeep.value = u;
    if (back) await refreshNuxtData(["instance", "instance-update"]);
  }
  usePolling(poll);

  const draft = ref("");
  const opening = useAct();
  const start = () => opening.run(async () => { const t = await api.start(draft.value); draft.value = ""; await navigateTo(instanceSessionPath(t.name)); });
  const again = useAct();
  const restart = () => again.run(async () => { await api.restart(); await poll(); });
  const upgrade = useAct();
  const apply = () => upgrade.run(async () => { await api.apply(); await poll(); });
  const look = useAct();
  const checkProduct = () => look.run(async () => { await api.product(); await poll(); });
  const stamp = useInstanceIconStamp();
  const drawing = useAct();
  const setIcon = (image: Blob) => drawing.run(async () => { await api.setIcon(image); stamp.value++; await poll(); });

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return {
    ready, upkeep, transition, dismiss: () => { transition.value = null; },
    draft, start, starting: opening.busy, startFailure: opening.failure,
    restart, restarting: again.busy, restartFailure: again.failure,
    apply, applying: upgrade.busy, applyFailure: upgrade.failure,
    checkProduct, checkingProduct: look.busy, productFailure: look.failure,
    setIcon, settingIcon: drawing.busy, iconFailure: drawing.failure,
  };
}
