import { ref } from "vue";
import type { Receipt } from "@contract";

// L'envoi d'une nouvelle tâche, optimiste : la modale se ferme au clic, un toast « Envoi au cadrage… » attend le reçu du cœur
// puis devient « Tâche <id> créée » ; un refus ou une panne rouvre la modale avec le texte saisi et l'alerte, rien n'est perdu.
type Deps = {
  send: (description: string, target: string) => Promise<Receipt>;
  // La modale : fermée et vidée au clic ; rouverte avec le texte et le refus en cas d'échec.
  close: () => void;
  restore: (text: string, target: string, error: string) => void;
  // Le toast d'envoi ; renvoie de quoi le passer en confirmation ou le retirer.
  pending: (target: string) => { created: (task: string | undefined) => void; dismiss: () => void };
};

export function createNewTaskSubmit(deps: Deps) {
  // Le garde-fou anti-double envoi : un seul envoi à la fois, même la modale rouverte entre-temps.
  const sending = ref(false);
  async function submit(text: string, target: string): Promise<void> {
    if (!text.trim() || sending.value) return;
    sending.value = true;
    deps.close();
    const toast = deps.pending(target);
    let receipt: Receipt;
    try {
      receipt = await deps.send(text, target);
    } catch (e) {
      receipt = { ok: false, error: { code: "unavailable", message: (e as Error).message || String(e) } };
    }
    sending.value = false;
    if (receipt.ok) { toast.created(receipt.task); return; }
    toast.dismiss();
    deps.restore(text, target, receipt.error.message);
  }
  return { sending, submit };
}
