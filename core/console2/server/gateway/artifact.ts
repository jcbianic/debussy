// Le relais des artefacts de preuve : le navigateur ne parle qu'au BFF de la console, qui relaie les images du cœur.
// Logique pure (sans Nitro) pour être testée ; la route `server/api/card/[task]/artifact/[...path].get.ts` n'est qu'une peau.
import type { ConsoleGateway, Snapshot } from "../../contract/contract.ts";
import { Unsupported, unreachable } from "./errors.ts";

// Les seuls en-têtes du cœur que l'on transmet : le type, le cache, et ce qui empêche un SVG de s'exécuter.
export const RELAYED_HEADERS = ["content-type", "cache-control", "content-security-policy", "x-content-type-options"] as const;

export type ArtifactRelay = { headers: Record<string, string>; body: ReadableStream<Uint8Array> | null };
// Le flux amont dit s'il est établi (`true`) ou rompu (`false`) : l'adaptateur http le fait, le mock n'a pas de liaison à rompre.
export type StreamOptions = { signal?: AbortSignal; onStatus?: (up: boolean) => void };
// Une passerelle capable de relayer en flux (l'adaptateur http) ; le mock n'en a pas.
export type RelayingGateway = Omit<ConsoleGateway, "subscribe"> & {
  subscribe(onSnapshot: (snapshot: Snapshot) => void, options?: StreamOptions): () => void;
  relayArtifact?(task: string, path: string): Promise<ArtifactRelay | undefined>;
  relayBrandIcon?(): Promise<ArtifactRelay | undefined>;
};

// Refus avant tout relais : `..`, antislash, `%2e`, `%5c`, octet nul ou contrôle, sous toutes ses formes (brute et décodée).
export function isDangerousPath(...candidates: string[]): boolean {
  return candidates.some((c) => {
    let decoded = c;
    try { decoded = decodeURIComponent(c); } catch { return true; }
    return [c, decoded].some((x) => /\.\.|\\|%2e|%5c|%00|[\u0000-\u001f]/i.test(x));
  });
}

export type RelayResult = { status: 200; headers: Record<string, string>; body: ReadableStream<Uint8Array> | null } | { status: 400 | 404 | 501 | 502; message: string };

export async function relayArtifact(gateway: RelayingGateway, task: string, path: string, rawPath = ""): Promise<RelayResult> {
  if (path === "" || task === "" || isDangerousPath(task, path, rawPath)) return { status: 400, message: "Chemin d'artefact refusé" };
  if (!gateway.relayArtifact) return { status: 404, message: "Cette console n'a pas de preuves visuelles (données simulées)" };
  let relay: ArtifactRelay | undefined;
  try {
    relay = await gateway.relayArtifact(task, path);
  } catch (error) {
    if (error instanceof Unsupported) return { status: error.status, message: error.message };
    return unreachable(error);
  }
  if (!relay) return { status: 404, message: "Artefact introuvable" };
  return { status: 200, headers: relay.headers, body: relay.body };
}

// L'icône que l'instance déclare : 404 sans déclaration (ou en démo mock), 502 si le cœur ne répond pas. La console retombe alors sur `/debussy.svg`.
export async function relayBrandIcon(gateway: RelayingGateway): Promise<RelayResult> {
  if (!gateway.relayBrandIcon) return { status: 404, message: "Cette console n'a pas d'icône d'instance (données simulées)" };
  let relay: ArtifactRelay | undefined;
  try {
    relay = await gateway.relayBrandIcon();
  } catch (error) {
    if (error instanceof Unsupported) return { status: error.status, message: error.message };
    return unreachable(error);
  }
  if (!relay) return { status: 404, message: "Aucune icône déclarée par l'instance" };
  return { status: 200, headers: relay.headers, body: relay.body };
}
