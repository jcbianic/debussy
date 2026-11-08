// Le geste « Fusionner dans main » de la Livraison, en direct. Un seul envoi à la fois ; la confirmation (celle de la v1) est demandée ici,
// avant toute commande ; au reçu `ok` la liste et le détail sont relus. Le reçu d'un refus est affiché tel quel (message de la v1).
import type { Receipt } from "@contract";
import { shipMergeCommand } from "~/utils/shipMerge";

export function useShipMerge() {
  const rel = useReleases();
  const bus = useCommand("ship");
  const busy = computed(() => Object.keys(bus.state.busy.value).find((id) => bus.state.busy.value[id]) ?? "");
  const message = useState<string>("ship-merge-message", () => "");
  const failed = useState<boolean>("ship-merge-failed", () => false);

  async function merge(id: string, head: string, branch: string, pr: number | undefined) {
    if (busy.value || !head) return;
    if (!window.confirm(L.releases.ship.confirm(branch, pr, head))) return;
    message.value = L.releases.ship.merging;
    failed.value = false;
    const { kind, ...payload } = shipMergeCommand(id, head);
    const receipt = (await bus.run(kind, payload, { key: id, exclusive: true })) as Receipt;
    failed.value = !receipt.ok;
    message.value = receipt.ok ? L.releases.ship.mergeDone : `${L.releases.ship.mergeFailed} : ${receipt.error.message}`;
    await rel.refresh();
    await rel.loadDetail(id);
  }
  return { busy, message, failed, merge };
}
