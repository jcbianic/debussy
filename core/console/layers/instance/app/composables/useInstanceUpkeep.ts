// The instance's upkeep, for its page: its session (start it, speak to it, and one goes to its conversation), Debussy's restart and its update (the Director alone; it ends with a restart on the new code). Read again and
// again; during a restart the gateway and the console no longer answer (the reads fail, silently), then, the restart done, what runs is read again: the instance's name and version may have changed.
import { instanceSessionPath } from "../utils/instance";

export function useInstanceUpkeep() {
  const api = useInstanceApi();
  const asyncData = useAsyncData("instance-upkeep", () => api.upkeep());
  const { data: upkeep } = asyncData;
  const waiting = ref(false); // a restart seen asked, not yet seen done
  async function poll() {
    const u = await api.upkeep();
    upkeep.value = u;
    if (u.restarting || u.updating) waiting.value = true;
    else if (waiting.value) { waiting.value = false; await refreshNuxtData("instance"); }
  }
  usePolling(poll);

  const draft = ref("");
  const talk = useAct();
  const tell = () => talk.run(async () => { const t = await api.tell(draft.value); draft.value = ""; await navigateTo(instanceSessionPath(t.name)); });
  const again = useAct();
  const restart = () => again.run(async () => { await api.restart(); await poll(); });
  const upgrade = useAct();
  const apply = () => upgrade.run(async () => { await api.apply(); await poll(); });

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return { ready, upkeep, draft, tell, telling: talk.busy, tellFailure: talk.failure, restart, restarting: again.busy, restartFailure: again.failure,
    apply, applying: upgrade.busy, applyFailure: upgrade.failure };
}
