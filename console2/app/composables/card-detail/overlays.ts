// Les surcouches locales de la fiche, démo mock surtout : réponses aux questions, retours sur le diff, piste choisie, runs qui avancent, commentaires
// d'artefacts, captures régénérées. Elles se posent sur le détail de base (`useCardLoad`) pour faire `detail`, ce que lisent les pages.
// Sur un vrai cœur, seuls les brouillons de commentaires restent locaux (le reste vient du cœur).
import type { ComputedRef } from "vue";
import { deriveRun } from "~/data/detail";
import type { ArtifactComment, Card, CardDetail, CardQuestion, DiffComment, JournalEvent, TestRun, Thread } from "~/data/types";

// Timer global partagé : un seul setInterval pour tous les runs en cours, côté client uniquement.
let liveTimer: ReturnType<typeof setInterval> | undefined;
const hasRunning = (m: Record<string, TestRun[]>) => Object.values(m).some((l) => l.some((r) => r.state === "running"));
const finish = (r: TestRun): TestRun => ({ ...deriveRun(r, r.total), state: r.outcome ?? "pass", durationSec: Math.max(8, Math.round(r.total * 0.9)) });
const stepRun = (r: TestRun): TestRun => {
  if (r.state !== "running") return r;
  const done = Math.min(r.total, r.done + 1 + Math.floor(Math.random() * 4));
  return done >= r.total ? finish(r) : { ...r, done };
};

export function useCardOverlays(id: ComputedRef<string>, card: ComputedRef<Card | undefined>, full: ComputedRef<boolean>, baseDetail: ComputedRef<CardDetail>, threadFor: (ref: string) => Thread | undefined) {
  const overrides = useState<Record<string, CardQuestion[]>>("card-questions", () => ({}));
  const commentsState = useState<Record<string, DiffComment[]>>("card-diff-comments", () => ({}));
  const extraJournal = useState<Record<string, JournalEvent[]>>("card-journal-extra", () => ({}));

  // Surcouches mutables du lot 4 (clé = tâche) : runs, piste choisie, captures régénérées, revues d'écran, commentaires d'artefacts.
  const runsState = useState<Record<string, TestRun[]>>("card-runs", () => ({}));
  const chosenState = useState<Record<string, string>>("card-piste-chosen", () => ({}));
  const shotsState = useState<Record<string, Record<string, { commit: string; capturedMin: number }>>>("card-shots", () => ({}));
  const reviewState = useState<Record<string, Record<string, "ok" | "retry">>>("card-shot-review", () => ({}));
  const artState = useState<Record<string, ArtifactComment[]>>("card-art-comments", () => ({}));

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
  // Démo mock : tout est local. Vrai cœur : les retours journalisés viennent du détail ; restent locaux les brouillons et les retours envoyés que le cœur n'a pas encore rendus (optimiste).
  const local = computed(() => commentsState.value[id.value] ?? []);
  const comments = computed<DiffComment[]>(() => (full.value ? local.value : [...(detail.value.comments ?? []), ...local.value.filter((c) => c.status === "draft" || c.status === "sent")]));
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

  return {
    detail, rawRuns, runningCount, openQuestions, answerLocal, askLocal, chooseLocal, comments, local, draftCount, setComments, addComment, removeComment, sendLocalComments,
    rerun, artComments, artDraftCount, addArtComment, removeArtComment, sendArtComments, regenShots, shotReview, setShotReview,
  };
}
