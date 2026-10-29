import { ref } from "vue";
import type { CommandError, Receipt } from "@contract";
import { refusal } from "../utils/refusal.ts";

// Délai pendant lequel le toast permet d'annuler, avant que le cœur ne reçoive « close ».
export const CLOSE_DELAY_MS = 6000;

type Deps = {
  close: (task: string) => Promise<Receipt>;
  // Affiche l'annonce avec son action « Annuler » ; renvoie de quoi la retirer.
  announce: (task: string, undo: () => void) => () => void;
  // Le refus du cœur, dit en français (`refusal` en production).
  explain: (e: CommandError) => string;
  delay?: number;
};

// Fermer une carte : toast annulable, comme le Go de l'Accueil (`useDeferredGo`) : le minuteur de la console fait foi, le toast Nuxt UI suspendant le sien au survol (d'où `duration: 0`), puis close(task), états « closing » et « error ».
export function createCloseCard(deps: Deps) {
  const closing = ref(false);
  const error = ref("");

  function closeCard(task: string): Promise<void> {
    if (closing.value) return Promise.resolve();
    closing.value = true;
    error.value = "";
    return new Promise<void>((resolve) => {
      let dismiss = () => {};
      const timer = setTimeout(async () => {
        dismiss();
        const receipt = await deps.close(task);
        // Une carte fermée quitte l'étape au snapshot suivant ; un refus rend le bouton.
        if (!receipt.ok) error.value = deps.explain(receipt.error);
        closing.value = false;
        resolve();
      }, deps.delay ?? CLOSE_DELAY_MS);
      dismiss = deps.announce(task, () => {
        clearTimeout(timer);
        dismiss();
        closing.value = false;
        resolve();
      });
    });
  }

  return { closing, error, closeCard };
}

export function useCloseCard() {
  const { close } = useConsole();
  const toast = useToast();
  return createCloseCard({
    close,
    explain: refusal,
    announce: (task, undo) => {
      const id = `close-${task}-${Date.now()}`;
      toast.add({ id, title: `Fermeture de la carte ${task}`, description: "Ce qui tourne pour elle sera interrompu.", icon: "i-lucide-circle-x", color: "neutral", duration: 0, progress: false, close: false, actions: [{ label: "Annuler", color: "neutral", variant: "outline", onClick: undo }] });
      return () => toast.remove(id);
    },
  });
}
