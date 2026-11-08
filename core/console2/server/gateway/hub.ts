// Le flux du cœur, partagé par tous les onglets. Chaque onglet ouvrait son propre flux amont (relu, revalidé et resérialisé pour lui
// seul) et sondait le cœur toutes les 3 s en relisant tout le snapshot : le coût croissait avec le nombre d'onglets. Ici il n'y a
// qu'un flux amont, un snapshot validé et sérialisé une fois par révision, et la santé du cœur se lit sur ce flux (il se rompt ou se
// tait) au lieu d'être sondée. Après le snapshot entier de son arrivée, un onglet ne reçoit que ce qui a changé de révision en révision
// (`wire/delta.ts`), calculé et sérialisé une fois pour tous. Logique pure (sans Nitro) pour être testée ; `server/api/stream.get.ts` n'en est que la peau.
import type { Snapshot } from "../../contract/contract.ts";
import { diffSnapshots } from "../../wire/delta.ts";
import type { StreamOptions } from "./artifact.ts";
import { stamp } from "./linklog.ts";

export type HubSource = {
  snapshot(): Promise<Snapshot>;
  subscribe(onSnapshot: (snapshot: Snapshot) => void, options?: StreamOptions): () => void;
};

// Ce que reçoit un onglet : un événement (`snapshot` : l'état entier, `delta` : ce qui a changé depuis la révision précédente) avec son
// JSON, et la rupture du flux amont (il doit alors fermer le sien et se reconnecter).
export type HubEvent = "snapshot" | "delta";
export type HubListener = { send(event: HubEvent, json: string): void; down(): void };

// Un flux sans onglet reste ouvert ce temps-là : un rechargement de page ou une reconnexion ne relit pas tout le snapshot.
export const IDLE_GRACE_MS = 15_000;

export function createHub(source: HubSource, { graceMs = IDLE_GRACE_MS, log = (line) => console.log(line) }: { graceMs?: number; log?: (line: string) => void } = {}) {
  const listeners = new Set<HubListener>();
  const say = (text: string) => log(`${stamp()} Console : flux partagé ${text}`);
  // Le dernier snapshot, et son JSON entier, sérialisé à la demande (un onglet qui arrive, une différence trop grosse) et une fois.
  let last: { rev: number; snapshot: Snapshot; json?: string } | undefined;
  let upstream: AbortController | undefined;
  let idle: ReturnType<typeof setTimeout> | undefined;

  const fullJson = (entry: NonNullable<typeof last>) => (entry.json ??= JSON.stringify(entry.snapshot));

  function publish(snapshot: Snapshot) {
    if (last && snapshot.rev <= last.rev) return;
    const prev = last;
    const entry = (last = { rev: snapshot.rev, snapshot });
    if (listeners.size === 0) return;
    // Un onglet a reçu chaque révision depuis son arrivée : la différence depuis la précédente le met à jour. Sans différence possible
    // (trop de cartes changées, cartes sans identité), l'état entier.
    const delta = prev && diffSnapshots(prev.snapshot, snapshot);
    const message: [HubEvent, string] = delta ? ["delta", JSON.stringify(delta)] : ["snapshot", fullJson(entry)];
    for (const listener of [...listeners]) listener.send(...message);
  }

  // Le flux amont est rompu : plus rien n'est frais, les onglets se ferment (leur navigateur les rouvre, et dit « reconnexion »).
  function broken() {
    last = undefined;
    const gone = [...listeners];
    say(`rompu : ${gone.length} onglet${gone.length > 1 ? "s" : ""} fermé${gone.length > 1 ? "s" : ""}, ils se reconnectent`);
    listeners.clear();
    for (const listener of gone) listener.down();
    scheduleStop();
  }

  function start() {
    if (upstream) return;
    say("ouvert vers le cœur");
    upstream = new AbortController();
    source.subscribe(publish, { signal: upstream.signal, onStatus: (up) => { if (!up) broken(); } });
  }

  function stop() {
    if (upstream) say(`fermé vers le cœur : aucun onglet depuis ${graceMs / 1000} s`);
    upstream?.abort();
    upstream = undefined;
    last = undefined;
  }

  function scheduleStop() {
    clearTimeout(idle);
    if (listeners.size === 0) idle = setTimeout(stop, graceMs);
  }

  return {
    // Prêt à servir un onglet : un snapshot sain est connu, ou le cœur répond maintenant. Lève (avec sa cause) quand il ne répond pas.
    async ready(): Promise<void> {
      start();
      clearTimeout(idle);
      try {
        if (!last) publish(await source.snapshot());
      } catch (error) {
        say(`: lecture directe du cœur en échec (${(error as Error).message}), l'onglet reçoit 502`);
        throw error;
      } finally {
        // Ni un échec ni un onglet qui n'arrive pas ne laissent le flux amont ouvert pour personne.
        scheduleStop();
      }
    },
    // L'onglet reçoit tout de suite le dernier snapshot, puis chaque nouvelle révision. Rend le départ.
    join(listener: HubListener): () => void {
      clearTimeout(idle);
      if (!last) {
        // Le flux s'est rompu entre `ready` et ici : cet onglet n'a rien de frais à recevoir.
        listener.down();
        return () => {};
      }
      listeners.add(listener);
      listener.send("snapshot", fullJson(last));
      return () => {
        listeners.delete(listener);
        scheduleStop();
      };
    },
    // Ferme le flux amont tout de suite (arrêt du processus, tests).
    close() {
      clearTimeout(idle);
      listeners.clear();
      stop();
    },
  };
}

export type Hub = ReturnType<typeof createHub>;
