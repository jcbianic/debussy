import type { Receipt } from "../../contract/contract";
import type { ReleaseCommand } from "../../contract-guildery/releases";

// Envoie une commande de release à la console (POST /api/command, comme useGateway.post) et rend son reçu. Un refus revient dans le reçu.
export function useGrillWrite() {
  const bus = useCommand("release");
  return async (command: ReleaseCommand): Promise<Receipt> => {
    const { kind, ...payload } = command;
    return (await bus.run(kind, payload)) as Receipt;
  };
}
