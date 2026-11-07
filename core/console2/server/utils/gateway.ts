// Choisit l'adaptateur du seam ConsoleGateway : le cœur (CONSOLE_CORE_URL) ou le mock. Un seul pour tout le processus.
import { createHttpGateway } from "../gateway/http-gateway";
import { createHub, type Hub } from "../gateway/hub";
import { createMockGateway } from "../gateway/mock-gateway";
import type { ConsoleGateway } from "../../contract/contract";

let instance: ConsoleGateway | undefined;
let hub: Hub | undefined;

export function getGateway(): ConsoleGateway {
  if (!instance) {
    const url = useRuntimeConfig().coreUrl as string;
    instance = url ? createHttpGateway(url) : createMockGateway();
    console.log(url ? `Console : cœur ${url}` : "Console : données simulées (CONSOLE_CORE_URL absente)");
  }
  return instance;
}

// Le flux partagé par tous les onglets (un seul flux amont vers le cœur).
export const getHub = (): Hub => (hub ??= createHub(getGateway()));
