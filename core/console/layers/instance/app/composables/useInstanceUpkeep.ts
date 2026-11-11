// The instance's upkeep, for its page: what the gateway says of it (read again and again: its sessions, its definition, the restart,
// the pause, and what waits for the Director), and the acts: start a session of the instance (the page then opens it), restart Debussy,
// check the Product, change its icon. The update is asked from useInstanceUpdate, which owns it (the header's pill asks it too). A
// restart or an update is followed (`transition`, shared): asked, going, then down while the gateway and the console no longer answer
// (the reads fail, silently), then back once the phase is done: what runs is read again, its name and version may have changed.
import { nextInstanceTransition } from "../utils/instance";

export function useInstanceUpkeep() {
  const api = useInstanceApi();
  const asyncData = useAsyncData("instance-upkeep", () => api.upkeep());
  const { data: upkeep } = asyncData;
  const transition = useInstanceTransition();
  async function poll() {
    const u = await api.upkeep().catch(() => null);
    const next = nextInstanceTransition(transition.value, u);
    const back = next?.phase === "back" && transition.value?.phase !== "back";
    transition.value = next;
    if (u) upkeep.value = keepSame(upkeep.value, u);   // the same answer draws nothing again
    if (back) await refreshNuxtData(["instance", "instance-update"]);
  }
  usePolling(poll, { key: "instance-upkeep" });   // the header's master reads it too: one timer for both

  const draft = ref("");
  const opening = useAct();
  const start = () => opening.run(async () => { const t = await api.start(draft.value); draft.value = ""; await navigateTo(sessionPath({ id: t.session })); });
  const again = useAct();
  const restart = () => again.run(async () => {
    await api.restart();
    transition.value = { kind: "restart", phase: "asked" };   // followed from the ask: the next read may find the gateway already down
    await poll();
  });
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
    checkProduct, checkingProduct: look.busy, productFailure: look.failure,
    setIcon, settingIcon: drawing.busy, iconFailure: drawing.failure,
  };
}
