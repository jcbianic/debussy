// Les extensions de l'instance (Réglages › Extensions) : lues au cœur (`GET /api/extensions`), jamais gardées en local. Pour la voix, l'état de
// l'installation (`bin/voice status`, la sortie de `bin/voice setup`) ; l'installation se lance par `POST /api/voice/setup` et se suit à la relecture.
import type { ExtensionsView } from "../../contract-guildery/extensions";
import { voiceFailure } from "../utils/voice";

export const EXTENSIONS_POLL_MS = 5_000;

export function useExtensions() {
  const gw = useGateway();
  const view = useState<ExtensionsView | null>("extensions-view", () => null);
  const error = useState("extensions-error", () => "");
  const installing = useState("extensions-installing", () => false);
  const live = computed(() => gw.live.value);
  const canInstall = computed(() => live.value && (view.value?.commands ?? []).includes("voice-setup"));

  async function read() {
    if (!live.value) return;
    try {
      view.value = await gw.get<ExtensionsView>("/api/extensions");
      error.value = "";
    } catch (e) {
      error.value = httpMessage(e);
    }
  }

  // Le geste : la passerelle répond 202 et lance l'installation en arrière-plan ; un refus (déjà en cours, déjà installée) vient dit en français.
  async function install(): Promise<string> {
    installing.value = true;
    try {
      const response = await fetch("/api/voice/setup", { method: "POST", headers: { "X-Guildery": "1", "Content-Type": "application/json" }, body: "{}" });
      return response.ok ? "" : await voiceFailure(response);
    } catch (e) {
      return (e as Error).message;
    } finally {
      installing.value = false;
      await read();
    }
  }

  usePoll(read, EXTENSIONS_POLL_MS);
  return { view, error, live, canInstall, installing, read, install };
}
