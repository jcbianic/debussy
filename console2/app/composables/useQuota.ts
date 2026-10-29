import type { Receipt } from "@contract";

// Compte et quota : repris du snapshot. La cible de la fenêtre de 7 jours est un réglage de la console (rythme linéaire).
export function useQuota() {
  const gw = useGateway();
  const snap = gw.snapshot;
  const nowMs = useState("now", () => Date.now());
  const endTarget = useState("quota-end-target", () => 100);
  const account = computed(() => accountOf(snap.value?.quota));
  const quota = computed(() => quotaOf(snap.value?.quota, nowMs.value, endTarget.value));

  // Sonde du quota à la demande : le cœur la force (sous son plancher il accepte sans rappeler l'endpoint), puis le
  // snapshot relu porte le nouveau `probedAt`. Démo : rien à sonder, la commande est simulée par l'appelant.
  const quotaBusy = useState("quota-busy", () => false);
  async function refreshQuota(): Promise<Receipt | undefined> {
    if (!gw.live.value || quotaBusy.value) return undefined;
    quotaBusy.value = true;
    try {
      const receipt = await gw.send({ kind: "quota-refresh" });
      await gw.refresh();
      return receipt;
    } finally {
      quotaBusy.value = false;
    }
  }
  return { endTarget, account, quota, quotaBusy, refreshQuota };
}
