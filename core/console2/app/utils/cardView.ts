// Du détail servi par le cœur (CardDetailView, ADR 0004) au détail de la fiche (CardDetail, en minutes).
// Fonction pure : aucune horloge lue (l'instant est passé), aucune donnée inventée. Ce que le cœur ne produit pas
// (écrans, post-mortem) reste vide ou absent ; l'usage, le diff, les métriques et le détail
// des tests viennent du cœur quand il les produit, et restent à zéro ou absents sinon.
import type { PostmortemView, ProofKeyView, ProofVariantView, VisualView, CardDetailView, CardJournalEntryView, CardJournalKind, CardQuestionView, CardStepView, DiffCommentView, DiffView, MetricView, PistesView, SessionEdgeView, SessionNodeView, ThreadEntryView, UsageView } from "@contract";
import type { PostmortemDisplay, Device, Lang, ProofFreshness, ProofKeyDisplay, ProofsDisplay, ProofVariantDisplay, ThemeMode, CardDetail, CardQuestion, Diff, DiffComment, GraphEdge, GraphNode, JournalEvent, Message, Metric, PisteSet, StepId, StepMetric, TestRun, Tokens } from "../data/types.ts";

const MIN = 60_000;
const ZERO = { in: 0, out: 0, cache: 0 };
// Le cache (lecture et écriture) compte pour une seule colonne dans la fiche.
const tokensOf = (u: UsageView | undefined): Tokens => (u ? { in: u.in, out: u.out, cache: u.cacheRead + u.cacheWrite } : ZERO);
const costOf = (u: UsageView | undefined): number => u?.costUsd ?? 0;

// « il y a N minutes » : jamais négatif (une horloge de console en retard sur le cœur ne remonte pas dans le futur).
const ago = (iso: string | undefined, nowMs: number): number | undefined => {
  if (!iso) return undefined;
  const t = Date.parse(iso);
  return Number.isNaN(t) ? undefined : Math.max(0, (nowMs - t) / MIN);
};

const KIND: Record<CardJournalKind, JournalEvent["kind"]> = { framing: "step", build: "step", review: "step", delivery: "step", verdict: "verdict", session: "session", incident: "message", lesson: "message", error: "message", interaction: "message", other: "message" };
// Étape probable d'une entrée sans étape : celle que son genre désigne.
const KIND_STEP: Partial<Record<CardJournalKind, StepId>> = { framing: "framing", verdict: "awaiting-verdict", build: "building", review: "review", delivery: "delivering" };

function journalOf(entries: CardJournalEntryView[], nowMs: number): JournalEvent[] {
  // Du plus ancien au plus récent pour hériter l'étape de l'entrée précédente, puis plus récent d'abord.
  const asc = [...entries].sort((a, b) => Date.parse(a.at) - Date.parse(b.at));
  let carried: StepId = "framing";
  const out = asc.map((e): JournalEvent => {
    carried = (e.step ?? KIND_STEP[e.kind] ?? carried) as StepId;
    return { id: e.id, atMin: ago(e.at, nowMs) ?? 0, step: carried, who: e.who, kind: KIND[e.kind] ?? "message", text: e.text, ...(e.ref ? { ref: e.ref } : {}) };
  });
  return out.reverse();
}

function stepsOf(view: CardDetailView, nowMs: number): StepMetric[] {
  const list: CardStepView[] = view.steps ?? [];
  const sessionsByStep = new Map<string, number>();
  for (const n of view.sessions?.nodes ?? []) if (n.kind === "session" && n.step) sessionsByStep.set(n.step, (sessionsByStep.get(n.step) ?? 0) + 1);
  // Une carte rejetée : « rejected » n'est pas une étape de la frise, le refus se prononce au verdict (comme le snapshot).
  const rejected = list.some((s) => s.id === "rejected" && s.passes.length > 0);
  // Le cœur borne les durées en cours à `at` : on ajoute le temps écoulé depuis (cadré à zéro, jamais négatif).
  const extra = view.at === undefined ? 0 : Math.max(0, nowMs - Date.parse(view.at));
  return list
    .filter((s) => s.id !== "rejected")
    .map((s): StepMetric => {
      const status = rejected && s.id === "awaiting-verdict" ? "now" : s.status;
      const running = s.status === "now" && !rejected;
      const ms = s.ms + (running ? extra : 0);
      const human = s.humanWaitMs + (running && s.humanWaitMs > 0 ? extra : 0);
      return {
        step: s.id as StepId, status, min: ms / MIN, humanWaitMin: human / MIN, tokens: tokensOf(s.usage), cost: costOf(s.usage), sessions: sessionsByStep.get(s.id) ?? 0,
        // Estimation d'une étape à venir : seulement si le cœur en a une.
        ...(s.status === "planned" && s.estimatedMs !== undefined ? { min: s.estimatedMs / MIN } : {}),
      };
    });
}

const ROLE_OF_PROFILE = (profile: string | undefined): GraphNode["role"] => (profile?.endsWith("-framing") ? "cadrage" : profile?.endsWith("-review") ? "review" : profile?.endsWith("-analysis") ? "plan" : "build");
const ROLE_OF_STEP: Record<string, GraphNode["role"]> = { framing: "cadrage", building: "build", review: "review", delivery: "delivering" };

function graphOf(view: CardDetailView, steps: StepMetric[], nowMs: number): CardDetail["graph"] {
  const src = view.sessions;
  if (!src) return { nodes: [], edges: [] };
  const current = steps.find((s) => s.status === "now")?.step ?? [...steps].reverse().find((s) => s.status === "done")?.step ?? "framing";
  const first = view.journal?.length ? Math.min(...view.journal.map((e) => Date.parse(e.at))) : undefined;
  const nodes: GraphNode[] = [];
  const seen = new Map<string, number>();
  let col = 0;
  for (const n of src.nodes) {
    if (n.kind === "orchestration") {
      const age = first === undefined ? undefined : Math.max(0, (nowMs - first) / MIN);
      nodes.push({
        id: n.id, role: "orchestrator", label: "Orchestration", agent: "moteur", step: current,
        state: n.state === "failed" ? "failed" : n.state === "done" ? "done" : current === "awaiting-verdict" ? "waiting-human" : "running",
        ...(age === undefined ? {} : { startedMin: age, durationMin: age }), col: 0,
      });
      continue;
    }
    col += 1;
    nodes.push(sessionNode(n, col, steps, nowMs, seen, view.usage?.bySession[n.id] ?? n.usage));
  }
  const edges = src.edges.map((e: SessionEdgeView): GraphEdge => ({
    id: e.id, from: e.from, to: e.to, ...(e.planned ? { planned: true } : {}),
    sent: { ...(ago(e.sent.at, nowMs) === undefined ? {} : { atMin: ago(e.sent.at, nowMs)! }), summary: e.sent.summary },
    ...(e.returned ? { returned: { ...(ago(e.returned.at, nowMs) === undefined ? {} : { atMin: ago(e.returned.at, nowMs)! }), summary: e.returned.summary } } : {}),
  }));
  return groupGraph({ nodes, edges });
}

// Au-delà de 4 sessions consécutives de même rôle et même étape, elles se regroupent (une carte en construction en compte des centaines).
export const GROUP_MIN = 5;
const WORST: Record<string, number> = { done: 0, queued: 1, running: 2, "waiting-human": 3, failed: 4 };
const sum = (l: (number | undefined)[]): number | undefined => (l.some((x) => x !== undefined) ? l.reduce<number>((a, x) => a + (x ?? 0), 0) : undefined);

export function groupGraph(graph: CardDetail["graph"], min = GROUP_MIN): CardDetail["graph"] {
  const edgeTo = new Map(graph.edges.map((e) => [e.to, e]));
  const nodes: GraphNode[] = [];
  const groupEdgeOf = new Map<string, GraphEdge | undefined>();
  const flush = (run: GraphNode[]) => {
    if (run.length < min) { nodes.push(...run); return; }
    const first = run[0]!, last = run.at(-1)!;
    const tok = run.filter((n) => n.tokens);
    const id = `group:${first.id}`;
    const memberEdges = run.flatMap((n) => edgeTo.get(n.id) ?? []);
    const firstEdge = edgeTo.get(first.id), lastEdge = edgeTo.get(last.id);
    const groupEdge: GraphEdge | undefined = firstEdge && { id: `${firstEdge.from}->${id}`, from: firstEdge.from, to: id, sent: firstEdge.sent, ...(lastEdge?.returned ? { returned: lastEdge.returned } : {}) };
    run.forEach((n) => groupEdgeOf.set(n.id, groupEdge));
    const duration = sum(run.map((n) => n.durationMin)), cost = sum(run.map((n) => n.cost)), turns = sum(run.map((n) => n.turns));
    nodes.push({
      id, role: first.role, label: `${ROLE_LABEL[first.role]} ×${run.length}`, agent: last.agent, step: first.step,
      ...(last.sessionId === undefined ? {} : { sessionId: last.sessionId }),
      state: run.reduce((w, n) => ((WORST[n.state] ?? 0) > (WORST[w] ?? 0) ? n.state : w), "done" as GraphNode["state"]),
      ...(first.startedMin === undefined ? {} : { startedMin: first.startedMin }), ...(duration === undefined ? {} : { durationMin: duration }),
      ...(tok.length ? { tokens: { in: sum(tok.map((n) => n.tokens!.in))!, out: sum(tok.map((n) => n.tokens!.out))!, cache: sum(tok.map((n) => n.tokens!.cache))! } } : {}),
      ...(cost === undefined ? {} : { cost }), ...(turns === undefined ? {} : { turns }),
      col: first.col, members: run, memberEdges,
    });
  };
  let run: GraphNode[] = [];
  const same = (a: GraphNode, b: GraphNode) => a.role === b.role && a.step === b.step;
  for (const n of graph.nodes) {
    // Seule une session réelle se regroupe : ni l'orchestration ni une étape planifiée.
    if (n.role === "orchestrator" || n.state === "planned") { flush(run); run = []; nodes.push(n); continue; }
    if (run.length && !same(run[0]!, n)) { flush(run); run = []; }
    run.push(n);
  }
  flush(run);
  if (groupEdgeOf.size === 0) return graph;
  // Les arêtes des membres se replient dans celle du groupe (une seule fois) ; elles restent dans `memberEdges`.
  const edges: GraphEdge[] = [];
  for (const e of graph.edges) {
    if (!groupEdgeOf.has(e.to)) { edges.push(e); continue; }
    const g = groupEdgeOf.get(e.to);
    if (g && !edges.includes(g)) edges.push(g);
  }
  return { nodes, edges };
}

const ROLE_LABEL: Record<GraphNode["role"], string> = { orchestrator: "Orchestration", cadrage: "Cadrage", plan: "Analyse", build: "Construction", review: "Review", delivering: "Livraison" };
// Une session sans étape journalisée (ouverte avant le premier événement d'étape) se range selon son profil.
const STEP_OF_ROLE: Partial<Record<GraphNode["role"], StepId>> = { cadrage: "framing", review: "review", build: "building" };

function sessionNode(n: SessionNodeView, col: number, steps: StepMetric[], nowMs: number, seen: Map<string, number>, usage: UsageView | undefined): GraphNode {
  const role = ROLE_OF_PROFILE(n.profile);
  const step = (n.step ?? (n.kind === "session" ? STEP_OF_ROLE[role] : undefined) ?? steps.find((s) => s.status === "now")?.step ?? "building") as StepId;
  if (n.kind === "planned") {
    // Durée prévue : l'estimation du cœur pour cette étape, seulement s'il en a une.
    const est = steps.find((x) => x.step === step && x.status === "planned" && x.min > 0)?.min;
    return { id: n.id, role: ROLE_OF_STEP[step] ?? "plan", label: n.label, agent: "à venir", step, state: "planned", col, ...(est === undefined ? {} : { durationMin: est }) };
  }
  const startedMin = ago(n.startedAt, nowMs);
  const durationMin = n.durationMs !== undefined ? n.durationMs / MIN : n.state === "running" ? startedMin : undefined;
  const rank = (seen.get(role) ?? 0) + 1;
  seen.set(role, rank);
  return {
    id: n.id, role, label: rank > 1 ? `${ROLE_LABEL[role]} ${rank}` : ROLE_LABEL[role], agent: n.profile ?? n.label, step,
    ...(n.sessionId === undefined ? {} : { sessionId: n.sessionId }),
    state: n.state === "planned" ? "planned" : n.state, col,
    ...(startedMin === undefined ? {} : { startedMin }), ...(durationMin === undefined ? {} : { durationMin }),
    ...(usage ? { tokens: tokensOf(usage), cost: usage.costUsd, ...(usage.turns === undefined ? {} : { turns: usage.turns }) } : {}),
  };
}

// La signature d'un échec : « tests: a | b » (noms) ou « output: … » (sortie coupée, sans noms).
export function failedTests(signature: string | undefined): string[] {
  if (!signature || !signature.startsWith("tests:")) return [];
  return signature.slice("tests:".length).split("|").map((s) => s.trim()).filter(Boolean);
}

function runsOf(view: CardDetailView, nowMs: number): TestRun[] {
  // Un run par itération de build dont les tests ont tourné, toujours terminé (le cœur ne journalise pas le temps réel) ; le plus récent d'abord.
  // Pas de commit ni de suites : le cœur ne les journalise pas. Les échecs détaillés viennent de `failures`, sinon de la signature.
  return (view.delivery?.iterations ?? [])
    .filter((i) => i.tests !== undefined)
    .map((i): TestRun => {
      const t = i.tests!;
      const detailed = t.passed ? undefined : t.failures;
      const names = t.passed ? [] : failedTests(t.signature);
      const failures = detailed
        ? detailed.map((f, k) => ({
            id: `iteration-${i.iteration}-f${k}`, test: f.test, suite: "", file: f.file ?? "", line: f.line ?? 0, message: f.message ?? "",
            ...(f.expected === undefined ? {} : { expected: f.expected }), ...(f.actual === undefined ? {} : { actual: f.actual }), stack: f.stack ?? [],
          }))
        : names.map((name, k) => ({ id: `iteration-${i.iteration}-f${k}`, test: name, suite: "", file: "", line: 0, message: "", stack: [] }));
      const total = t.count ?? 0;
      const failed = t.passed ? 0 : failures.length;
      return {
        id: `iteration-${i.iteration}`, label: `Itération ${i.iteration}`, commit: "", trigger: "push",
        state: t.passed ? "pass" : "fail", startedMin: ago(i.startedAt, nowMs) ?? 0,
        ...(t.durationMs === undefined ? {} : { durationSec: t.durationMs / 1000 }),
        total, done: total, passed: t.passed ? total : Math.max(0, total - failed), failed, skipped: 0, suites: [], failures,
      };
    })
    .reverse();
}

// Le diff du cœur dans la forme de la fiche : jamais « proposé » (il vient de git), et la troncature est dite.
function diffOf(d: DiffView | undefined): Diff | undefined {
  if (!d) return undefined;
  return {
    source: d.ref, label: d.source === "branch" ? `Branche ${d.ref}` : `Livré : ${d.ref}`, proposed: false,
    ...(d.truncated ? { truncated: true } : {}),
    files: d.files.map((f) => ({ path: f.path, status: f.status, add: f.added, del: f.removed, hunks: f.hunks.map((h) => ({ header: h.header, lines: h.lines.map((l) => ({ t: l.t, text: l.text })) })) })),
  };
}

// Une métrique sans référence (moins de 5 cartes livrées mesurées) n'en affiche pas.
function metricsOf(list: MetricView[] | undefined): Metric[] | undefined {
  return list?.map((m) => ({
    id: m.id, label: m.label, value: m.value, ...(m.unit ? { unit: m.unit } : {}), ...(m.reference === undefined ? {} : { reference: m.reference }),
    direction: m.direction, state: m.state, ...(m.note ? { note: m.note } : {}),
  }));
}

// Les questions du cadrage (ADR 0005). Sur une carte close, une question restée sans réponse ne peut plus en recevoir
// (le cœur refuse : « carte close ») : elle passe en « lapsed » plutôt que de réclamer l'attention.
export function questionsOf(list: CardQuestionView[] | undefined, nowMs: number, closed = false): CardQuestion[] {
  return (list ?? []).map((q): CardQuestion => ({
    id: q.id, from: "cadreur", step: "awaiting-verdict", atMin: 0, text: q.text, ...(q.context ? { context: q.context } : {}),
    options: q.options.map((o) => ({ id: o.id, label: o.label, ...(o.hint ? { hint: o.hint } : {}), ...(o.origin ? { origin: o.origin } : {}) })),
    status: q.status === "open" && closed ? "lapsed" : q.status,
    ...(q.answer ? { answer: { ...(q.answer.optionId ? { optionId: q.answer.optionId } : {}), ...(q.answer.text ? { text: q.answer.text } : {}), atMin: ago(q.answer.at, nowMs) ?? 0 } } : {}),
    recommendation: q.recommendation,
    ...(q.turns?.length ? { turns: q.turns.map((t) => ({ from: t.from === "humain" ? "human" as const : "agent" as const, text: t.text, atMin: ago(t.at, nowMs) ?? 0 })) } : {}),
    asAtVersion: q.asAtVersion,
  }));
}

// Les pistes du cœur sont textuelles : jamais d'écran (la fiche masque alors l'explorateur).
export function pistesOf(p: PistesView | undefined): PisteSet | undefined {
  if (!p) return undefined;
  return {
    question: p.question, asAtVersion: p.asAtVersion, ...(p.chosen ? { chosen: p.chosen } : {}),
    pistes: p.pistes.map((x) => ({ id: x.id, title: x.title, summary: x.summary, pros: x.pros, cons: x.cons, ...(x.recommended ? { recommended: true } : {}), screens: [] })),
  };
}

// Les retours sur le diff, tels que le cœur les a journalisés : « envoyé » ou « pris en compte » (à l'itération N).
export function commentsOf(list: DiffCommentView[] | undefined, nowMs: number): DiffComment[] | undefined {
  return list?.map((c) => ({ id: c.id, file: c.file, hunk: c.hunk, line: c.line, text: c.text, atMin: ago(c.at, nowMs) ?? 0, status: c.status, ...(c.consumedIteration === undefined ? {} : { consumedIteration: c.consumedIteration }) }));
}

const THREAD_LABEL: Partial<Record<ThreadEntryView["kind"], string>> = { comment: "retour sur le diff", answer: "réponse", turn: "précision", piste: "piste", verdict: "verdict" };
const AUTHOR: Record<ThreadEntryView["from"], string> = { humain: "Toi", agent: "Agent", moteur: "Moteur" };

// Le fil de la tâche : messages humains et événements système, dans l'ordre du cœur.
export function threadOf(list: ThreadEntryView[] | undefined, nowMs: number): Message[] | undefined {
  return list?.map((e): Message => ({
    id: e.id, from: e.from === "humain" ? "human" : e.from === "agent" ? "agent" : "system", author: AUTHOR[e.from], atMin: ago(e.at, nowMs) ?? 0, text: e.text,
    kind: e.kind === "system" || (e.from === "moteur" && e.kind !== "message") ? "event" : e.kind === "message" ? "text" : e.kind === "comment" ? "intervention" : "verdict",
    ...(THREAD_LABEL[e.kind] ? { label: THREAD_LABEL[e.kind] } : {}), ...(e.consumedIteration === undefined ? {} : { consumedIteration: e.consumedIteration }),
  }));
}

// ─── Preuves visuelles (ADR 0006) ──────────────────────────────────────────────────────────────────

export const shortCommit = (commit: string): string => commit.slice(0, 7);

// Les URL du cœur sont relatives à l'API du cœur (`/api/card/<tâche>/artifact/<chemin>?v=<époque>`) : la console ne parle qu'à son BFF,
// qui expose la même forme de chemin. On ne garde que cette forme, sans `..`, antislash ni `%2e` : tout le reste est refusé (`undefined`),
// jamais réécrit au hasard (une URL absolue vers un autre hôte ne doit jamais devenir une image de la fiche).
export function proofUrl(url: string, task: string): string | undefined {
  const prefix = `/api/card/${encodeURIComponent(task)}/artifact/`;
  if (!url.startsWith(prefix) || url.length === prefix.length) return undefined;
  if (/[\u0000-\u001f\\]|\.\.|%2e|%5c|%00/i.test(url)) return undefined;
  return url;
}

const order = <T extends string>(all: readonly T[], present: T[]): T[] => all.filter((x) => present.includes(x));
const DEVICES = ["mobile", "desktop"] as const;
const LANGS = ["fr", "en"] as const;
const THEMES = ["light", "dark"] as const;

function variantsOf(list: ProofVariantView[], task: string): ProofVariantDisplay[] {
  return list.flatMap((v): ProofVariantDisplay[] => {
    const after = proofUrl(v.afterUrl, task);
    const before = v.beforeUrl === undefined ? undefined : proofUrl(v.beforeUrl, task);
    // Une variante dont une URL n'est pas servable est écartée entière : un « avant » refusé ne doit pas passer pour un écran nouveau.
    if (after === undefined || (v.beforeUrl !== undefined && before === undefined)) return [];
    return [{ device: v.device, lang: v.lang, theme: v.theme, ...(before ? { beforeUrl: before } : {}), afterUrl: after }];
  });
}

export function proofKeyOf(k: ProofKeyView, task: string, nowMs: number): ProofKeyDisplay | undefined {
  const variants = variantsOf(k.variants, task);
  if (variants.length === 0) return undefined;
  const freshness: ProofFreshness = k.stale === undefined ? "unknown" : k.stale ? "stale" : "fresh";
  const capturedMin = ago(k.capturedAt, nowMs);
  const reviewMin = k.review ? ago(k.review.at, nowMs) : undefined;
  return {
    id: k.id, name: k.name, expected: k.expected, commit: k.commit, shortCommit: shortCommit(k.commit), ...(capturedMin === undefined ? {} : { capturedMin }), freshness,
    ...(k.review ? { review: { state: k.review.state, ...(reviewMin === undefined ? {} : { atMin: reviewMin }), ...(k.review.note ? { note: k.review.note } : {}) } } : {}),
    comments: k.comments.map((c) => ({
      id: c.id, device: c.device, lang: c.lang, theme: c.theme, ...(c.x === undefined || c.y === undefined ? {} : { x: c.x, y: c.y }), text: c.text, atMin: ago(c.at, nowMs) ?? 0,
      status: c.status, ...(c.consumedIteration === undefined ? {} : { consumedIteration: c.consumedIteration }),
    })),
    // Seules les configurations qui existent vraiment sont proposées.
    devices: order(DEVICES, variants.map((v) => v.device)), langs: order(LANGS, variants.map((v) => v.lang)), themes: order(THEMES, variants.map((v) => v.theme)),
    variants,
  };
}

export function proofsOf(v: VisualView | undefined, task: string, nowMs: number): ProofsDisplay | undefined {
  if (!v) return undefined;
  const keys = v.keys.flatMap((k) => proofKeyOf(k, task, nowMs) ?? []);
  return { ...(v.head === undefined ? {} : { head: v.head, shortHead: shortCommit(v.head) }), keys };
}

export type ProofSelection = { device: Device; lang: Lang; theme: ThemeMode };
export const variantAt = (k: ProofKeyDisplay, s: ProofSelection): ProofVariantDisplay | undefined => k.variants.find((v) => v.device === s.device && v.lang === s.lang && v.theme === s.theme);

// Une valeur d'un axe est-elle possible, les deux autres axes gardés ? (Désactive une combinaison absente.)
export function axisAvailable(k: ProofKeyDisplay, s: ProofSelection, axis: keyof ProofSelection, value: string): boolean {
  return k.variants.some((v) => v[axis] === value && (["device", "lang", "theme"] as const).every((a) => a === axis || v[a] === s[a]));
}

// Change un axe : garde les deux autres si la combinaison existe, sinon la variante qui en garde le plus (ordre : appareil, langue, thème).
export function select(k: ProofKeyDisplay, s: ProofSelection, axis: keyof ProofSelection, value: string): ProofSelection {
  const wanted = { ...s, [axis]: value } as ProofSelection;
  if (variantAt(k, wanted)) return wanted;
  const score = (v: ProofVariantDisplay) => (["device", "lang", "theme"] as const).reduce((n, a) => n + (v[a] === wanted[a] ? (a === axis ? 100 : 1) : 0), 0);
  const best = k.variants.filter((v) => v[axis] === value).sort((a, b) => score(b) - score(a))[0];
  return best ? { device: best.device, lang: best.lang, theme: best.theme } : s;
}

// Position d'un clic dans l'image affichée, en pourcentage (0..100, un chiffre après la virgule).
export function pinPercent(offsetX: number, offsetY: number, width: number, height: number): { x: number; y: number } | undefined {
  if (!(width > 0) || !(height > 0)) return undefined;
  const pct = (n: number, d: number) => Math.round(Math.min(100, Math.max(0, (n / d) * 100)) * 10) / 10;
  return { x: pct(offsetX, width), y: pct(offsetY, height) };
}

// Le post-mortem du cœur : le déterministe (effet attendu, délai, coût) est toujours là, l'humain n'écrit que l'issue et le constaté.
// Rien n'est inventé : un champ absent reste absent, une liste absente est vide.
export function postmortemOf(p: PostmortemView | undefined, nowMs: number): PostmortemDisplay | undefined {
  if (!p) return undefined;
  const recorded = ago(p.recordedAt, nowMs);
  return {
    status: p.status,
    ...(p.expected === undefined ? {} : { expected: p.expected }),
    ...(p.deliveryMs === undefined ? {} : { deliveryMin: p.deliveryMs / MIN }),
    ...(p.targetDeliveryMs === undefined ? {} : { targetMin: p.targetDeliveryMs / MIN }),
    ...(p.costUsd === undefined ? {} : { costUsd: p.costUsd }),
    ...(p.outcome === undefined ? {} : { outcome: p.outcome }),
    ...(p.observed === undefined ? {} : { observed: p.observed }),
    wentWell: p.wentWell ?? [], toImprove: p.toImprove ?? [],
    followups: (p.followups ?? []).map((f) => ({ title: f.title, kind: f.kind, ...(f.task === undefined ? {} : { task: f.task }) })),
    ...(recorded === undefined ? {} : { recordedMin: recorded }),
  };
}

export function toCardDetail(view: CardDetailView, nowMs: number, options: { closed?: boolean } = {}): CardDetail {
  const steps = stepsOf(view, nowMs);
  const pistes = pistesOf(view.pistes);
  const postmortem = postmortemOf(view.postmortem, nowMs);
  const comments = commentsOf(view.comments, nowMs);
  const thread = threadOf(view.thread, nowMs);
  return {
    task: view.task,
    description: view.description ?? "",
    steps,
    questions: questionsOf(view.questions, nowMs, options.closed),
    ...(pistes ? { pistes } : {}), ...(comments ? { comments } : {}), ...(thread ? { thread } : {}),
    ...(view.visual ? { proofs: proofsOf(view.visual, view.task, nowMs)! } : {}),
    evidence: { tests: [], captures: [], journal: [] },
    graph: graphOf(view, steps, nowMs),
    journal: journalOf(view.journal ?? [], nowMs),
    runs: runsOf(view, nowMs),
    ...(view.diff ? { diff: diffOf(view.diff)! } : {}),
    ...(view.metrics ? { metrics: metricsOf(view.metrics)! } : {}),
    // Ce que le cœur sert : la fiche affiche un onglet seulement si sa section existe.
    core: {
      journal: view.journal !== undefined, sessions: view.sessions !== undefined, ...(postmortem ? { postmortem } : {}),
      ...(view.delivery ? { delivery: view.delivery } : {}), ...(view.exchanges ? { exchanges: view.exchanges } : {}), ...(view.timeline ? { timeline: view.timeline } : {}), ...(view.deliveryMs === undefined ? {} : { deliveryMin: view.deliveryMs / MIN }),
    },
  };
}
