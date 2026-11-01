// Le geste « Fusionner dans main » de la Livraison, en direct. Un seul envoi à la fois ; la confirmation (celle de la v1) est demandée ici,
// avant toute commande ; au reçu `ok` la liste et le détail sont relus. Le reçu d'un refus est affiché tel quel (message de la v1).
import { sendShipMerge } from "~/utils/shipMerge";

export function useShipMerge() {
  const rel = useReleases();
  const busy = useState<string>("ship-merge-busy", () => "");
  const message = useState<string>("ship-merge-message", () => "");
  const failed = useState<boolean>("ship-merge-failed", () => false);

  async function merge(id: string, head: string, branch: string, pr: number | undefined) {
    if (busy.value || !head) return;
    if (!window.confirm(L.releases.ship.confirm(branch, pr, head))) return;
    busy.value = id;
    message.value = L.releases.ship.merging;
    failed.value = false;
    const receipt = await sendShipMerge((command) => $fetch<unknown>("/api/command", { method: "POST", body: command, headers: { "X-Guildery": "1" }, ignoreResponseError: true }), id, head);
    busy.value = "";
    failed.value = !receipt.ok;
    message.value = receipt.ok ? L.releases.ship.mergeDone : `${L.releases.ship.mergeFailed} : ${receipt.error.message}`;
    await rel.refresh();
    await rel.loadDetail(id);
  }
  return { busy, message, failed, merge };
}
