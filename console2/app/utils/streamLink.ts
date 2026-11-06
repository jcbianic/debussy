// Le lien du flux /api/stream, sans Vue : ouvrir la source, la surveiller (chien de garde), la rouvrir quand elle tombe, la garer quand l'onglet est caché.
// L'état (source, délais, onglet caché) est celui d'une instance, pas du module : useGateway en crée une pour la console, un test en crée autant qu'il veut avec une
// fausse source (`openSource`) et des délais courts. Ce que dit le flux (snapshot, différence) est donné à `onSnapshot` / `onDelta` : le lien ne le lit pas.
import { createWatchdog, STREAM_SILENCE_MS } from "./watchdog.ts";

export type LinkStatus = "idle" | "live" | "reconnecting";

// Ce que le lien demande à une source (EventSource, ou sa fausse).
export type SourceLike = {
  readyState: number;
  close(): void;
  addEventListener(type: string, listener: (event: { data?: unknown }) => void): void;
  onerror: ((event?: unknown) => void) | null;
};

export type StreamLinkDeps = {
  openSource: (url: string) => SourceLike;
  isHidden: () => boolean;
  // Appelle `listener` à chaque changement de visibilité de l'onglet ; branché une seule fois, à la première connexion.
  watchVisibility: (listener: () => void) => void;
  onStatus: (status: LinkStatus) => void;
  onSnapshot: (data: string) => void;
  onDelta: (data: string) => void;
  // Un signe de vie arrivé alors que rien n'est montré (onglet caché) : l'heure du dernier message.
  onSeen: () => void;
  // Une source fermée pour de bon (réponse d'erreur) : un coup d'œil à la santé de la console (un 401 recharge la page, donc le login).
  probe: () => void;
  closedState?: number;                 // readyState d'une source fermée (EventSource.CLOSED = 2)
  hiddenCloseMs?: number;               // caché depuis ce délai, on ferme la source (le cœur ne lui envoie plus rien)
  reopenMs?: number;                    // délai avant de rouvrir une source fermée
  silenceMs?: number;                   // un flux sans ping ni snapshot depuis ce délai est dit muet
};

// Un onglet caché ne parse ni ne réaffiche rien. Les différences se suivent (chacune part de la précédente) : il n'en garde aucune, note
// qu'il en a manqué, et au retour rouvre le flux, dont le premier message est le dernier état entier. Caché depuis plus de
// `hiddenCloseMs`, il ferme aussi son flux et le rouvre de même.
export const HIDDEN_CLOSE_MS = 60_000;
export const REOPEN_MS = 3000;

export function createStreamLink(deps: StreamLinkDeps) {
  const closedState = deps.closedState ?? 2;
  let source: SourceLike | undefined;
  let reopen: ReturnType<typeof setTimeout> | undefined;
  let parkTimer: ReturnType<typeof setTimeout> | undefined;
  let watchdog: ReturnType<typeof createWatchdog> | undefined;
  let missed = false;
  let wired = false;

  function open() {
    const es = (source = deps.openSource("/api/stream"));
    // Flux muet (ni ping ni snapshot) : on le dit, puis on ferme et on rouvre /api/stream.
    watchdog ??= createWatchdog(() => {
      deps.onStatus("reconnecting");
      source?.close();
      clearTimeout(reopen);
      open();
    }, deps.silenceMs ?? STREAM_SILENCE_MS);
    watchdog.arm();
    es.addEventListener("ping", () => watchdog?.arm());
    for (const name of ["snapshot", "delta"] as const) {
      es.addEventListener(name, (event) => {
        // Les messages d'un flux que l'on a refermé (resync) n'ont plus cours.
        if (es !== source) return;
        watchdog?.arm();
        if (deps.isHidden()) {
          // Rien à montrer : on ne parse rien, on note qu'il faudra l'état entier au retour.
          missed = true;
          deps.onSeen();
          deps.onStatus("live");
          return;
        }
        const data = event.data as string;
        if (name === "snapshot") deps.onSnapshot(data);
        else deps.onDelta(data);
      });
    }
    es.onerror = () => {
      if (es !== source) return;
      deps.onStatus("reconnecting");
      // Une réponse d'erreur ferme le flux pour de bon (pas de reconnexion native) : on le rouvre nous-mêmes.
      if (es.readyState === closedState) {
        es.close();
        deps.probe();
        clearTimeout(reopen);
        reopen = setTimeout(open, deps.reopenMs ?? REOPEN_MS);
      }
    };
  }

  // Ferme et rouvre : le premier message du nouveau flux est l'état entier.
  function resync() {
    watchdog?.stop();
    source?.close();
    clearTimeout(reopen);
    open();
  }

  function onVisibility() {
    clearTimeout(parkTimer);
    if (deps.isHidden()) {
      parkTimer = setTimeout(() => {
        source?.close();
        source = undefined;
        missed = true;
        watchdog?.stop();
        clearTimeout(reopen);
      }, deps.hiddenCloseMs ?? HIDDEN_CLOSE_MS);
      return;
    }
    if (!source) open();
    else if (missed) resync();
    missed = false;
  }

  // Ouvre le flux (une seule fois) et se met à l'écoute de la visibilité de l'onglet.
  function connect() {
    if (source) return;
    if (!wired) {
      wired = true;
      deps.watchVisibility(onVisibility);
    }
    open();
  }

  // Arrête tout (source, chien de garde, délais) : pour une instance qu'on jette, un test surtout. Le lien ne rouvre plus rien tant qu'on ne l'a pas reconnecté.
  function close() {
    watchdog?.stop();
    clearTimeout(reopen);
    clearTimeout(parkTimer);
    source?.close();
    source = undefined;
  }

  return { connect, resync, close, isOpen: () => !!source };
}
