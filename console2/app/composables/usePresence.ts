// La présence du Directeur (SUP-4, décision D7, OQ-7 « minimale ») : la console dit au cœur qu'il est là, sans dire ce qu'il fait.
// Un battement `POST /api/presence {route, active: true}` au plus une fois par BEAT_MS, seulement tant que la page est visible ET qu'une saisie
// (pointeur, clavier, molette, toucher, défilement) a eu lieu dans les IDLE_MS ; un seul `{active: false}` quand la page se cache après un
// battement actif. Le battement ne porte que le NOM de la route (jamais un chemin, un id, un texte, une coordonnée ni un défilement) et ce
// drapeau. Chaque appareil peut s'en retirer (Réglages › Apparence, préférence `debussy-presence`) : il n'envoie alors plus rien.
// La passerelle en tire runtime/presence.json et les événements `presence.span` (guildery.domain.presence) ; la v1 (bin/console, ux.py,
// memory/log/ux/) n'est ni lue ni reprise : elle est gelée, et ses analyses d'usage ne sont pas de ce périmètre.

export const BEAT_MS = 60_000;
export const IDLE_MS = 120_000;
export const PRESENCE_PREF = "debussy-presence";
const INPUTS = ["pointerdown", "keydown", "wheel", "touchstart", "scroll"] as const;

export type Beat = { route: string; active: boolean };
type Deps = {
  now: () => number;
  visible: () => boolean;
  // La préférence de l'appareil, et un vrai cœur (la démo ne bat pas).
  enabled: () => boolean;
  route: () => string;
  // Rend le statut HTTP (0 si la requête n'est pas partie).
  send: (beat: Beat) => Promise<number>;
};

// Le nom d'une route Nuxt (« board-tasks-id ») réduit à a-z, 0-9 et « - », 60 signes au plus ; « page » à défaut.
export function routeKind(name: unknown): string {
  if (typeof name !== "string") return "page";
  return name.toLowerCase().replace(/[^a-z0-9-]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 60) || "page";
}

export function createPresence(deps: Deps) {
  let lastInput: number | null = null;
  let lastBeat: number | null = null;
  let activeSent = false;   // un battement actif est parti depuis le dernier `active: false`
  let dead = false;         // le cœur ne sert pas /api/presence : on cesse

  async function send(active: boolean) {
    if (active) { lastBeat = deps.now(); activeSent = true; } else activeSent = false;
    const status = await deps.send({ route: deps.route(), active });
    if (status === 404 || status === 501) dead = true;
  }
  const can = () => !dead && deps.enabled();
  const recent = () => lastInput !== null && deps.now() - lastInput <= IDLE_MS;
  const due = () => lastBeat === null || deps.now() - lastBeat >= BEAT_MS / 2;

  // Une saisie : notée ; elle bat tout de suite si rien n'est parti depuis une demi-période.
  async function input() {
    lastInput = deps.now();
    if (can() && deps.visible() && due()) await send(true);
  }
  // Le minuteur (toutes les BEAT_MS).
  async function tick() {
    if (can() && deps.visible() && recent() && due()) await send(true);
  }
  // La page se cache : la plage se ferme d'un `active: false`, une seule fois. Revenue visible, elle attend une saisie.
  async function visibility() {
    if (!deps.visible() && activeSent && can()) await send(false);
  }
  return { input, tick, visibility };
}

// La préférence de l'appareil (un cookie, comme les autres préférences de la coque) : Réglages › Apparence la bascule.
export function usePresencePref() {
  return usePref<boolean>(PRESENCE_PREF, true);
}

// Monté UNE fois, par la coque (layouts/default.vue) : un second appel doublerait les écouteurs et les battements.
export function usePresence() {
  const on = usePresencePref();
  if (!import.meta.client) return { on };
  const gw = useGateway();
  const route = useRoute();
  const p = createPresence({
    now: () => Date.now(),
    visible: () => document.visibilityState === "visible",
    enabled: () => on.value !== false && gw.live.value,
    route: () => routeKind(route.name),
    send: (beat) => $fetch.raw("/api/presence", { method: "POST", body: beat, headers: { "X-Guildery": "1" }, ignoreResponseError: true })
      .then((r) => r.status, () => 0),
  });
  const onInput = () => void p.input();
  const onVisibility = () => void p.visibility();
  let timer: ReturnType<typeof setInterval> | undefined;
  onMounted(() => {
    for (const name of INPUTS) window.addEventListener(name, onInput, { passive: true, capture: true });
    document.addEventListener("visibilitychange", onVisibility);
    timer = setInterval(() => void p.tick(), BEAT_MS);
  });
  onBeforeUnmount(() => {
    for (const name of INPUTS) window.removeEventListener(name, onInput, { capture: true });
    document.removeEventListener("visibilitychange", onVisibility);
    clearInterval(timer);
  });
  return { on };
}
