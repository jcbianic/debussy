import { computed } from "vue";
import type { CommandError, Receipt } from "@contract";
import { refusal } from "../utils/refusal.ts";
import { createCommand } from "./useCommand.ts";

// Délai pendant lequel le toast permet d'annuler, avant que le cœur ne reçoive « close ».
export const CLOSE_DELAY_MS = 6000;

type Deps = {
  close: (task: string) => Promise<Receipt>;
  // Affiche l'annonce avec son action « Annuler » ; renvoie de quoi la retirer.
  announce: (task: string, undo: () => void) => () => void;
  // Le refus du cœur, dit en français (`refusal` en production).
  explain: (e: CommandError) => string;
  // Tient la carte « fermée » à l'écran pendant le délai annulable ; rend de quoi la lever (annulation). Le geste est optimiste : la carte
  // n'attend pas le délai du toast pour bouger. L'envoi remplace cette surcouche par celle de la commande.
  hold?: (task: string) => () => void;
  delay?: number;
};

// Fermer une carte : toast annulable, comme le Go de l'Accueil (`useDeferredGo`) : le minuteur de la console fait foi, le toast Nuxt UI suspendant le sien au survol (d'où `duration: 0`), puis close(task), états « closing » et « error ».
export function createCloseCard(deps: Deps) {
  const bus = createCommand({ send: (command) => deps.close(command.task as string), explain: deps.explain });
  const closing = computed(() => bus.state.busy.value.close === true);
  const error = bus.state.error;

  async function closeCard(task: string): Promise<void> {
    if (closing.value) return;
    // La carte passe à « fermée » au geste (surcouche optimiste, MAPPING § 27) ; un refus la rend à son étape et rend le bouton (`error`).
    await bus.run("close", { task }, { delay: deps.delay ?? CLOSE_DELAY_MS, announce: (undo) => deps.announce(task, undo), ...(deps.hold ? { optimistic: () => deps.hold!(task) } : {}) });
  }

  return { closing, error, closeCard };
}

export function useCloseCard() {
  const { close, gw } = useConsole();
  const toast = useToast();
  return createCloseCard({
    close,
    hold: (task) => gw.hold(task, "close"),
    explain: refusal,
    announce: (task, undo) => {
      const id = `close-${task}-${Date.now()}`;
      toast.add({ id, title: `Fermeture de la carte ${task}`, description: "Ce qui tourne pour elle sera interrompu.", icon: "i-lucide-circle-x", color: "neutral", duration: 0, progress: false, close: false, actions: [{ label: "Annuler", color: "neutral", variant: "outline", onClick: undo }] });
      return () => toast.remove(id);
    },
  });
}
