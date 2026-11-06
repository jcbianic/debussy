// Adaptateur « mock » du seam ConsoleGateway : les données simulées du prototype, avec un état en mémoire qui obéit
// aux mêmes règles que le cœur (verdict seulement sur un cadrage en attente, ajustement avec note, etc.).
// Il sert au développement et aux tests de la console sans cœur.
import { allCards, BLOCKED_DEMO, contexts, steps, system, WAITING_DEMO } from "../../app/data/mock.ts";
import { CONTRACT_VERSION, SETTINGS_FEATURES, type CardView, type Command, type ConsoleGateway, type IncidentView, type Receipt, type Snapshot } from "../../contract/contract.ts";

const MIN = 60_000;
const HOUR = 60 * MIN;

// Le mock n'implémente ni `host()`, ni `sessions()`, ni `session()` (méthodes optionnelles du contrat) : la machine et les sessions
// de la démo vivent côté console (`app/data/mock.ts`), le BFF répond alors 404 sur /api/host, /api/sessions et /api/session/<id>.
export function createMockGateway(options: { now?: () => number; framingDelayMs?: number } = {}): ConsoleGateway {
  const now = options.now ?? Date.now;
  const born = now();
  let rev = born;
  let probedAt = born - 2 * MIN;
  const listeners = new Set<(s: Snapshot) => void>();

  const ago = (min: number) => new Date(born - min * MIN).toISOString();
  // Une carte bloquée de la démo porte `blocked`, et `stopped` quand c'est une livraison arrêtée : comme sur un cœur.
  const blockedOf = (task: string): Pick<CardView, "blocked" | "stopped"> => {
    const b = BLOCKED_DEMO[task];
    if (!b) return {};
    const at = ago(b.sinceMin);
    return { blocked: { kind: b.kind, reason: b.reason, at }, ...(b.kind === "delivery" ? { stopped: { reason: b.reason, at } } : {}) };
  };

  // Une carte de la démo qui attend le Director porte `waitingDirector` (patch n° 13), comme sur un cœur.
  const waitingOf = (task: string): Pick<CardView, "waitingDirector"> => {
    const w = WAITING_DEMO[task];
    return w ? { waitingDirector: { since: ago(w.sinceMin), item: w.item, gesture: w.gesture, cta: w.cta, ...(w.overdue ? { overdue: true as const } : {}) } } : {};
  };

  const cards: CardView[] = allCards.map((c) => ({
    context: c.context,
    task: c.task,
    step: c.step,
    since: new Date(born - c.sinceMin * MIN).toISOString(),
    title: c.title,
    theme: c.theme,
    session: c.session,
    pr: c.pr,
    deliveryMs: c.deliveryMin ? c.deliveryMin * MIN : undefined,
    framing: c.framing && { version: c.framing.version, status: c.framing.status, fields: { ...c.framing.fields } },
    ...blockedOf(c.task),
    ...waitingOf(c.task),
    // Le temps et le coût cumulés (patch n° 19) : une carte livrée s'arrête à sa livraison, les autres courent jusqu'à maintenant.
    ...(c.totalMin === undefined ? {} : { total: c.step === "delivered"
      ? { since: ago(c.sinceMin + c.totalMin), until: ago(c.sinceMin), costUsd: c.costUsd }
      : { since: ago(c.totalMin), costUsd: c.costUsd } }),
  }));

  const incidents = (): IncidentView[] => [
    { key: "framing-iterations:si-0143", type: "framing-iterations", task: "si-0143", threshold: 3, evidence: { versions: [1, 2, 3], notes: ["La preuve doit citer les 11 sessions, pas une moyenne.", "Ajoute l'identifiant d'événement."] } },
    { key: "framing-iterations:si-0127", type: "framing-iterations", task: "si-0127", threshold: 3, evidence: { versions: [1, 2, 3], notes: ["Précise le périmètre du verrou.", "Un verrou par branche, pas global."] } },
    { key: `slow-delivery:si-0141:${ago(52)}`, type: "slow-delivery", task: "si-0141", threshold: 15 * MIN, evidence: { goAt: ago(52), durationMs: 52 * MIN, iterations: 2, status: "in-progress" } },
    { key: `slow-delivery:si-0131:${ago(660)}`, type: "slow-delivery", task: "si-0131", threshold: 15 * MIN, evidence: { goAt: ago(660), durationMs: 21 * MIN, iterations: 1, status: "landed" } },
    { key: `repeated-test-failure:si-0141:${ago(40)}`, type: "repeated-test-failure", task: "si-0141", threshold: 3, evidence: { signature: "tests: contrat > un snapshot sans rev", iterations: [1, 2, 3] } },
    { key: `repeated-test-failure:si-0129:${ago(1400)}`, type: "repeated-test-failure", task: "si-0129", threshold: 3, evidence: { signature: "tests: passerelle > refuse un détail inconnu", iterations: [1, 2, 3] } },
    { key: `repeated-test-failure:si-0126:${ago(3320)}`, type: "repeated-test-failure", task: "si-0126", threshold: 3, evidence: { signature: "tests: reprise > une file vide", iterations: [2, 3, 4] } },
  ];

  const snapshot = (): Snapshot => ({
    v: CONTRACT_VERSION,
    rev,
    at: new Date(now()).toISOString(),
    contexts: contexts.map((c) => ({ id: c.id, label: c.label })),
    steps: steps.map((s) => ({ id: s.id, label: s.label })),
    cards: structuredClone(cards),
    stats: { windowDays: 30, delivered: { count: 23, meanMs: 17 * MIN, medianMs: 17 * MIN }, targetDeliveryMs: 15 * MIN, rejected: 3, reverted: 1, waitingMs: { verdict: 41 * HOUR } },
    quota: {
      account: { known: true, loggedIn: true, email: system.account.email, organization: system.account.org, subscription: system.account.plan },
      fiveHour: { percent: system.quota.fiveHour.percent, resetsAt: new Date(born + system.quota.fiveHour.resetsInMin * MIN).toISOString() },
      sevenDay: { percent: system.quota.sevenDay.percent, resetsAt: new Date(born + system.quota.sevenDay.resetsInMin * MIN).toISOString() },
      probedAt: new Date(probedAt).toISOString(),
    },
    versions: { core: { running: system.versions.core.running, latest: system.versions.core.latest, behind: system.versions.core.behind > 0 } },
    // Incidents simulés (« À traiter », santé de l'Accueil) avec la preuve que le cœur y joint ; le cœur réel produit les siens.
    incidents: incidents(),
    capabilities: ["verdict", "problem", "close", "retry", "quota-refresh"],
    // Le mock sait tout simuler côté console : rien n'est annoncé indisponible.
    unavailable: [],
    // Ni les Réglages (signal positif, ADR 0012) : la démo les simule tous.
    features: [...SETTINGS_FEATURES],
  });

  const publish = () => {
    rev += 1;
    const s = snapshot();
    for (const listener of listeners) listener(s);
    return s.rev;
  };

  async function send(command: Command): Promise<Receipt> {
    switch (command.kind) {
      case "verdict": {
        const card = cards.find((c) => c.task === command.task);
        if (card?.framing?.status !== "awaiting-verdict") return { ok: false, error: { code: "conflict", message: `aucun cadrage en attente de verdict pour ${command.task}`, field: "task" } };
        if (command.verdict === "adjust" && !command.note?.trim()) return { ok: false, error: { code: "invalid", message: "un ajustement demande une note", field: "note" } };
        // « Pas maintenant » : la carte reste à décider (contrat local, LOCAL-PATCHES.md), rien ne change.
        if (command.verdict === "later") return { ok: true, task: command.task, rev: publish() };
        const next = { validate: "building", adjust: "framing", reject: "rejected" }[command.verdict];
        card.step = next;
        card.since = new Date(now()).toISOString();
        card.framing.status = ({ validate: "validated", adjust: "adjusting", reject: "rejected" } as const)[command.verdict];
        return { ok: true, task: command.task, rev: publish() };
      }
      case "problem": {
        const task = `p-${now().toString(36)}-${cards.length}`;
        const title = command.description.split(/[.\n]/)[0]!.trim().slice(0, 60);
        cards.unshift({ context: "self", task, step: "framing", since: new Date(now()).toISOString(), title, description: command.description });
        // Une session de cadrage fictive rend sa proposition peu après : le go devient possible.
        setTimeout(() => {
          const card = cards.find((c) => c.task === task);
          if (!card) return;
          card.step = "awaiting-verdict";
          card.since = new Date(now()).toISOString();
          card.framing = { version: 1, status: "awaiting-verdict", fields: { title, trigger: "problème décrit", problem: command.description, evidence: "Description fournie.", change: "À préciser.", scope: "À préciser.", outOfScope: "À préciser.", expectedEffect: "À préciser.", risk: "Faible." } };
          publish();
        }, options.framingDelayMs ?? 2500);
        return { ok: true, task, rev: publish() };
      }
      case "close": {
        const card = cards.find((c) => c.task === command.task);
        if (!card) return { ok: false, error: { code: "invalid", message: "carte inconnue", field: "task" } };
        if (["delivered", "rejected", "closed"].includes(card.step)) return { ok: false, error: { code: "conflict", message: "la carte est déjà livrée, rejetée ou fermée", field: "task" } };
        card.step = "closed";
        card.since = new Date(now()).toISOString();
        return { ok: true, task: command.task, rev: publish() };
      }
      // Relancer une carte bloquée (livraison arrêtée ou cadrage en échec) : on efface le blocage, l'étape reprend, l'état est publié.
      case "retry": {
        const card = cards.find((c) => c.task === command.task);
        if (!card) return { ok: false, error: { code: "invalid", message: "carte inconnue", field: "task" } };
        if (!card.blocked) return { ok: false, error: { code: "conflict", message: "rien à relancer : la carte n'est ni arrêtée en livraison ni en échec de cadrage", field: "task" } };
        card.step = card.blocked.kind === "delivery" ? "building" : "framing";
        card.since = new Date(now()).toISOString();
        delete card.blocked;
        delete card.stopped;
        return { ok: true, task: command.task, rev: publish() };
      }
      case "quota-refresh": {
        probedAt = now();
        return { ok: true, rev: publish() };
      }
      // Interactions de la fiche (ADR 0005) : la démo les simule côté console (fiche complète), le mock ne les annonce pas.
      case "answer": case "answers": case "clarify": case "choose-piste": case "comment": case "message": case "ask": case "postmortem": case "agents": case "proof-review": case "proof-comment": case "proof-regenerate":
        return { ok: false, error: { code: "unsupported", message: "le mock simule les interactions de la fiche côté console" } };
      // Leviers et actions de session du panneau (ADR 0009) : le mock les simule côté console (useControl), il ne les annonce pas.
      default:
        return { ok: false, error: { code: "unsupported", message: "le mock simule les leviers du panneau côté console" } };
    }
  }

  return {
    snapshot: async () => snapshot(),
    // Le mock ne sert pas de détail : la démo (unavailable: []) garde la fiche complète simulée côté client (`detailFor`).
    card: async () => undefined,
    // Pas d'artefacts en démo mock (les écrans simulés sont des fils de fer côté client) : `artifact` et `relayArtifact` sont absents.
    send,
    subscribe(onSnapshot, { signal } = {}) {
      listeners.add(onSnapshot);
      const stop = () => void listeners.delete(onSnapshot);
      signal?.addEventListener("abort", stop, { once: true });
      queueMicrotask(() => listeners.has(onSnapshot) && onSnapshot(snapshot()));
      return stop;
    },
  };
}
