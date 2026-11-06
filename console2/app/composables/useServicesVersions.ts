// Instance › Machine › Services : le commit de chaque pièce et la pointe de origin/main (`GET /api/services`, passerelle versions_view.py), relus toutes les
// minutes (la passerelle garde la pointe 5 min). Une panne ou un cœur qui ne la sert pas laisse `view` vide : le bloc le dit et garde ses boutons.
import type { ServicesVersions } from "../utils/services";

export const SERVICES_VERSIONS_POLL_MS = 60_000;

export function useServicesVersions() {
  const gw = useGateway();
  const view = useState<ServicesVersions | null>("services-versions", () => null);
  const loaded = useState("services-versions-loaded", () => false);
  async function read() {
    if (!gw.live.value) return;
    try {
      view.value = await gw.get<ServicesVersions>("/api/services");
    } catch {
      view.value = null;
    }
    loaded.value = true;
  }
  usePoll(read, SERVICES_VERSIONS_POLL_MS);
  return { view, loaded };
}
