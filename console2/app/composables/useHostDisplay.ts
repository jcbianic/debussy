import type { HostView } from "@contract";
import { system as seedSystem } from "~/data/mock";

// La machine telle que les écrans l'affichent, et sa pression. L'échantillon réel est lu et relu par `useHost` (état `host-sample`) ;
// ici on ne fait que le présenter, ou servir celui de la démo.
export function useHostDisplay() {
  const gw = useGateway();
  const hostSample = useState<HostView | null>("host-sample", () => null);
  const host = computed(() => (gw.has("host") ? (gw.live.value ? hostOf(hostSample.value) : seedSystem.host as HostDisplay) : null));
  const pressure = computed(() => pressureOf(host.value));
  return { host, pressure };
}
