// Le verdict du Directeur sur une PR de la release (commande `pr-verdict`) : valide le formulaire, envoie, dit le résultat. Un envoi à la fois.
// Le composant PullVerdict ne fait que lire cet état et poser ses champs : aucun appel au cœur n'est fait dans la présentation.
import type { Receipt } from "@contract";
import { prVerdictCommand, type PrVerdictChoice } from "~/utils/prVerdict";

export function usePrVerdict() {
  const bus = useCommand("pr-verdict");
  const V = L.releases.pull.verdictForm;
  const busy = computed(() => bus.state.busy.value["pr-verdict"] === true);
  const message = ref("");
  const failed = ref(false);

  // Vrai quand le cœur a pris le verdict (le composant vide alors son formulaire et prévient la page).
  async function submit(id: string, pr: number, choice: PrVerdictChoice | null, note: string): Promise<boolean> {
    const r = prVerdictCommand(id, pr, choice, note);
    if ("field" in r) { failed.value = true; message.value = r.field === "note" ? V.needNote : V.pick; return false; }
    failed.value = false; message.value = V.sending;
    const { kind, ...payload } = r.command;
    const receipt = (await bus.run(kind, payload)) as Receipt;
    failed.value = !receipt.ok;
    message.value = receipt.ok ? V.sent : `${V.failed} : ${receipt.error.message}`;
    return receipt.ok;
  }
  return { busy, message, failed, submit };
}
