// Le seam côté client : un snapshot réactif, son flux, et l'envoi de commandes. Tout passe par le BFF (/api/*).
import { parseSnapshot, type Command, type CommandKind, type FutureFeature, type Receipt, type SettingsFeature, type Snapshot } from "@contract";
import { getCurrentInstance, isReactive, markRaw, toRaw } from "vue";

import type { ReleaseCommand } from "../../contract-guildery/releases";
import { isDelta, reconcile } from "../../wire/delta";
import { hasFeature, providesFeature } from "../utils/features";
import { applyPending, createOptimistic, type Pending } from "../utils/optimistic";
import { share } from "../utils/share";
import { createSetupOnce } from "../utils/setupOnce";
import { createWatchdog } from "../utils/watchdog";

export type LinkStatus = "idle" | "live" | "reconnecting";

// Un onglet caché ne parse ni ne réaffiche rien. Les différences se suivent (chacune part de la précédente) : il n'en garde aucune, note
// qu'il en a manqué, et au retour rouvre le flux, dont le premier message est le dernier état entier. Caché depuis plus de
// HIDDEN_CLOSE_MS, il ferme aussi son flux (le cœur ne lui envoie plus rien) et le rouvre de même.
const HIDDEN_CLOSE_MS = 60_000;

let source: EventSource | undefined;
let reopen: ReturnType<typeof setTimeout> | undefined;
let watchdog: ReturnType<typeof createWatchdog> | undefined;
let missed = false;
let parkTimer: ReturnType<typeof setTimeout> | undefined;
let wired = false;
let optimistic: ReturnType<typeof createOptimistic> | undefined;
// `useToast()` appelle `inject()` : seulement dans `setup()`. useGateway() est aussi appelé par le plugin Nuxt (hors composant) : le toast naît
// au premier appel fait dans un composant (sinon, un avertissement « inject() can only be used inside setup() » à chaque chargement de page).
const toaster = createSetupOnce(() => useToast(), () => !!getCurrentInstance());

export function useGateway() {
  // Le dernier snapshot reçu (`raw`), et les verdicts envoyés que le cœur n'a pas encore confirmés. `snapshot`, ce que lit toute la console,
  // est le premier avec les seconds posés dessus (utils/optimistic.ts) : la carte change d'étape au clic, sans attendre la passerelle.
  const raw = useState<Snapshot | null>("gw-snapshot", () => null);
  const pending = useState<Pending[]>("gw-optimistic", () => []);
  const snapshot = computed(() => applyPending(raw.value, pending.value));
  const status = useState<LinkStatus>("gw-status", () => "idle");
  const error = useState<string | null>("gw-error", () => null);
  // Instant du dernier snapshot reçu : sert à dire « dernières données il y a N s » quand le flux se coupe.
  const lastAt = useState<number | null>("gw-last-at", () => null);

  // Adopte un snapshot reçu. Il est lu, jamais muté : `markRaw` lui évite des proxys profonds (un accès coûtait un proxy par carte et
  // par champ), et `share` garde l'identité de tout ce qui n'a pas changé : seules les cartes qui ont bougé se recalculent et se réaffichent.
  function adopt(next: Snapshot) {
    const current = raw.value;
    const prev = current ? toRaw(current) : null;
    let merged = prev ? share(prev, next) : next;
    // Celui du rendu serveur arrive enveloppé de proxys profonds : on le remplace par un objet brut, même à contenu égal.
    if (current && isReactive(current) && merged === prev) merged = { ...prev };
    raw.value = markRaw(merged);
    lastAt.value = Date.now();
    error.value = null;
    optimistic?.observe();   // les verdicts que ce snapshot confirme (rev >= celle du reçu) sortent de la surcouche
  }

  async function refresh() {
    try {
      adopt(parseSnapshot(await $fetch("/api/state")));
    } catch (e) {
      error.value = httpMessage(e);
    }
  }

  // Flux en direct : le navigateur se reconnecte seul ; à chaque message on remplace l'état.
  function connect() {
    if (import.meta.server || source) return;
    if (!wired) {
      wired = true;
      document.addEventListener("visibilitychange", onVisibility);
    }
    open();
  }
  function applyData(data: string) {
    try {
      adopt(parseSnapshot(JSON.parse(data)));
      status.value = "live";
    } catch (e) {
      error.value = (e as Error).message;
    }
  }
  // Une différence part de la révision précédente : appliquée sur elle, ignorée si on a déjà mieux (une relecture directe a pu devancer),
  // et si un maillon manque, on rouvre le flux, dont le premier message est l'état entier. Le résultat est validé comme un snapshot reçu.
  function applyDelta(data: string) {
    try {
      const delta: unknown = JSON.parse(data);
      if (!isDelta(delta)) throw new Error("différence invalide reçue du cœur");
      const current = raw.value ? toRaw(raw.value) : null;
      const outcome = reconcile(current, delta);
      if (outcome.action === "resync") return resync();
      if (outcome.action === "apply") adopt(parseSnapshot(outcome.next));
      lastAt.value = Date.now();
      status.value = "live";
    } catch (e) {
      error.value = (e as Error).message;
      resync();
    }
  }
  function resync() {
    watchdog?.stop();
    source?.close();
    clearTimeout(reopen);
    open();
  }
  function onVisibility() {
    clearTimeout(parkTimer);
    if (document.hidden) {
      parkTimer = setTimeout(() => {
        source?.close();
        source = undefined;
        missed = true;
        watchdog?.stop();
        clearTimeout(reopen);
      }, HIDDEN_CLOSE_MS);
      return;
    }
    if (!source) open();
    else if (missed) resync();
    missed = false;
  }
  function open() {
    const es = (source = new EventSource("/api/stream"));
    // Flux muet (ni ping ni snapshot) : on le dit, puis on ferme et on rouvre /api/stream.
    watchdog ??= createWatchdog(() => {
      status.value = "reconnecting";
      source?.close();
      clearTimeout(reopen);
      open();
    });
    watchdog.arm();
    es.addEventListener("ping", () => watchdog?.arm());
    for (const name of ["snapshot", "delta"] as const) {
      es.addEventListener(name, (event) => {
        // Les messages d'un flux que l'on a refermé (resync) n'ont plus cours.
        if (es !== source) return;
        watchdog?.arm();
        if (document.hidden) {
          // Rien à montrer : on ne parse rien, on note qu'il faudra l'état entier au retour.
          missed = true;
          lastAt.value = Date.now();
          status.value = "live";
          return;
        }
        const data = (event as MessageEvent).data as string;
        if (name === "snapshot") applyData(data);
        else applyDelta(data);
      });
    }
    es.onerror = () => {
      if (es !== source) return;
      status.value = "reconnecting";
      // Une réponse d'erreur ferme le flux pour de bon (pas de reconnexion native) : on le rouvre nous-mêmes.
      if (es.readyState === EventSource.CLOSED) {
        es.close();
        void $fetch("/api/health").catch(() => {});   // un 401 (session perdue) recharge la page, donc le login ; sinon on rouvre le flux
        clearTimeout(reopen);
        reopen = setTimeout(open, 3000);
      }
    };
  }

  async function post(command: Command | ReleaseCommand): Promise<Receipt> {
    try {
      // Le BFF répond toujours par un reçu, même pour un refus (400, 409, 501, 503).
      return (await $fetch<Receipt>("/api/command", { method: "POST", body: command, headers: { "X-Guildery": "1" }, ignoreResponseError: true })) as Receipt;
    } catch (e) {
      return { ok: false, error: { code: "unavailable", message: (e as Error).message } };
    }
  }

  // Le verdict (et la fermeture) est optimiste : appliqué tout de suite, annulé si la commande échoue ou si aucun snapshot ne le confirme dans le délai.
  // Un refus revient dans le reçu (les appelants l'affichent) ; seul le défaut de confirmation est signalé d'ici.
  if (import.meta.client) toaster();
  if (import.meta.client) optimistic ??= createOptimistic({
    onChange: (next) => (pending.value = next),
    currentRev: () => raw.value?.rev ?? -1,
    refresh,
    onTimeout: (p) => toaster()?.add({ title: L.card.verdict.unconfirmed, description: `${p.task} : ${L.card.verdict.unconfirmedWhy}`, color: "warning", icon: "i-lucide-circle-alert" }),
    now: () => new Date().toISOString(),
    setTimer: (fn, ms) => setTimeout(fn, ms),
    clearTimer: (h) => clearTimeout(h as ReturnType<typeof setTimeout>),
  });
  const sending = (task: string) => pending.value.some((p) => p.task === task);
  // Tient la surcouche d'une fermeture pendant le différé annulable : rend de quoi la lever (annulation). L'envoi la remplace.
  const hold = (task: string, kind: "close"): (() => void) => optimistic?.hold(task, kind) ?? (() => {});

  async function send(command: Command | ReleaseCommand): Promise<Receipt> {
    if (command.kind === "verdict" && optimistic) return optimistic.run(command.task, command.verdict, command.note, () => post(command));
    // Fermer une carte : elle passe à « closed » au geste (le différé du toast « Annuler » la tient déjà, cf. `hold`), le cœur confirme ensuite.
    if (command.kind === "close" && optimistic) return optimistic.run(command.task, "close", undefined, () => post(command));
    return post(command);
  }

  // Lecture d'une route du BFF (`/api/*`) : le seul point par où le front lit le cœur. Les erreurs sont celles de `$fetch` (`httpStatus`, `httpMessage`).
  const get = <T>(path: string, query?: Record<string, string | number>): Promise<T> => $fetch<T>(path, query ? { query } : undefined) as Promise<T>;

  // Vrai cœur (CONSOLE_CORE_URL) ou démo mock : les écrans simulés n'existent que dans la démo.
  const dataSource = useState<"live" | "mock">("data-source", () => "mock");
  const live = computed(() => dataSource.value === "live");
  // `has` : fonctionnalités d'avant `Snapshot.features` (absentes de `unavailable`). `provides` : celles nées après, les Réglages
  // compris, servies seulement si le cœur les nomme (ADR 0012). Une fonctionnalité de Réglages se teste toujours par `provides`.
  const has = (feature: FutureFeature) => hasFeature(snapshot.value, feature);
  const provides = (feature: SettingsFeature) => providesFeature(snapshot.value, feature);
  const can = (kind: CommandKind) => !!snapshot.value?.capabilities.includes(kind);

  return { snapshot, status, error, lastAt, live, refresh, connect, get, send, sending, hold, has, provides, can };
}
