// Les interrupteurs de la v1 (Réglages › Interrupteurs, extension Guildery) : l'état est celui des fichiers-drapeaux de operating/, relu au cœur
// (`GET /api/switches`) jamais gardé en local ; chaque geste est une commande (`POST /api/command`), puis l'état est relu. Rien n'est simulé :
// sans cœur, ou sur un cœur qui ne les sert pas, la page le dit.
import type { Receipt } from "@contract";
import type { ExtensionCommand, ExtensionCommandKind, SwitchesView } from "../../contract-guildery/switches";

export const SWITCHES_POLL_MS = 15_000;

export function useSwitches() {
  const gw = useGateway();
  const bus = useCommand("switches");
  const view = useState<SwitchesView | null>("switches-view", () => null);
  const error = useState("switches-error", () => "");
  const busy = bus.state.busy;
  const live = computed(() => gw.live.value);
  const can = (kind: ExtensionCommandKind) => live.value && (view.value?.commands ?? []).includes(kind);

  async function read() {
    if (!live.value) return;
    try {
      view.value = await gw.get<SwitchesView>("/api/switches");
      error.value = "";
    } catch (e) {
      error.value = httpMessage(e);
    }
  }

  // Un geste : `key` désigne le bouton occupé ; le reçu revient tel quel (un refus du cœur aussi), l'état est relu dans tous les cas.
  async function act(key: string, command: ExtensionCommand): Promise<Receipt> {
    const { kind, ...payload } = command;
    return (await bus.run(kind, payload, { key, exclusive: true, refresh: read })) as Receipt;
  }

  usePoll(read, SWITCHES_POLL_MS);
  return { view, error, busy, live, can, read, act };
}
