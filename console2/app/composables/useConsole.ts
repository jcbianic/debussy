import { instance, allSessions, allThreads } from "~/data/mock";
import { effectScope, type ComputedRef } from "vue";
import { contextsOf, stepsOf, toCard } from "~/utils/cards";
import { featuredOf, needsHuman } from "~/utils/home";
import { sendCommand, toThread } from "~/utils/mail";
import { stable } from "~/utils/stable";
import type { CardView } from "@contract";
import type { Card, Message, Session, Thread } from "~/data/types";

// Les vues du snapshot que tous les composants lisent. `useConsole` est appelé par une quarantaine de fichiers, donc une fois par tuile de
// carte : ces calculs vivent ici, une fois par application Nuxt (un par requête côté serveur : rien ne se mélange entre utilisateurs).
// Une carte du snapshot, mise à la forme de la console : une vue inchangée (même objet d'un snapshot à l'autre, voir `share`) à la même
// heure rend la même carte, et les tuiles qui la reçoivent en prop ne se réaffichent pas. Seule l'horloge (`sinceMin`) la renouvelle.
type Views = { cards: ComputedRef<Card[]>; steps: ComputedRef<ReturnType<typeof stepsOf>>; contexts: ComputedRef<ReturnType<typeof contextsOf>> };
const viewsOf = new WeakMap<object, Views>();

function sharedViews(): Views {
  const app = useNuxtApp();
  const known = viewsOf.get(app);
  if (known) return known;
  const snap = useGateway().snapshot;
  const nowMs = useState("now", () => Date.now());
  const built = new WeakMap<CardView, { now: number; card: Card }>();
  const cardOf = (c: CardView, now: number): Card => {
    const hit = built.get(c);
    if (hit?.now === now) return hit.card;
    const card = toCard(c, now);
    built.set(c, { now, card });
    return card;
  };
  // Hors du composant qui l'appelle en premier : ces calculs lui survivent.
  const views = effectScope(true).run((): Views => ({
    cards: stable(() => [snap.value?.cards, nowMs.value] as const, (list, now) => (list ?? []).map((c) => cardOf(c, now))),
    steps: stable(() => [snap.value?.steps] as const, (list) => stepsOf(list ?? [])),
    contexts: stable(() => [snap.value?.contexts] as const, (list) => contextsOf(list ?? [])),
  }))!;
  viewsOf.set(app, views);
  return views;
}

// Le magasin de la console : tout ce que la passerelle fournit vient de son snapshot ; ce qu'elle ne fournit pas
// (sessions, conversations, machine, contextes, interrupteur) reste local et n'apparaît que si le cœur le produit.
// Il assemble les composables par préoccupation (agents, versions, quota, machine, filtre de contexte, board) en un seul objet.
export function useConsole() {
  const gw = useGateway();
  const snap = gw.snapshot;
  // « MAURICIO » est l'instance de la démo ; branchée à un cœur, la console est celle du Guildery (le snapshot ne nomme pas l'instance).
  const named = Object.defineProperties({ ...instance }, {
    name: { enumerable: true, get: () => (gw.live.value ? "guildery" : instance.name) },
    label: { enumerable: true, get: () => (gw.live.value ? "GUILDERY" : instance.label) },
  }) as typeof instance;
  const has = gw.has;

  // Cartes, étapes et contextes du snapshot : calculés une fois pour toute l'application, pas une fois par composant.
  const { cards, steps, contexts } = sharedViews();

  // Données locales de ce que le cœur ne produit pas encore : visibles seulement si la passerelle les annonce disponibles.
  const localSessions = useState<Session[]>("sessions", () => structuredClone(allSessions));
  const localThreads = useState<Thread[]>("threads", () => structuredClone(allThreads));
  // Les sessions simulées (forme du prototype) n'existent que dans la démo ; sur un cœur, les sessions réelles passent par `useSessions`.
  const sessions = computed(() => (has("sessions") && !gw.live.value ? localSessions.value : []));
  // Les conversations : simulées dans la démo ; sur un cœur qui sert le courrier, ses fils directs (messages chargés à l'ouverture d'un fil).
  // Le drapeau `conversations` reste éteint sur un cœur : le dock et le fil de session restent masqués.
  const mail = useMail();
  const mailLive = computed(() => !has("conversations") && mail.available.value);
  const nowMs = useState("now", () => Date.now());
  const mailThreads = computed(() => {
    const v = mail.view.value;
    if (!mailLive.value || !v) return [];
    const people = { recipients: v.recipients, me: L.mail.me };
    return v.threads.map((r) => ({ row: r, thread: toThread(r, mail.threads.value[r.id], nowMs.value, people) }));
  });
  const threads = computed(() => (has("conversations") ? localThreads.value : mailThreads.value.filter((t) => !t.row.archived).map((t) => t.thread)));

  const { endTarget, account, quota, quotaBusy, refreshQuota } = useQuota();
  const { host, pressure } = useHostDisplay();
  const { versions, drift, updating, update } = useVersions();
  const system = computed(() => ({ account: account.value, quota: quota.value, host: host.value, versions: versions.value }));

  const { context, contextInfo, inCtx } = useContextFilter(contexts);
  const vCards = computed(() => inCtx(cards.value));
  const vSessions = computed(() => inCtx(sessions.value));
  const vThreads = computed(() => inCtx(threads.value));

  const { agentsOn, agentsOffSince, agentsReason, agentsBusy, agentsSwitch, setAgents, contextAgents, setContextAgents } = useAgentsSwitch();
  const { selfCards, prodCards, columnsFor, pipeline, waitingSelf, waitingProd, folded, density } = useBoardColumns({ cards, steps, context, contexts });

  // Sessions en cours : le compteur du cœur (`sessionsRunning`), ou celui de la démo simulée.
  const runningSessions = computed(() => (gw.live.value ? snap.value?.sessionsRunning ?? 0 : sessions.value.filter((s) => s.state === "running" || s.state === "waiting-human").length));

  // Nouvelle tâche : un problème décrit en quelques phrases ; une session de cadrage en fait une proposition.
  // La relance passe par le cœur : la carte repart quand le snapshot suivant arrive, pas avant.
  const retry = (task: string) => gw.send({ kind: "retry", task });
  // La tâche naît dans le contexte actif ; « Tous » et « Self » : pas de contexte, la carte reste dans Self.
  const addProblem = (description: string, ctx: string = context.value, cardMode?: "classic" | "orchestrated", screen?: string) => gw.send({ kind: "problem", description, ...(ctx === "all" || ctx === "self" ? {} : { context: ctx }), ...(cardMode && (ctx === "all" || ctx === "self") ? { cardMode } : {}), ...(screen && (ctx === "all" || ctx === "self") ? { screen } : {}) });

  // Le plus ancien cadrage en attente de verdict du contexte actif : la prochaine chose à faire pour l'humain (même règle que l'Accueil).
  const nextVerdict = computed(() => featuredOf(cards.value, context.value));
  const card = (id: string) => cards.value.find((c) => c.task === id);
  const session = (id?: string) => sessions.value.find((s) => s.id === id);
  // Une conversation archivée du courrier s'ouvre aussi (la liste ne la montre que repliée).
  const thread = (id: string) => threads.value.find((t) => t.id === id) ?? mailThreads.value.find((t) => t.row.id === id)?.thread;
  const threadFor = (ref: string) => threads.value.find((t) => t.ref === ref);
  // Ce qui attend l'humain dans le contexte actif : cadrages à trancher et cartes bloquées. Un seul compte pour la sidebar et l'Accueil.
  const waitingYou = computed(() => vCards.value.filter(needsHuman).length);

  // Le verdict passe par le cœur : la carte bouge quand le snapshot suivant arrive, pas avant.
  const verdict = (task: string, v: "validate" | "adjust" | "reject" | "later", note = "") => gw.send({ kind: "verdict", task, verdict: v, ...(note.trim() ? { note: note.trim() } : {}) });

  // Fermer une carte en cours passe par le cœur, qui interrompt ce qui tourne pour elle ; l'offre suit `capabilities`.
  const closable = (c: Card) => gw.can("close") && !["delivered", "rejected", "closed"].includes(c.step);
  const close = (task: string) => gw.send({ kind: "close", task });

  // Sur un fil direct du courrier : la commande `mail-send` dans ce fil, au destinataire du fil ; rend l'erreur à afficher ("" si envoyé).
  // Dans la démo : le message s'ajoute au fil simulé, et l'agent accuse réception.
  async function send(threadId: string, text: string, kind: Message["kind"] = "text"): Promise<string> {
    const real = mailThreads.value.find((t) => t.row.id === threadId);
    if (real) {
      const say = { noteRequired: L.mail.empty, tooLong: L.mail.tooLong, empty: L.mail.empty };
      const b = sendCommand(real.row.agent || "governor", text, threadId, say);
      if (!b.ok) return b.error;
      const r = await mail.send(b.command, threadId);
      return r.ok ? "" : `${L.mail.failed} · ${mail.said(r)}`;
    }
    const t = thread(threadId);
    if (!t || !text.trim()) return "";
    t.messages.push({ id: `h${Date.now()}`, from: "human", author: "Jean-Christophe", atMin: 0, kind, text: text.trim() });
    t.lastMin = 0; t.unread = 0;
    if (t.state === "waiting-you") t.state = "active";
    // Réponse simulée : l'agent accuse réception, comme le ferait une session qui lit ses messages.
    setTimeout(() => {
      t.messages.push({ id: `a${Date.now()}`, from: "agent", author: t.agent, atMin: 0, text: kind === "intervention" ? "Intervention reçue, je l'intègre au prochain tour." : "Bien reçu." });
      t.lastMin = 0;
    }, 900);
    return "";
  }

  const incidents = computed(() => snap.value?.incidents ?? []);
  const hasThemes = computed(() => cards.value.some((c) => c.theme));
  return { gw, snap, incidents, hasThemes, addProblem, retry, endTarget, pipeline, nextVerdict, drift, folded, density, selfCards, prodCards, columnsFor, waitingSelf, waitingProd, context, contexts, contextInfo, vCards, vSessions, vThreads, agentsOn, agentsOffSince, agentsReason, agentsBusy, agentsSwitch, setAgents, contextAgents, setContextAgents, runningSessions, system, updating, pressure, update, quotaBusy, refreshQuota, cards, sessions, threads, mailLive, steps, instance: named, card, session, thread, threadFor, waitingYou, verdict, closable, close, send };
}
