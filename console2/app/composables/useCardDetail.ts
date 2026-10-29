import { deriveRun, detailFor } from "~/data/detail";
import { contexts } from "~/data/mock";
import { MAX_COMMENTS, type CardDetailView, type Command } from "@contract";
import { reducedDetail } from "~/utils/cardGuard";
import { toCardDetail } from "~/utils/cardView";
import { refusal } from "~/utils/refusal";
import { buildPostmortem, type PostmortemDraft } from "~/utils/postmortem";
import type { ArtifactComment, Device, Lang, ThemeMode, Card, CardDetail, CardQuestion, DiffComment, JournalEvent, TestRun, Tokens } from "~/data/types";

// Résultat d'une action sur le cœur : le message d'un refus est déjà en français, prêt à afficher.
export type ActionResult = { ok: true; note?: string } | { ok: false; message: string };
// Un retour sur une capture, en brouillon local avant l'envoi au cœur (un `proof-comment` par brouillon).
export type ProofDraft = { id: string; key: string; device: Device; lang: Lang; theme: ThemeMode; x?: number; y?: number; text: string };
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
const CLOSED = ["delivered", "rejected"];
// Au-delà, une précision sans tour d'agent est dite en panne (l'effet du cœur est asynchrone et peut ne rien produire).
export const CLARIFY_TIMEOUT_MIN = 1.5;

const emptyDetail = (task: string): CardDetail => ({
  task, description: "", steps: [], questions: [], runs: [], evidence: { tests: [], captures: [], journal: [] }, graph: { nodes: [], edges: [] }, journal: [],
});

// Fonctionnalités de la fiche : toutes disponibles = démo mock (fiche complète simulée).
const CARD_FEATURES = ["card-usage", "card-diff", "card-runs", "card-metrics", "card-questions", "card-comments", "card-thread", "card-pistes", "card-visual", "card-postmortem"] as const;
type CoreEntry = { view?: CardDetailView; at: number; loading: boolean; error?: string };
const inflight = new Set<string>();
let clockTimer: ReturnType<typeof setInterval> | undefined;

// Timer global partagé : un seul setInterval pour tous les runs en cours, côté client uniquement.
let liveTimer: ReturnType<typeof setInterval> | undefined;
const hasRunning = (m: Record<string, TestRun[]>) => Object.values(m).some((l) => l.some((r) => r.state === "running"));
const finish = (r: TestRun): TestRun => ({ ...deriveRun(r, r.total), state: r.outcome ?? "pass", durationSec: Math.max(8, Math.round(r.total * 0.9)) });
const stepRun = (r: TestRun): TestRun => {
  if (r.state !== "running") return r;
  const done = Math.min(r.total, r.done + 1 + Math.floor(Math.random() * 4));
  return done >= r.total ? finish(r) : { ...r, done };
};

// Détail d'une carte + état mutable (réponses aux questions) + navigation entre cartes proches.
// `index` est 1-based (position dans la liste complète, carte courante incluse) ; le total est `list.length + 1`.
export function useCardDetail(task: Ref<string> | string) {
  const { cards, card: cardOf, threadFor, steps, gw } = useConsole();
  const id = computed(() => toValue(task));
  const card = computed(() => cardOf(id.value));
  const overrides = useState<Record<string, CardQuestion[]>>("card-questions", () => ({}));

  const commentsState = useState<Record<string, DiffComment[]>>("card-diff-comments", () => ({}));
  const extraJournal = useState<Record<string, JournalEvent[]>>("card-journal-extra", () => ({}));

  // Surcouches mutables du lot 4 (clé = tâche) : runs, piste choisie, captures régénérées, revues d'écran, commentaires d'artefacts.
  const runsState = useState<Record<string, TestRun[]>>("card-runs", () => ({}));
  const chosenState = useState<Record<string, string>>("card-piste-chosen", () => ({}));
  const shotsState = useState<Record<string, Record<string, { commit: string; capturedMin: number }>>>("card-shots", () => ({}));
  const reviewState = useState<Record<string, Record<string, "ok" | "retry">>>("card-shot-review", () => ({}));
  const artState = useState<Record<string, ArtifactComment[]>>("card-art-comments", () => ({}));
  const proofDraftState = useState<Record<string, ProofDraft[]>>("card-proof-drafts", () => ({}));

  // LA décision : sur un vrai cœur, le détail vient de /api/card/<tâche> (ADR 0004) ; la démo mock (rien d'indisponible) garde la fiche
  // complète simulée. `full` vrai = démo ; faux = cœur, où seules les sections que le cœur produit existent.
  // Un cœur qui produit toutes les sections (tranche 5 : le post-mortem aussi) n'est pas pour autant la démo : seul le mock (pas de CONSOLE_CORE_URL) est simulé.
  const full = computed(() => !gw.live.value && CARD_FEATURES.every((f) => gw.has(f)));

  // Détail du cœur, par tâche. Une erreur du détail ne casse ni le cadrage ni le verdict (ils viennent du snapshot).
  const core = useState<Record<string, CoreEntry>>("card-core", () => ({}));
  const clock = useState("card-clock", () => Date.now());
  if (import.meta.client && !clockTimer) clockTimer = setInterval(() => { clock.value = Date.now(); }, 30_000);
  const entry = computed(() => core.value[id.value]);
  const status = computed<"mock" | "loading" | "error" | "ready">(() => {
    if (full.value) return "mock";
    const e = entry.value;
    if (e?.error && (!e.view || e.view.rev !== card.value?.rev)) return "error";
    return e?.view ? "ready" : "loading";
  });
  const refreshing = computed(() => !!entry.value?.loading && !!entry.value.view);
  async function load(task: string, rev: string | undefined) {
    const key = `${task}:${rev ?? ""}`;
    if (inflight.has(key)) return;
    inflight.add(key);
    const prev = core.value[task];
    core.value = { ...core.value, [task]: { ...prev, at: prev?.at ?? Date.now(), loading: true } };
    try {
      const view = await $fetch<CardDetailView>(`/api/card/${encodeURIComponent(task)}`);
      core.value = { ...core.value, [task]: { view, at: Date.now(), loading: false } };
    } catch (e) {
      const err = e as { data?: { message?: string }; statusMessage?: string; message?: string };
      core.value = { ...core.value, [task]: { ...(core.value[task] ?? { at: Date.now() }), loading: false, error: err.data?.message ?? err.statusMessage ?? err.message ?? "détail indisponible" } };
    } finally {
      inflight.delete(key);
    }
  }
  const reload = () => load(id.value, card.value?.rev);
  // Après une action : relit le détail tout de suite (clé unique : jamais dédoublonné avec un chargement en vol), sans attendre le flux.
  const reloadNow = () => load(id.value, `maj-${Date.now()}`);
  const closed = computed(() => CLOSED.includes(card.value?.step ?? ""));
  // Recharge quand la carte change (son `rev` dans le snapshot), jamais sur la seule horloge.
  if (import.meta.client) {
    watch([id, () => card.value?.rev, full], ([task, rev, isFull]) => {
      if (isFull || !card.value) return;
      const have = core.value[task]?.view;
      if (have && (rev === undefined || have.rev === rev)) return;
      load(task, rev);
    }, { immediate: true });
  }

  const baseDetail = computed(() => {
    const c = card.value;
    if (!c) return emptyDetail(id.value);
    if (full.value) return detailFor(c);
    const e = entry.value;
    if (!e?.view) return reducedDetail(c, steps.value.map((s) => s.id));
    const d = toCardDetail(e.view, Math.max(clock.value, e.at), { closed: closed.value });
    return d.description ? d : { ...d, description: c.description ?? "" };
  });
  const rawRuns = computed<TestRun[]>(() => runsState.value[id.value] ?? baseDetail.value.runs);

  const detail = computed<CardDetail>(() => {
    const base = baseDetail.value;
    if (!full.value) return base;
    const q = overrides.value[id.value];
    const extra = extraJournal.value[id.value];
    // Un run en cours n'expose que les échecs déjà révélés ; un run terminé est rendu tel quel.
    const runs = rawRuns.value.map((r) => (r.state === "running" ? deriveRun(r, r.done) : r));
    const chosen = chosenState.value[id.value];
    const shots = shotsState.value[id.value];
    const pistes = base.pistes && chosen ? { ...base.pistes, chosen } : base.pistes;
    const visual = base.visual && shots ? { ...base.visual, keys: base.visual.keys.map((k) => (shots[k.id] ? { ...k, ...shots[k.id] } : k)) } : base.visual;
    return {
      ...base, runs, ...(pistes ? { pistes } : {}), ...(visual ? { visual } : {}),
      ...(q ? { questions: q } : {}), ...(extra?.length ? { journal: [...extra, ...base.journal] } : {}),
    };
  });

  // Runs en direct : on part de la donnée de base, puis un timer unique les fait avancer.
  const syncTimer = () => {
    if (!import.meta.client) return;
    if (hasRunning(runsState.value)) {
      if (liveTimer) return;
      liveTimer = setInterval(() => {
        const cur = runsState.value;
        if (!hasRunning(cur)) { clearInterval(liveTimer); liveTimer = undefined; return; }
        runsState.value = Object.fromEntries(Object.entries(cur).map(([k, l]) => [k, l.map(stepRun)]));
        if (!hasRunning(runsState.value)) { clearInterval(liveTimer); liveTimer = undefined; }
      }, 1200);
    } else if (liveTimer) { clearInterval(liveTimer); liveTimer = undefined; }
  };
  const ensureRuns = () => {
    if (!full.value) return;
    if (!runsState.value[id.value]) runsState.value = { ...runsState.value, [id.value]: baseDetail.value.runs };
    syncTimer();
  };
  watch([id, () => card.value?.step], ensureRuns, { immediate: true });
  const runningCount = computed(() => rawRuns.value.filter((r) => r.state === "running").length);

  const threadOf = () => { const c = card.value; return threadFor(id.value) ?? (c?.session ? threadFor(c.session) : undefined); };
  const patchQuestion = (qid: string, fn: (q: CardQuestion) => CardQuestion) => {
    overrides.value = { ...overrides.value, [id.value]: detail.value.questions.map((x) => (x.id === qid ? fn(x) : x)) };
  };

  const openQuestions = computed(() => detail.value.questions.filter((q) => q.status === "open"));

  function answerLocal(qid: string, a: { optionId?: string; text?: string }) {
    const current = detail.value.questions;
    const q = current.find((x) => x.id === qid && x.status === "open");
    if (!q) return;
    const label = a.optionId ? q.options.find((o) => o.id === a.optionId)?.label : undefined;
    const note = a.text?.trim();
    const said = [label, note].filter(Boolean).join(" : ");
    if (!said) return;
    const ans: NonNullable<CardQuestion["answer"]> = { atMin: 0 };
    if (a.optionId) ans.optionId = a.optionId;
    if (note) ans.text = note;
    patchQuestion(qid, (x) => ({ ...x, status: "answered" as const, answer: ans, turns: [...(x.turns ?? []), { from: "human" as const, text: said, atMin: 0 }] }));

    const c = card.value;
    const t = threadOf();
    if (t) {
      t.messages.push({ id: `qa${Date.now()}`, from: "human", author: "Jean-Christophe", atMin: 0, kind: "text", text: `Réponse à « ${q.text} » : ${said}` });
      t.lastMin = 0; t.unread = 0;
      if (!openQuestions.value.length && t.state === "waiting-you") t.state = "active";
    }
    if (c && c.blocker && !openQuestions.value.length) { delete c.blocker; c.unread = 0; }
  }

  // Demande de précision : la question reste ouverte ; l'agent répond avec le prochain followup.
  function askLocal(qid: string, text: string) {
    const msg = text.trim();
    const q = detail.value.questions.find((x) => x.id === qid && x.status === "open");
    if (!q || !msg) return;
    patchQuestion(qid, (x) => ({ ...x, turns: [...(x.turns ?? []), { from: "human" as const, text: msg, atMin: 0 }] }));
    setTimeout(() => {
      const cur = detail.value.questions.find((x) => x.id === qid);
      if (!cur) return;
      const n = (cur.turns ?? []).filter((t) => t.from === "agent").length;
      const reply = cur.followups?.[n] ?? "Je précise dans le cadrage : la réponse figurera dans la prochaine version.";
      patchQuestion(qid, (x) => ({ ...x, turns: [...(x.turns ?? []), { from: "agent" as const, text: reply, atMin: 0 }] }));
    }, 900);
  }

  // Retours sur le diff : brouillons, puis envoyés d'un coup au fil de la tâche.
  // Démo mock : tout est local. Vrai cœur : les retours journalisés viennent du détail, seuls les brouillons restent locaux.
  const local = computed(() => commentsState.value[id.value] ?? []);
  const comments = computed<DiffComment[]>(() => (full.value ? local.value : [...(detail.value.comments ?? []), ...local.value.filter((c) => c.status === "draft")]));
  const draftCount = computed(() => local.value.filter((c) => c.status === "draft").length);
  const setComments = (l: DiffComment[]) => { commentsState.value = { ...commentsState.value, [id.value]: l }; };
  function addComment(file: string, hunk: number, line: number, text: string) {
    const msg = text.trim();
    if (!msg) return;
    setComments([...local.value, { id: `dc${Date.now()}${local.value.length}`, file, hunk, line, text: msg, atMin: 0, status: "draft" }]);
  }
  function removeComment(cid: string) { setComments(local.value.filter((c) => c.id !== cid)); }
  function sendLocalComments() {
    const drafts = local.value.filter((c) => c.status === "draft");
    if (!drafts.length) return;
    setComments(local.value.map((c) => (c.status === "draft" ? { ...c, status: "sent" as const } : c)));
    const list = drafts.map((c) => `${c.file}:${c.line + 1} — ${c.text}`).join("\n");
    const text = `Retours sur le diff (${drafts.length}) :\n${list}`;
    const t = threadOf();
    if (t) {
      t.messages.push({ id: `dc${Date.now()}`, from: "human", author: "Jean-Christophe", atMin: 0, kind: "intervention", text });
      t.lastMin = 0; t.unread = 0;
    }
    const step = card.value?.step ?? "building";
    extraJournal.value = { ...extraJournal.value, [id.value]: [{ id: `jx${Date.now()}`, atMin: 0, step, who: "Jean-Christophe", kind: "message", text: `${drafts.length} retour${drafts.length > 1 ? "s" : ""} sur le diff envoyé${drafts.length > 1 ? "s" : ""}` }, ...(extraJournal.value[id.value] ?? [])] };
  }

  const pushJournal = (kind: JournalEvent["kind"], text: string) => {
    const step = card.value?.step ?? "building";
    extraJournal.value = { ...extraJournal.value, [id.value]: [{ id: `jx${Date.now()}`, atMin: 0, step, who: "Jean-Christophe", kind, text }, ...(extraJournal.value[id.value] ?? [])] };
  };

  // Pistes : le choix est posté au fil de la carte et au journal.
  function chooseLocal(pisteId: string) {
    const p = detail.value.pistes?.pistes.find((x) => x.id === pisteId);
    if (!p) return;
    chosenState.value = { ...chosenState.value, [id.value]: pisteId };
    const text = `Piste choisie : ${p.title}`;
    const t = threadOf();
    if (t) { t.messages.push({ id: `pc${Date.now()}`, from: "human", author: "Jean-Christophe", atMin: 0, kind: "verdict", text }); t.lastMin = 0; t.unread = 0; }
    pushJournal("verdict", text);
  }

  // ─── Actions réelles (vrai cœur) : une commande de la passerelle, le reçu dit ce qui s'est passé ───────────
  // Pas de mise à jour optimiste : l'état d'envoi ne vit que le temps de la requête, puis le détail est relu au cœur.
  const sending = useState<Record<string, boolean>>("card-sending", () => ({}));
  const isSending = (key: string) => !!sending.value[`${id.value}:${key}`];
  async function act(key: string, command: Command): Promise<ActionResult> {
    const k = `${id.value}:${key}`;
    if (sending.value[k]) return { ok: false, message: "Un envoi est déjà en cours" };
    if (!gw.can(command.kind)) return { ok: false, message: "Ce cœur n'accepte pas cette action" };
    sending.value = { ...sending.value, [k]: true };
    try {
      const receipt = await gw.send(command);
      // Un conflit veut dire que l'état a changé sous nos pieds : on le relit pour montrer le vrai.
      if (!receipt.ok) { if (receipt.error.code === "conflict") await reloadNow(); return { ok: false, message: refusal(receipt.error) }; }
      await reloadNow();
      return { ok: true };
    } finally {
      sending.value = { ...sending.value, [k]: false };
    }
  }
  const done: Promise<ActionResult> = Promise.resolve({ ok: true });
  const answer = (qid: string, a: { optionId?: string; text?: string }): Promise<ActionResult> => {
    if (full.value) { answerLocal(qid, a); return done; }
    return act(`answer:${qid}`, { kind: "answer", task: id.value, question: qid, ...(a.optionId ? { optionId: a.optionId } : {}), ...(a.text?.trim() ? { text: a.text.trim() } : {}) });
  };
  const askClarification = (qid: string, text: string): Promise<ActionResult> => {
    if (full.value) { askLocal(qid, text); return done; }
    return act(`clarify:${qid}`, { kind: "clarify", task: id.value, question: qid, text });
  };
  const choosePiste = (pisteId: string): Promise<ActionResult> => {
    if (full.value) { chooseLocal(pisteId); return done; }
    return act("piste", { kind: "choose-piste", task: id.value, piste: pisteId });
  };
  // Un seul lot : les brouillons partent ensemble, puis le brouillon local est vidé (les retours reviennent du cœur).
  async function sendComments(): Promise<ActionResult> {
    if (full.value) { sendLocalComments(); return { ok: true }; }
    const drafts = local.value.filter((c) => c.status === "draft");
    if (!drafts.length) return { ok: false, message: "Aucun retour en brouillon" };
    if (drafts.length > MAX_COMMENTS) return { ok: false, message: `${MAX_COMMENTS} retours au plus par lot : supprime-en ${drafts.length - MAX_COMMENTS}` };
    const r = await act("comments", { kind: "comment", task: id.value, comments: drafts.map((c) => ({ file: c.file, hunk: c.hunk, line: c.line, text: c.text })) });
    if (r.ok) setComments(local.value.filter((c) => c.status !== "draft"));
    return r;
  }
  // ─── Preuves visuelles réelles (ADR 0006) : revue, commentaires ancrés, régénération ──────────────────────
  // Même convention que les autres actions : un reçu, des erreurs par code, relecture du détail, aucun état optimiste.
  const reviewProof = (key: string, state: "ok" | "retry", note?: string): Promise<ActionResult> =>
    act(`proof-review:${key}`, { kind: "proof-review", task: id.value, key, state, ...(note?.trim() ? { note: note.trim() } : {}) });
  const commentProof = (d: Omit<ProofDraft, "id">): Promise<ActionResult> =>
    act(`proof-comment:${d.key}`, { kind: "proof-comment", task: id.value, key: d.key, device: d.device, lang: d.lang, theme: d.theme, ...(d.x === undefined || d.y === undefined ? {} : { x: d.x, y: d.y }), text: d.text.trim() });
  // La régénération est asynchrone côté cœur : le reçu dit « demandée ». On relit le détail jusqu'à ce qu'une nouvelle capture arrive.
  async function regenerateProof(key?: string): Promise<ActionResult> {
    const flag = `${id.value}:proof-regen`;
    if (sending.value[flag]) return { ok: false, message: "Une régénération est déjà en cours" };
    const stamp = () => Object.fromEntries((core.value[id.value]?.view?.visual?.keys ?? []).filter((k) => !key || k.id === key).map((k) => [k.id, k.capturedAt]));
    const before = stamp();
    sending.value = { ...sending.value, [flag]: true };
    try {
      const r = await act("proof-regen-request", { kind: "proof-regenerate", task: id.value, ...(key ? { key } : {}) });
      if (!r.ok) return r;
      for (let i = 0; i < 40; i++) {
        await sleep(1500);
        await reloadNow();
        const now = stamp();
        if (Object.keys(now).length && Object.entries(now).some(([k, at]) => before[k] !== at)) return { ok: true };
      }
      return { ok: true, note: "La régénération est demandée ; les nouvelles captures ne sont pas encore arrivées" };
    } finally {
      sending.value = { ...sending.value, [flag]: false };
    }
  }
  const proofDrafts = computed<ProofDraft[]>(() => proofDraftState.value[id.value] ?? []);
  const setProofDrafts = (l: ProofDraft[]) => { proofDraftState.value = { ...proofDraftState.value, [id.value]: l }; };
  function addProofDraft(d: Omit<ProofDraft, "id">) {
    const text = d.text.trim();
    if (!text) return;
    setProofDrafts([...proofDrafts.value, { ...d, text, id: `pd${Date.now()}${proofDrafts.value.length}` }]);
  }
  const removeProofDraft = (draftId: string) => setProofDrafts(proofDrafts.value.filter((d) => d.id !== draftId));
  // Un commentaire par envoi (le cœur journalise un reçu par `proof-comment`), dans l'ordre. Un échec est signalé et son brouillon reste,
  // avec tous ceux qui n'ont pas été envoyés : rien ne se perd.
  async function sendProofDrafts(): Promise<{ sent: number; failures: { draft: ProofDraft; message: string }[] }> {
    const queue = [...proofDrafts.value];
    const failures: { draft: ProofDraft; message: string }[] = [];
    let sent = 0;
    for (const draft of queue) {
      const r = await commentProof(draft);
      if (r.ok) { sent += 1; setProofDrafts(proofDrafts.value.filter((d) => d.id !== draft.id)); }
      else failures.push({ draft, message: r.message });
    }
    return { sent, failures };
  }
  // Le post-mortem (ADR 0007) : validé ici (obligatoire, bornes), puis une commande `postmortem` ; le détail est relu au cœur.
  // Le dernier enregistrement fait foi : renvoyer le formulaire remplace l'écrit précédent.
  function recordPostmortem(draft: PostmortemDraft): Promise<ActionResult> {
    const built = buildPostmortem(id.value, draft);
    if (!built.ok) return Promise.resolve({ ok: false, message: built.message });
    return act("postmortem", built.command);
  }
  const askStatus = (text?: string): Promise<ActionResult> => act("ask", { kind: "ask", task: id.value, ...(text?.trim() ? { text: text.trim() } : {}) });
  const sendMessage = (text: string): Promise<ActionResult> => act("message", { kind: "message", task: id.value, text });
  // Ce que l'interface peut offrir : tout en démo mock ; sur un cœur, seulement ce que `capabilities` annonce (`clarify` demande l'effet).
  const can = computed(() => ({
    answer: full.value || gw.can("answer"), clarify: full.value || gw.can("clarify"), piste: full.value || gw.can("choose-piste"),
    comment: full.value || gw.can("comment"), message: !full.value && gw.can("message"), ask: !full.value && gw.can("ask"), postmortem: !full.value && gw.can("postmortem"),
    proofReview: !full.value && gw.can("proof-review"), proofComment: !full.value && gw.can("proof-comment"), proofRegenerate: !full.value && gw.can("proof-regenerate"),
  }));

  // Relance d'un run : un nouveau run « en cours » en tête, qui progresse comme les autres.
  function rerun(runId: string) {
    const src = rawRuns.value.find((r) => r.id === runId);
    if (!src) return;
    const run: TestRun = {
      id: `${src.id}-rr${Date.now()}`, label: `${src.label} (relance)`, commit: src.commit, trigger: "manuel", state: "running", outcome: "pass", startedMin: 0,
      total: src.total, done: 0, passed: 0, failed: 0, skipped: 0, suites: src.suites.map((s) => ({ name: s.name, total: s.total, done: 0, failed: 0 })), failures: [], log: ["$ relance de la suite…"],
    };
    runsState.value = { ...runsState.value, [id.value]: [run, ...rawRuns.value] };
    syncTimer();
  }

  // Commentaires d'artefacts (pistes, écrans) : brouillons, puis envoyés d'un coup au fil de la tâche.
  const artComments = computed<ArtifactComment[]>(() => artState.value[id.value] ?? []);
  const artDraftCount = computed(() => artComments.value.filter((c) => c.status === "draft").length);
  const setArt = (l: ArtifactComment[]) => { artState.value = { ...artState.value, [id.value]: l }; };
  function addArtComment(scope: ArtifactComment["scope"], target: string, text: string) {
    const msg = text.trim();
    if (!msg) return;
    setArt([...artComments.value, { id: `ac${Date.now()}${artComments.value.length}`, scope, target, text: msg, atMin: 0, status: "draft" }]);
  }
  function removeArtComment(cid: string) { setArt(artComments.value.filter((c) => c.id !== cid)); }
  function sendArtComments() {
    const drafts = artComments.value.filter((c) => c.status === "draft");
    if (!drafts.length) return;
    setArt(artComments.value.map((c) => (c.status === "draft" ? { ...c, status: "sent" as const } : c)));
    const label = (c: ArtifactComment) => (c.scope === "piste" ? detail.value.pistes?.pistes.find((p) => p.id === c.target)?.title : detail.value.pistes?.pistes.flatMap((p) => p.screens).find((s) => s.id === c.target)?.name ?? detail.value.visual?.keys.find((k) => k.id === c.target)?.name) ?? c.target;
    const text = `Retours sur les artefacts (${drafts.length}) :\n${drafts.map((c) => `${c.scope === "piste" ? "Piste" : "Écran"} ${label(c)} — ${c.text}`).join("\n")}`;
    const t = threadOf();
    if (t) { t.messages.push({ id: `ac${Date.now()}`, from: "human", author: "Jean-Christophe", atMin: 0, kind: "intervention", text }); t.lastMin = 0; t.unread = 0; }
    pushJournal("message", `${drafts.length} retour${drafts.length > 1 ? "s" : ""} sur les artefacts envoyé${drafts.length > 1 ? "s" : ""}`);
  }

  // Écrans : régénérer une capture la met au commit courant ; la revue (ok / à refaire) ne vaut que pour une capture à jour.
  function regenShots(keyId: string) {
    const head = baseDetail.value.visual?.head;
    if (!head || !baseDetail.value.visual?.keys.some((k) => k.id === keyId)) return;
    shotsState.value = { ...shotsState.value, [id.value]: { ...(shotsState.value[id.value] ?? {}), [keyId]: { commit: head, capturedMin: 0 } } };
    const { [keyId]: _drop, ...rest } = reviewState.value[id.value] ?? {};
    reviewState.value = { ...reviewState.value, [id.value]: rest };
  }
  const shotReview = computed<Record<string, "ok" | "retry" | undefined>>(() => reviewState.value[id.value] ?? {});
  function setShotReview(keyId: string, v: "ok" | "retry" | undefined): boolean {
    const key = detail.value.visual?.keys.find((k) => k.id === keyId);
    if (!key) return false;
    if (v === "ok" && key.commit !== detail.value.visual?.head) return false;
    const cur = { ...(reviewState.value[id.value] ?? {}) };
    if (v) cur[keyId] = v; else delete cur[keyId];
    reviewState.value = { ...reviewState.value, [id.value]: cur };
    return true;
  }

  const totals = computed(() => {
    const done = detail.value.steps.filter((s) => s.status !== "planned");
    const tokens = done.reduce<Tokens>((a, s) => ({ in: a.in + s.tokens.in, out: a.out + s.tokens.out, cache: a.cache + s.tokens.cache }), { in: 0, out: 0, cache: 0 });
    return {
      min: done.reduce((a, s) => a + s.min, 0), humanWaitMin: done.reduce((a, s) => a + s.humanWaitMin, 0), tokens,
      cost: Math.round(done.reduce((a, s) => a + s.cost, 0) * 100) / 100,
    };
  });

  const siblings = computed<{ label: string; index: number; list: Card[]; prev?: Card; next?: Card }>(() => {
    const c = card.value;
    if (!c) return { label: "", index: 0, list: [] };
    const sameTheme = c.theme ? cards.value.filter((x) => x.theme === c.theme) : [];
    const byTheme = sameTheme.length >= 2;
    const group = byTheme ? sameTheme : cards.value.filter((x) => x.context === c.context);
    const label = byTheme ? c.theme! : (contexts.find((x) => x.id === c.context)?.label ?? c.context);
    const full = [...group].sort((a, b) => a.sinceMin - b.sinceMin);
    const i = full.findIndex((x) => x.task === c.task);
    const n = full.length;
    return {
      label, index: i + 1, list: full.filter((x) => x.task !== c.task),
      ...(n >= 2 ? { prev: full[(i - 1 + n) % n]!, next: full[(i + 1) % n]! } : {}),
    };
  });

  return { detail, full, can, recordPostmortem, isSending, closed, status, refreshing, reload, loadError: computed(() => entry.value?.error), answer, askClarification, askStatus, sendMessage, openQuestions, siblings, totals, comments, draftCount, addComment, removeComment, sendComments,
    choosePiste, reviewProof, commentProof, regenerateProof, proofDrafts, addProofDraft, removeProofDraft, sendProofDrafts, rerun, runningCount, artComments, artDraftCount, addArtComment, removeArtComment, sendArtComments, regenShots, shotReview, setShotReview };
}
