// Rôles et modèles (Réglages › Rôles et modèles) : lus au cœur (`GET /api/roles`, capacité `roles-models`), jamais gardés en local. En démo, un
// exemple à la même forme (`instance.profiles`, app/data/mock.ts) : la page le dit « exemple ». Le cœur ne sert pas ou ne répond pas : `error`.
import type { RolesView } from "../../contract-guildery/roles";

export const ROLES_POLL_MS = 10_000;

export function useRoles() {
  const gw = useGateway();
  const { instance } = useConsole();
  const live = computed(() => gw.live.value);
  // Servi par ce cœur : se teste par `provides`, jamais par `unavailable` (un cœur plus ancien ne connaît pas la capacité).
  const served = computed(() => live.value && gw.provides("roles-models"));
  const read = useState<RolesView | null>("roles-view", () => null);
  const error = useState("roles-error", () => "");
  const view = computed<RolesView | null>(() => (live.value ? read.value : instance.profiles));

  async function refresh() {
    if (!served.value) return;
    try {
      read.value = await gw.get<RolesView>("/api/roles");
      error.value = "";
    } catch (e) {
      error.value = httpMessage(e);
    }
  }

  usePoll(refresh, ROLES_POLL_MS);
  return { view, error, live, served, refresh };
}
