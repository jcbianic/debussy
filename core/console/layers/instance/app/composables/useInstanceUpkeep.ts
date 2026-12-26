import { instanceRefusal, nextInstanceTransition } from "../utils/instance";

export function useInstanceUpkeep() {
  const api = useInstanceApi();
  const tongue = useTongue();
  const asyncData = useRead(...readOf(instanceReads(api).upkeep()));
  const { data: upkeep, error } = asyncData;
  const unreadable = computed(() => (error.value && !upkeep.value ? errorText(error.value, tongue.value) : ""));   // what was read once stays shown while a restart is awaited
  const transition = useInstanceTransition();
  async function poll() {
    const u = await api.upkeep().catch(() => null);
    const next = nextInstanceTransition(transition.value, u);
    const back = next?.phase === "back" && transition.value?.phase !== "back";
    transition.value = next;
    if (u) upkeep.value = keepSame(upkeep.value, u);
    if (back) await refreshNuxtData(["instance", "instance-update", "instance-extensions"]);
  }
  // Every 2 s on Home and while a restart or an update is under way, every 10 s elsewhere. Two timers: a turn skipped on a single one would
  // forget that the ledger moved, and a `during` on the slow one would read as the page left Home opens. The header's steward reads it
  // too: one timer of each for both; its files are in the gateway's mark.
  const route = useRoute();
  const often = () => route.path === "/" || (!!transition.value && transition.value.phase !== "back");
  usePolling(poll, { key: "instance-upkeep", during: often });
  usePolling(() => (often() ? Promise.resolve() : poll()), { key: "instance-upkeep-rest", ms: 10_000 });

  const draft = ref("");
  const files = ref<File[]>([]);
  const opening = useAct();
  const lead = useLead();
  const start = () => opening.run(async () => { const go = lead(), t = await api.start(draft.value, await Promise.all(files.value.map(toUpload))); draft.value = ""; files.value = []; await go(sessionPath({ id: t.session })); });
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
    ready, upkeep, error, unreadable, transition, dismiss: () => { transition.value = null; },
    draft, files, start, starting: opening.busy, startFailure: opening.failure,
    restart, restarting: again.busy, restartFailure: again.failure,
    setIcon, settingIcon: drawing.busy, iconFailure: drawing.failure,
  };
}
