// Adaptateur « http » du seam ConsoleGateway : parle au cœur par /api/state, /api/stream et /api/command.
// Il valide tout ce qui arrive (parseSnapshot) : un cœur d'une autre version de contrat est refusé, pas deviné.
// Le cœur exige un Host 127.0.0.1:<port> et aucun en-tête Origin : l'URL de base doit donc être en 127.0.0.1.
import { parseSnapshot, type ArtifactFile, type CardDetailView, type Command, type ConsumptionRow, type EffectiveSettingsView, type HostView, type Receipt, type SessionDetailView, type SessionThreadView, type SessionView, type SettingsHistoryEntry, type SettingsSchemaView, type Snapshot } from "../../contract/contract.ts";
import type { MailCommand } from "../../contract-guildery/mail.ts";
import type { ExtensionCommand } from "../../contract-guildery/switches.ts";
import { Unsupported, routeMissing } from "./errors.ts";
import { createLinkLog, type LinkLog } from "./linklog.ts";
import { RELAYED_HEADERS, type ArtifactRelay, type RelayingGateway, type StreamOptions } from "./artifact.ts";

export { Unsupported, routeMissing };

// Le routeur du cœur répond `{"detail":"Not Found"}` à une route qu'il ne connaît pas ; une ressource inconnue sur une route servie répond
// `{ok:false,error:...}` (NOT_FOUND de la passerelle). Seule la première est une route absente : on ne l'invente pas, on la dit.
async function routeAbsent(response: Response): Promise<boolean> {
  if (response.status === 405 || response.status === 501) { await response.body?.cancel(); return true; }
  if (response.status !== 404) return false;
  const body = (await response.json().catch(() => undefined)) as { detail?: unknown; error?: unknown } | undefined;
  return body !== undefined && body !== null && typeof body === "object" && "detail" in body && !("error" in body);
}

// Le cœur écrit un battement toutes les 15 s : un flux muet depuis `silenceMs` (45 s, trois battements) est rompu, même si la connexion TCP dit le contraire.
export const STREAM_SILENCE_MS = 45_000;
// Ce que le serveur de la console sait de l'appelant et que le cœur ne peut pas voir : l'IP du navigateur (le cœur ne voit que la console).
// Le cœur ne la croit que si la console lui parle depuis cette machine (J3, contrôle d'accès des verdicts).
export type SendContext = { clientIp?: string; session?: string };
export const SESSION_HEADER = "x-guildery-session";
// Le cœur a refusé l'écriture faute de session valide (401) : la console répond 401 elle aussi, rien n'a été écrit.
export class SessionRequired extends Error {}
export const CLIENT_IP_HEADER = "x-guildery-client-ip";
export type HttpGatewayOptions = { fetch?: typeof fetch; reconnectMs?: number; silenceMs?: number; log?: LinkLog };

const isReceipt = (value: unknown): value is Receipt => {
  const r = value as Receipt | null;
  return typeof r === "object" && r !== null && typeof r.ok === "boolean" && (r.ok ? typeof r.rev === "number" : typeof r.error?.code === "string");
};

export function createHttpGateway(baseUrl: string, options: HttpGatewayOptions = {}): RelayingGateway {
  const base = baseUrl.replace(/\/+$/, "");
  const doFetch = options.fetch ?? fetch;
  // Une ligne par transition de la liaison (linklog.ts), pour tous les abonnements de ce processus.
  const link = options.log ?? createLinkLog();

  // L'artefact du cœur, en flux avec ses en-têtes : 404 = absent (undefined) ; toute autre réponse non valide est une panne (lève).
  async function relayArtifact(task: string, path: string): Promise<ArtifactRelay | undefined> {
    const url = `${base}/api/card/${encodeURIComponent(task)}/artifact/${path.split("/").map(encodeURIComponent).join("/")}`;
    const response = await doFetch(url, { headers: { accept: "image/*" } });
    if (routeMissing(response.status) && await routeAbsent(response.clone())) { await response.body?.cancel(); throw new Unsupported("Ce cœur ne sert pas les artefacts de preuve", 501); }
    if (response.status === 404) { await response.body?.cancel(); return undefined; }
    if (!response.ok) { await response.body?.cancel(); throw new Error(`le cœur répond ${response.status} sur un artefact`); }
    const headers: Record<string, string> = {};
    for (const name of RELAYED_HEADERS) { const v = response.headers.get(name); if (v !== null) headers[name] = v; }
    return { headers, body: response.body };
  }

  // L'icône d'instance du cœur, en flux : 404 = pas de déclaration (undefined) ; toute autre réponse non valide est une panne (lève).
  async function relayBrandIcon(): Promise<ArtifactRelay | undefined> {
    const response = await doFetch(`${base}/api/brand/icon`, { headers: { accept: "image/*" } });
    if (response.status === 404) { await response.body?.cancel(); return undefined; }
    if (!response.ok) { await response.body?.cancel(); throw new Error(`le cœur répond ${response.status} sur l'icône`); }
    const headers: Record<string, string> = {};
    for (const name of RELAYED_HEADERS) { const v = response.headers.get(name); if (v !== null) headers[name] = v; }
    return { headers, body: response.body };
  }

  return {
    relayArtifact,
    relayBrandIcon,
    // Version du contrat (`ConsoleGateway.artifact`) : le fichier entier.
    async artifact(task: string, path: string): Promise<ArtifactFile | undefined> {
      const relay = await relayArtifact(task, path);
      if (!relay) return undefined;
      const bytes = new Uint8Array(await new Response(relay.body).arrayBuffer());
      return { type: relay.headers["content-type"] ?? "application/octet-stream", bytes, immutable: /immutable/.test(relay.headers["cache-control"] ?? "") };
    },

    async snapshot() {
      const response = await doFetch(`${base}/api/state`, { headers: { accept: "application/json" } });
      if (!response.ok) throw new Error(`le cœur répond ${response.status} sur /api/state`);
      return parseSnapshot(await response.json());
    },

    // Le détail d'une carte : 404 = tâche inconnue (undefined) ; toute autre réponse non valide est une panne (lève).
    async card(task: string) {
      const response = await doFetch(`${base}/api/card/${encodeURIComponent(task)}`, { headers: { accept: "application/json" } });
      if (response.status === 404) return undefined;
      if (!response.ok) throw new Error(`le cœur répond ${response.status} sur /api/card/${task}`);
      const body = (await response.json()) as Partial<CardDetailView> | null;
      // Tolérant : seuls `task` et `rev` sont exigés, chaque section est optionnelle (ADR 0004).
      if (typeof body !== "object" || body === null || typeof body.task !== "string" || typeof body.rev !== "string") throw new Error("détail de carte invalide reçu du cœur");
      return body as CardDetailView;
    },

    // La machine, échantillonnée par le cœur à l'appel. 404 = ce cœur ne la lit pas (`Unsupported`) ; autre réponse invalide = panne (lève).
    async host(): Promise<HostView> {
      const response = await doFetch(`${base}/api/host`, { headers: { accept: "application/json" } });
      if (routeMissing(response.status)) { await response.body?.cancel(); throw new Unsupported("ce cœur ne lit pas la machine", response.status === 404 ? 404 : 501); }
      if (!response.ok) { await response.body?.cancel(); throw new Error(`le cœur répond ${response.status} sur /api/host`); }
      const body = (await response.json()) as Partial<HostView> | null;
      if (typeof body !== "object" || body === null || typeof body.cpu?.percent !== "number" || typeof body.mem?.totalGb !== "number" || typeof body.sessions?.max !== "number") throw new Error("échantillon de machine invalide reçu du cœur");
      return body as HostView;
    },

    // Les sessions récentes. 404 = le cœur ne les liste pas (`Unsupported`) ; autre réponse invalide = panne.
    async sessions(): Promise<SessionView[]> {
      const response = await doFetch(`${base}/api/sessions`, { headers: { accept: "application/json" } });
      if (routeMissing(response.status)) { await response.body?.cancel(); throw new Unsupported("ce cœur ne liste pas les sessions", response.status === 404 ? 404 : 501); }
      if (!response.ok) { await response.body?.cancel(); throw new Error(`le cœur répond ${response.status} sur /api/sessions`); }
      const body = (await response.json()) as { sessions?: SessionView[] } | null;
      if (typeof body !== "object" || body === null || !Array.isArray(body.sessions)) throw new Error("liste de sessions invalide reçue du cœur");
      return body.sessions;
    },

    // La consommation des `days` derniers jours. 404 = le cœur ne la sert pas (`Unsupported`) ; autre réponse invalide = panne.
    async consumption(days: number): Promise<ConsumptionRow[]> {
      const response = await doFetch(`${base}/api/consumption?days=${days}`, { headers: { accept: "application/json" } });
      if (routeMissing(response.status)) { await response.body?.cancel(); throw new Unsupported("ce cœur ne sert pas la consommation", response.status === 404 ? 404 : 501); }
      if (!response.ok) { await response.body?.cancel(); throw new Error(`le cœur répond ${response.status} sur /api/consumption`); }
      const body = (await response.json()) as { rows?: ConsumptionRow[] } | null;
      if (typeof body !== "object" || body === null || !Array.isArray(body.rows)) throw new Error("consommation invalide reçue du cœur");
      return body.rows;
    },

    // Les Réglages en lecture (ADR 0012). 404 = le cœur ne les sert pas (`Unsupported`) ; autre réponse invalide = panne.
    async settings(): Promise<EffectiveSettingsView> {
      const response = await doFetch(`${base}/api/settings`, { headers: { accept: "application/json" } });
      if (routeMissing(response.status)) { await response.body?.cancel(); throw new Unsupported("ce cœur ne sert pas les réglages", response.status === 404 ? 404 : 501); }
      if (!response.ok) { await response.body?.cancel(); throw new Error(`le cœur répond ${response.status} sur /api/settings`); }
      const body = (await response.json()) as Partial<EffectiveSettingsView> | null;
      if (typeof body !== "object" || body === null || !Array.isArray(body.values) || typeof body.manifest !== "string") throw new Error("réglages invalides reçus du cœur");
      return body as EffectiveSettingsView;
    },

    async settingsSchema(): Promise<SettingsSchemaView> {
      const response = await doFetch(`${base}/api/settings/schema`, { headers: { accept: "application/json" } });
      if (routeMissing(response.status)) { await response.body?.cancel(); throw new Unsupported("ce cœur ne sert pas le schéma des réglages", response.status === 404 ? 404 : 501); }
      if (!response.ok) { await response.body?.cancel(); throw new Error(`le cœur répond ${response.status} sur /api/settings/schema`); }
      const body = (await response.json()) as Partial<SettingsSchemaView> | null;
      if (typeof body !== "object" || body === null || typeof body.schema !== "number" || !Array.isArray(body.keys)) throw new Error("schéma de réglages invalide reçu du cœur");
      return body as SettingsSchemaView;
    },

    async settingsHistory(limit: number): Promise<SettingsHistoryEntry[]> {
      const response = await doFetch(`${base}/api/settings/history?limit=${limit}`, { headers: { accept: "application/json" } });
      if (routeMissing(response.status)) { await response.body?.cancel(); throw new Unsupported("ce cœur ne sert pas l'historique des réglages", response.status === 404 ? 404 : 501); }
      if (!response.ok) { await response.body?.cancel(); throw new Error(`le cœur répond ${response.status} sur /api/settings/history`); }
      const body = (await response.json()) as { entries?: SettingsHistoryEntry[] } | null;
      if (typeof body !== "object" || body === null || !Array.isArray(body.entries)) throw new Error("historique de réglages invalide reçu du cœur");
      return body.entries;
    },

    // Le détail d'une session : 404 = inconnue (undefined) ; toute autre réponse non valide est une panne.
    async session(id: string): Promise<SessionDetailView | undefined> {
      const response = await doFetch(`${base}/api/session/${encodeURIComponent(id)}`, { headers: { accept: "application/json" } });
      if (response.status === 404) { await response.body?.cancel(); return undefined; }
      if (!response.ok) { await response.body?.cancel(); throw new Error(`le cœur répond ${response.status} sur /api/session/${id}`); }
      const body = (await response.json()) as Partial<SessionDetailView> | null;
      if (typeof body !== "object" || body === null || typeof body.id !== "string" || !Array.isArray(body.events)) throw new Error("détail de session invalide reçu du cœur");
      return body as SessionDetailView;
    },

    // Le fil d'une session (écart local n° 2) : 404 = inconnue ou non exposée (undefined) ; toute autre réponse non valide est une panne.
    async sessionThread(id: string): Promise<SessionThreadView | undefined> {
      const response = await doFetch(`${base}/api/session/${encodeURIComponent(id)}/thread`, { headers: { accept: "application/json" } });
      if (response.status === 404) { await response.body?.cancel(); return undefined; }
      if (!response.ok) { await response.body?.cancel(); throw new Error(`le cœur répond ${response.status} sur /api/session/${id}/thread`); }
      const body = (await response.json()) as Partial<SessionThreadView> | null;
      if (typeof body !== "object" || body === null || typeof body.live !== "boolean" || !Array.isArray(body.steps)) throw new Error("fil de session invalide reçu du cœur");
      return body as SessionThreadView;
    },

    async send(command: Command | ExtensionCommand | MailCommand, context: SendContext = {}) {
      const headers: Record<string, string> = { "content-type": "application/json" };
      if (context.clientIp) headers[CLIENT_IP_HEADER] = context.clientIp;
      if (context.session) headers[SESSION_HEADER] = context.session;
      const response = await doFetch(`${base}/api/command`, { method: "POST", headers, body: JSON.stringify(command) });
      if (response.status === 401) { await response.body?.cancel(); throw new SessionRequired("session absente ou expirée"); }
      const body: unknown = await response.json().catch(() => undefined);
      // Les refus métier (400, 403, 409, 413, 501, 503) portent aussi un reçu ; autre chose est une panne.
      if (!isReceipt(body)) throw new Error(`réponse inattendue du cœur (${response.status}) sur /api/command`);
      return body;
    },

    subscribe(onSnapshot, { signal, onStatus }: StreamOptions = {}) {
      const stopped = new AbortController();
      const stop = () => stopped.abort();
      signal?.addEventListener("abort", stop, { once: true });
      // Seules les transitions sont dites : `true` quand le flux s'établit, `false` quand il se rompt (une fois par rupture).
      let up = false;
      const report = (now: boolean) => {
        if (now !== up) { up = now; onStatus?.(now); }
      };

      void (async () => {
        while (!stopped.signal.aborted) {
          // Une tentative a son propre arrêt : le silence la coupe sans arrêter l'abonnement.
          const attempt = new AbortController();
          let silence: ReturnType<typeof setTimeout> | undefined;
          const arm = () => { clearTimeout(silence); silence = setTimeout(() => attempt.abort(new Error(`flux muet depuis ${(options.silenceMs ?? STREAM_SILENCE_MS) / 1000} s`)), options.silenceMs ?? STREAM_SILENCE_MS); };
          try {
            const response = await doFetch(`${base}/api/stream`, { headers: { accept: "text/event-stream" }, signal: AbortSignal.any([stopped.signal, attempt.signal]) });
            if (!response.ok || !response.body) throw new Error(`le cœur répond ${response.status} sur /api/stream`);
            report(true);
            link.connected();
            arm();
            const reader = response.body.getReader();
            const decoder = new TextDecoder();
            let buffer = "";
            for (;;) {
              const { value, done } = await reader.read();
              if (done) break;
              arm();
              buffer += decoder.decode(value, { stream: true });
              for (let end = buffer.indexOf("\n\n"); end !== -1; end = buffer.indexOf("\n\n")) {
                const block = buffer.slice(0, end);
                buffer = buffer.slice(end + 2);
                const data = block.split("\n").filter((l) => l.startsWith("data: ")).map((l) => l.slice(6)).join("\n");
                if (block.includes("event: snapshot") && data) onSnapshot(parseSnapshot(JSON.parse(data)) as Snapshot);
              }
            }
            report(false);
            link.broken("flux fermé", "le cœur a terminé le flux");
          } catch (error) {
            if (stopped.signal.aborted) { link.closed(); return; }
            report(false);
            const silent = attempt.signal.aborted && attempt.signal.reason instanceof Error;
            const cause = (attempt.signal.reason as Error | undefined)?.message ?? (error as Error).message;
            link.broken(silent ? "flux muet" : "erreur", cause);
          } finally {
            clearTimeout(silence);
          }
          await new Promise((r) => setTimeout(r, options.reconnectMs ?? 1000));
          if (!stopped.signal.aborted) link.retrying();
        }
      })();
      return stop;
    },
  };
}
