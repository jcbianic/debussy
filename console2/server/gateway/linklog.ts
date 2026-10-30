// Le journal de la liaison console -> cœur : une ligne horodatée à chaque TRANSITION (connecté, flux muet, erreur, flux fermé, reconnexion),
// avec sa cause, pour dater et expliquer « le cœur n'est pas joignable ». Un cœur qui reste en panne ne fait pas une ligne par tentative :
// la première reconnexion est dite, puis seulement quand la cause change ou toutes les 30 tentatives ; le retour dit combien de temps a duré la coupure.
export type LinkState = "idle" | "connected" | "down";
export type LinkLog = {
  connected(): void;
  // `kind` : le flux s'est tu (silence), a échoué (erreur : réponse non valide, connexion refusée) ou s'est terminé (fermé par le cœur).
  broken(kind: "flux muet" | "erreur" | "flux fermé", cause: string): void;
  // Une nouvelle tentative va partir ; `cause` : pourquoi la précédente a échoué (pour ne pas répéter une cause identique).
  retrying(cause?: string): void;
  // Le flux est fermé volontairement (plus d'onglet) : la liaison repart de zéro, la prochaine ouverture dira « établie ».
  closed(): void;
  state(): LinkState;
};

export const stamp = (now: number = Date.now()) => new Date(now).toISOString();
const EVERY = 30;

export function createLinkLog(write: (line: string) => void = (line) => console.log(line), clock: () => number = Date.now): LinkLog {
  let state: LinkState = "idle";
  let since = 0;
  let attempts = 0;
  let lastCause = "";
  const say = (text: string) => write(`${stamp(clock())} Console : liaison avec le cœur ${text}`);
  return {
    connected() {
      if (state === "connected") return;
      const was = state;
      state = "connected";
      say(was === "down" ? `rétablie : connecté (coupée depuis ${Math.round((clock() - since) / 1000)} s, ${attempts} tentative${attempts > 1 ? "s" : ""})` : "établie : connecté");
      attempts = 0;
      lastCause = "";
    },
    broken(kind, cause) {
      if (state === "down") {
        // Déjà coupée : seule une cause nouvelle est dite.
        if (cause !== lastCause) { lastCause = cause; say(`toujours coupée : ${kind} (${cause})`); }
        return;
      }
      const first = state === "idle";
      state = "down";
      since = clock();
      attempts = 0;
      lastCause = cause;
      say(`${first ? "impossible à établir" : "coupée"} : ${kind} (${cause})`);
    },
    retrying(cause) {
      attempts += 1;
      if (attempts === 1 || attempts % EVERY === 0) say(`: reconnexion, tentative ${attempts}${cause ? ` (dernière cause : ${cause})` : ""}`);
    },
    closed() { state = "idle"; attempts = 0; lastCause = ""; },
    state: () => state,
  };
}
