// L'entretien de l'instance, pour sa page : sa session (la démarrer, lui parler, et l'on va à sa conversation), le redémarrage de
// Debussy et sa mise à jour (le Directeur seul ; elle finit par un redémarrage sur le nouveau code). Relu en continu ; pendant un redémarrage la passerelle et la console ne répondent plus (les lectures échouent, en silence),
// puis, le redémarrage fait, ce qui tourne est relu : le nom et la version de l'instance ont pu changer.
import { instanceSessionPath } from "../utils/instance";

export function useInstanceUpkeep() {
  const api = useInstanceApi();
  const asyncData = useAsyncData("instance-upkeep", () => api.upkeep());
  const { data: upkeep } = asyncData;
  const waiting = ref(false); // un redémarrage vu demandé, pas encore vu fait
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

  /** À attendre dans `<script setup>` pour que la première lecture soit faite côté serveur. */
  const ready = asyncData.then(() => undefined);
  return { ready, upkeep, draft, tell, telling: talk.busy, tellFailure: talk.failure, restart, restarting: again.busy, restartFailure: again.failure,
    apply, applying: upgrade.busy, applyFailure: upgrade.failure };
}
