import { instanceRefusal, nextInstanceTransition } from "../utils/instance";

export function useInstanceUpkeep() {
  const api = useInstanceApi();
  const asyncData = useRead("instance-upkeep", () => api.upkeep());
  const { data: upkeep } = asyncData;
  const transition = useInstanceTransition();
  async function poll() {
    const u = await api.upkeep().catch(() => null);
    const next = nextInstanceTransition(transition.value, u);
    const back = next?.phase === "back" && transition.value?.phase !== "back";
    transition.value = next;
    if (u) upkeep.value = keepSame(upkeep.value, u);
    if (back) await refreshNuxtData(["instance", "instance-update", "instance-extensions"]);
  }
  usePolling(poll, { key: "instance-upkeep" });   // the header's steward reads it too: one timer for both; its files are in the gateway's mark

  const draft = ref("");
  const files = ref<File[]>([]);
  const opening = useAct();
  const start = () => opening.run(async () => { const t = await api.start(draft.value, await Promise.all(files.value.map(toUpload))); draft.value = ""; files.value = []; await navigateTo(sessionPath({ id: t.session })); });
  const tongue = useTongue();
  const again = useAct();
  const restart = () => again.run(async () => {
    try { await api.restart(); } catch (e) {
      const refusal = instanceRefusal(e, "restart", tongue.value);
      if (!refusal) throw e;
      await refreshNuxtData(["instance-upkeep"]);   // the alert shows at once if it was missing
      throw new Error(refusal, { cause: e });
    }
    transition.value = { kind: "restart", phase: "asked" };
    await poll();
  });
  const stamp = useInstanceIconStamp();
  const drawing = useAct();
  const setIcon = (image: Blob) => drawing.run(async () => { await api.setIcon(image); stamp.value++; await poll(); });

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return {
    ready, upkeep, transition, dismiss: () => { transition.value = null; },
    draft, files, start, starting: opening.busy, startFailure: opening.failure,
    restart, restarting: again.busy, restartFailure: again.failure,
    setIcon, settingIcon: drawing.busy, iconFailure: drawing.failure,
  };
}
