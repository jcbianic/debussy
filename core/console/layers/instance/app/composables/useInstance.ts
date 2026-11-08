// L'instance qui tourne (lue une fois, partagée sous la clé "instance" : la page et l'entrée de navigation la lisent toutes deux), et
// la vérification des mises à jour, faite à la demande du Directeur.
import type { UpdateCheck } from "../utils/instance";

export function useInstance() {
  const api = useInstanceApi();
  const asyncData = useAsyncData("instance", () => api.about());
  const { data: about, error } = asyncData;
  /** À attendre dans `<script setup>` pour que la première lecture soit faite côté serveur. */
  const ready = asyncData.then(() => undefined);

  const update = useState<UpdateCheck | null>("instance-update", () => null);
  const act = useAct();
  async function check() {
    await act.run(async () => { update.value = await api.check(); });
  }

  return { ready, about, error, update, check, checking: act.busy, failure: act.failure };
}
