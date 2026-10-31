// Les interrupteurs de la v1 (Réglages › Interrupteurs, extension Guildery) : l'état est celui des fichiers-drapeaux de operating/, relu au cœur
// (`GET /api/switches`) jamais gardé en local ; chaque geste est une commande (`POST /api/command`), puis l'état est relu. Rien n'est simulé :
// sans cœur, ou sur un cœur qui ne les sert pas, la page le dit.
import type { Receipt } from "@contract";
import type { ReleaseCommand, ReleaseCommandKind, SwitchesView } from "../../contract-guildery/releases";

export const SWITCHES_POLL_MS = 15_000;

export function useSwitches() {
  const gw = useGateway();
  const send = useGrillWrite();
  const view = useState<SwitchesView | null>("switches-view", () => null);
  const error = useState("switches-error", () => "");
  const busy = useState<Record<string, boolean>>("switches-busy", () => ({}));
  const live = computed(() => gw.live.value);
  const can = (kind: ReleaseCommandKind) => live.value && (view.value?.commands ?? []).includes(kind);

  async function read() {
    if (!live.value) return;
    try {
      view.value = await $fetch<SwitchesView>("/api/switches");
      error.value = "";
    } catch (e) {
      error.value = (e as { data?: { message?: string } }).data?.message ?? (e as Error).message;
    }
  }

  // Un geste : `key` désigne le bouton occupé ; le reçu revient tel quel (un refus du cœur aussi), l'état est relu dans tous les cas.
  async function act(key: string, command: ReleaseCommand): Promise<Receipt> {
    if (busy.value[key]) return { ok: false, error: { code: "conflict", message: "geste déjà en cours" } };
    busy.value = { ...busy.value, [key]: true };
    try {
      return await send(command);
    } finally {
      busy.value = { ...busy.value, [key]: false };
      await read();
    }
  }

  usePoll(read, SWITCHES_POLL_MS);
  return { view, error, busy, live, can, read, act };
}
