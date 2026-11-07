// Les extensions de l'instance (Réglages › Extensions) : lues au cœur (`GET /api/extensions`), jamais gardées en local. Pour la voix, l'état de
// l'installation (`bin/voice status`, la sortie de `bin/voice setup`) ; l'installation se lance par `POST /api/voice/setup` et se suit à la relecture.
// Discord et le VPN se coupent et se rallument par `switch-set` (le même interrupteur que Réglages › Interrupteurs) ; la voix, par `POST /api/voice/state` ; elle se désinstalle par `POST /api/voice/remove`.
import type { Receipt } from "@contract";
import type { ExtensionsView } from "../../contract-guildery/extensions";
import type { SwitchName } from "../../contract-guildery/switches";
import { switchCommand } from "../utils/switches";
import { voiceFailure } from "../utils/voice";

export const EXTENSIONS_POLL_MS = 5_000;

export function useExtensions() {
  const gw = useGateway();
  const bus = useCommand("extensions");
  const view = useState<ExtensionsView | null>("extensions-view", () => null);
  const error = useState("extensions-error", () => "");
  const installing = useState("extensions-installing", () => false);
  const switching = useState("extensions-voice-switching", () => false);
  const removing = useState("extensions-voice-removing", () => false);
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

  // Couper ou rallumer Discord ou le VPN : le reçu revient tel quel (un refus du cœur aussi), la page est relue dans tous les cas.
  async function setSwitch(name: SwitchName, enabled: boolean): Promise<Receipt> {
    const { kind, ...payload } = switchCommand(name, enabled);
    return (await bus.run(kind, payload, { key: name, exclusive: true, refresh: read })) as Receipt;
  }

  // Couper ou rallumer la voix (le drapeau VOICE_OFF, rien n'est désinstallé) : le refus de la passerelle (déjà coupée…) vient dit en français ;
  // la page est relue dans tous les cas, le micro et la lecture suivent la fonction « voice » du cœur.
  async function setVoice(enabled: boolean): Promise<string> {
    switching.value = true;
    try {
      const response = await fetch("/api/voice/state", { method: "POST", headers: { "X-Guildery": "1", "Content-Type": "application/json" }, body: JSON.stringify({ enabled }) });
      return response.ok ? "" : await voiceFailure(response);
    } catch (e) {
      return (e as Error).message;
    } finally {
      switching.value = false;
      await read();
    }
  }

  // Désinstaller la voix (`bin/voice remove` : plusieurs Go effacés, la passerelle attend la fin) : le refus (installation, dictée ou lecture en
  // cours, autre bin/voice) vient dit en français ; la page est relue dans tous les cas, la ligne dit alors « non installée ».
  async function removeVoice(): Promise<string> {
    removing.value = true;
    try {
      const response = await fetch("/api/voice/remove", { method: "POST", headers: { "X-Guildery": "1", "Content-Type": "application/json" }, body: "{}" });
      return response.ok ? "" : await voiceFailure(response);
    } catch (e) {
      return (e as Error).message;
    } finally {
      removing.value = false;
      await read();
    }
  }

  usePoll(read, EXTENSIONS_POLL_MS);
  return { view, error, live, canInstall, installing, switching, removing, busy: bus.state.busy, read, install, setSwitch, setVoice, removeVoice };
}
