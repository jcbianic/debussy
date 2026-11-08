// Les mises à jour de Debussy, telles que la passerelle les connaît : lues dès l'ouverture de la console et relues toutes les 5 min,
// partagées sous la clé "instance-update" (la pastille de l'en-tête, l'entrée de navigation et la page Instance les lisent toutes
// trois, un seul minuteur), et une vérification maintenant, à la demande du Directeur. Un dépôt injoignable ne montre rien.
export function useInstanceUpdate() {
  const api = useInstanceApi();
  const { data: update, refresh } = useAsyncData("instance-update", () => api.update().catch(() => null), { default: () => null });
  usePolling(refresh, { key: "instance-update", ms: 300_000 });

  const act = useAct();
  async function checkInstanceUpdate() {
    await act.run(async () => { update.value = await api.update(true); });
  }

  return { update, check: checkInstanceUpdate, checking: act.busy, failure: act.failure };
}
