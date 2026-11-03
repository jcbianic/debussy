import type { Receipt } from "../../contract/contract";
import type { ReleaseCommand } from "../../contract-guildery/releases";

// Envoie une commande de release à la console (POST /api/command, comme useGateway.post) et rend son reçu. Un refus revient dans le reçu.
export function useGrillWrite() {
  const gw = useGateway();
  return (command: ReleaseCommand): Promise<Receipt> => gw.send(command);
}
