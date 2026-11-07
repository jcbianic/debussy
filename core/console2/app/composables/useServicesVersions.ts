// Instance › Machine › Services : le commit de chaque pièce et la pointe de origin/main (`GET /api/services`, passerelle versions_view.py), relus toutes les
// 10 min (la passerelle garde la pointe 10 min) et dès que la passerelle répond. L'en-tête sonde ; la page Machine lit une fois (`{ poll: false }`). Une panne ou un cœur qui ne la sert pas laisse `view` vide : le bloc le dit et garde ses boutons.
import type { ServicesVersions } from "../utils/services";

export const SERVICES_VERSIONS_POLL_MS = 600_000;

export function useServicesVersions(opts: { poll?: boolean } = {}) {
  const gw = useGateway();
  const query = consoleQuery(useRuntimeConfig().public.buildId as string | undefined);
  const view = useState<ServicesVersions | null>("services-versions", () => null);
  async function read() {
    if (!gw.live.value) return;
    try {
      view.value = await gw.get<ServicesVersions>("/api/services", query);
    } catch {
      view.value = null;
    }
  }
  if (opts.poll !== false) {
    usePoll(read, SERVICES_VERSIONS_POLL_MS);
    watch(gw.live, (v) => { if (v) void read(); });
  }
  return { view, read };
}
