// Les versions du moteur, de la console et de l'instance, et la mise à jour. Une seule commande, qui tire le cœur et l'instance puis
// redémarre (et reconstruit la console). L'état « en cours » marque les composants en retard, et tombe quand le snapshot suivant
// (après reconnexion) les montre à jour.
export function useVersions() {
  const gw = useGateway();
  const snap = gw.snapshot;
  const versions = computed(() => versionsOf(snap.value?.versions, snap.value?.brand?.name));
  const drift = computed(() => versions.value.filter((v) => v.behind === true).length);
  const updating = useState<Record<string, boolean>>("updating", () => ({}));
  async function update(_which?: string) {
    const targets = laggingOf(snap.value?.versions);
    for (const k of targets) updating.value[k] = true;
    const receipt = await gw.send({ kind: "update" });
    if (!receipt.ok) for (const k of targets) updating.value[k] = false;
    return receipt;
  }
  watch(() => VERSION_KEYS.map((k) => snap.value?.versions[k]?.behind), (all) => {
    VERSION_KEYS.forEach((k, i) => { if (all[i] === false) updating.value[k] = false; });
  });
  return { versions, drift, updating, update };
}
