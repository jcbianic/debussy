// The shapes a card's presenters are tested with: a card on the board « self » at « À valider », its framing (two versions, the first
// sent back), its demo awaiting the validation, and a questionnaire with one question answered and one open.
import type { CardAwaited, CardChange, CardDetail, CardDiffSource, CardGroup, CardShelf, CardWaitingLine } from "../app/utils/cards.ts";

const deposit = (id: number, type: string, name: string, more = {}) => ({ id, type, label: type, name, at: `2026-11-0${id < 10 ? 8 : 9}T10:00:00Z`, actor: "id-1", actor_name: "card-1", actor_kind: "session", questions: [], url: "", plan: false, key: "", config: "", side: "", ref: "", description: "", expect: "", commit: "", commit_at: "", path: "", comments: [], nodes: [], tally: {}, pruned: false, recipe: "", recipe_label: "", job: 0, proposals: [], steps: [], preamble: "", ...more });

export const FRAMING: CardShelf = {
  type: "framing", label: "Le cadrage", form: "file", description: "", cite: true, count: 2, awaited: false, open: 0, questions: 0, answered: 0,
  versions: [
    { n: 1, conform: 0, adjust: 0, proofs: [], commit: "", commit_at: "", deposits: [deposit(3, "framing", "cadrage.md")], decision: { id: 4, decision: "framing", option: "revise", text: "Verdict de cadrage : Réviser", green: false, note: "Garde le tri actuel.", at: "", actor: "director", actor_name: "director" } },
    { n: 2, conform: 0, adjust: 0, proofs: [], commit: "", commit_at: "", deposits: [deposit(5, "framing", "cadrage.md")], decision: { id: 6, decision: "framing", option: "go", text: "Verdict de cadrage : Go", green: true, note: "", at: "", actor: "director", actor_name: "director" } },
  ],
};
export const DEMO: CardShelf = {
  type: "demo", label: "La démo", form: "file", description: "", cite: true, count: 2, awaited: true, open: 0, questions: 0, answered: 0,
  versions: [{ n: 1, conform: 0, adjust: 0, proofs: [], commit: "", commit_at: "", deposits: [deposit(8, "demo", "avant.png"), deposit(9, "demo", "apres.png")], decision: null }],
};
export const QUESTIONS: CardShelf = {
  type: "questions", label: "Questions", form: "questionnaire", description: "", cite: true, count: 1, awaited: false, open: 1, questions: 2, answered: 1,
  versions: [{ n: 1, conform: 0, adjust: 0, proofs: [], commit: "", commit_at: "", decision: null, deposits: [deposit(12, "questions", "questions.toml", { questions: [
    { id: "mobile", text: "Garder la colonne ?", context: "Elle prend 30 %.", recommend: "keep", why: "Elle sert à trier.",
      options: [{ id: "keep", label: "La garder" }, { id: "drop", label: "La retirer" }], after: null, asked: true,
      answer: { option: "drop", label: "La retirer", note: "Trop large.", at: "", actor: "director", actor_name: "director" } },
    { id: "tri", text: "Quel tri ?", context: "", recommend: "", why: "", options: [{ id: "a", label: "Activité" }, { id: "c", label: "Création" }], after: null, asked: true, answer: null },
  ] })] }],
};
/** `QUESTIONS` where « mobile » (answered) carries a wider context, in Markdown, and « tri » (open) carries none. */
export const QUESTIONS_WIDE: CardShelf = {
  ...QUESTIONS,
  versions: [{ n: 1, conform: 0, adjust: 0, proofs: [], commit: "", commit_at: "", decision: null, deposits: [deposit(12, "questions", "questions.toml", { questions: [
    { ...QUESTIONS.versions[0]!.deposits[0]!.questions[0]!, background: "# Le détail\n\nLe **contexte** large." },
    QUESTIONS.versions[0]!.deposits[0]!.questions[1]!,
  ] })] }],
};
/** Every question answered: one with an option and a note, one free text (no option). */
export const QUESTIONS_DONE: CardShelf = {
  ...QUESTIONS, open: 0, questions: 2, answered: 2,
  versions: [{ n: 1, conform: 0, adjust: 0, proofs: [], commit: "", commit_at: "", decision: null, deposits: [deposit(12, "questions", "questions.toml", { questions: [
    QUESTIONS.versions[0]!.deposits[0]!.questions[0]!,
    { ...QUESTIONS.versions[0]!.deposits[0]!.questions[1]!, answer: { option: "", label: "", note: "Par priorité.", at: "", actor: "director", actor_name: "director" } },
  ] })] }],
};
/** « mobile » (not answered) and « pourquoi », asked only when « mobile » is answered « drop ». */
export const BRANCHING: CardShelf = {
  ...QUESTIONS,
  versions: [{ n: 1, conform: 0, adjust: 0, proofs: [], commit: "", commit_at: "", decision: null, deposits: [deposit(30, "questions", "questions.toml", { questions: [
    { id: "mobile", text: "Garder la colonne ?", context: "", recommend: "", why: "", options: [{ id: "keep", label: "La garder" }, { id: "drop", label: "La retirer" }], after: null, asked: true, answer: null },
    { id: "pourquoi", text: "Pourquoi la retirer ?", context: "", recommend: "", why: "", options: [{ id: "wide", label: "Trop large" }, { id: "ugly", label: "Peu lisible" }], after: { question: "mobile", option: "drop" }, asked: false, answer: null },
    { id: "tri", text: "Quel tri ?", context: "", recommend: "", why: "", options: [{ id: "a", label: "Activité" }, { id: "c", label: "Création" }], after: null, asked: true, answer: null },
  ] })] }],
};
/** `BRANCHING` answered: « mobile » is « keep », so « pourquoi » is not asked. */
export const BRANCHING_DONE: CardShelf = {
  ...BRANCHING, open: 0, questions: 2, answered: 2,
  versions: [{ n: 1, conform: 0, adjust: 0, proofs: [], commit: "", commit_at: "", decision: null, deposits: [deposit(30, "questions", "questions.toml", { questions: BRANCHING.versions[0]!.deposits[0]!.questions.map((q) => q.asked ? { ...q, answer: { option: q.options[0]!.id, label: q.options[0]!.label, note: "", at: "", actor: "director", actor_name: "director" } } : q) })] }],
};
/** An artifact of the form `server`: one version, deposited at a commit (no file, no address). */
export const SERVER: CardShelf = {
  type: "app", label: "L'application", form: "server", description: "", cite: true, count: 1, awaited: false, open: 0, questions: 0, answered: 0,
  versions: [{ n: 1, conform: 0, adjust: 0, proofs: [], commit: "abc1234", commit_at: "", decision: null, deposits: [deposit(20, "app", "L'application", { commit: "abc1234", path: "/panier" })] }],
};
export const PR_URL = "https://github.com/acme/produit/pull/12";
export const PR: CardShelf = {
  type: "pr", label: "La PR", form: "link", description: "", cite: true, count: 2, awaited: false, open: 0, questions: 0, answered: 0,
  versions: [
    { n: 1, conform: 0, adjust: 0, proofs: [], commit: "", commit_at: "", deposits: [deposit(14, "pr", "Le tableau", { url: PR_URL })], decision: null },
    { n: 2, conform: 0, adjust: 0, proofs: [], commit: "", commit_at: "", deposits: [deposit(15, "pr", "Le tableau, corrigé", { url: `${PR_URL}0` })], decision: null },
  ],
};
export const GROUPS: CardGroup[] = [{ label: "Cadrage", types: [FRAMING, QUESTIONS] }, { label: "Revue", types: [DEMO] }];
export const AWAITED: CardAwaited = {
  id: "validation", label: "Validation", on: ["demo"], since: "2026-11-08T10:00:00Z", waiting: 4_320, deposits: DEMO.versions[0]!.deposits,
  options: [{ id: "ok", label: "Validé", green: true, note: false }, { id: "fix", label: "Corriger", green: false, note: true }],
};
/** A line of its journal that waits for an answer the Director may write (a second, that a session answers, is `ADVICE`). */
export const WAITING: CardWaitingLine = {
  id: 14, kind: "question", label: "Question au Directeur", text: "Une page ou deux ?\n\nLe **tri** change selon le choix.", at: "2026-11-09T10:05:00Z", actor: "id-1", actor_name: "card-42", agent: "", has_face: false,
  by: "director", answerable: [{ id: "answer", label: "Réponse du Directeur", by: "director", answers: "question" }],
};
/** A line of the card's journal, every field there (as the gateway answers): the question of `WAITING` once written, and its answer, are two of them. */
export const journalLine = (id: number, more: Partial<CardDetail["journal"][number]> = {}): CardDetail["journal"][number] => ({
  id, at: "2026-11-09T10:00:00Z", actor: "id-1", actor_name: "card-42", kind: "note", text: "", card: 1, card_title: "Le tri", board: "", state: "", state_label: "",
  artifact: "", label: "", decision: "", option: "", green: false, note: "", to: 0, ...more,
});
export const ADVICE: CardWaitingLine = { ...WAITING, id: 16, label: "Avis demandé", text: "Quel tri ?", by: "session", answerable: [] };
export const detail = (more: Partial<CardDetail> = {}): CardDetail => ({
  card: { tuning: null, pull: "", pull_url: "", id: 1, title: "Le tri", brief: "Trier par activité.", state: "validation", state_at: "2026-11-09T09:06:00Z", board: "self", board_name: "Soi", requester: "director", director: "", requester_name: "director", created_at: "2026-11-07T14:02:00Z", updated_at: "", archived_at: null, type: "work", issue: "", issue_url: "", routine: "", parent: 0, brief_files: [], learns: "", theme: "", lot: "", learns_name: "", asked_from: "", asked_from_name: "" },
  follows: [], followed_by: [], artifacts_first: [],
  board_name: "Self",
  board_icon: "rocket",
  activity: { word: "awaits", since: "2026-11-09T09:05:00Z", late: false, stalled: false, handler: "id-1", handler_name: "card-42", handler_agent: "", active: 0, at_work: [], participants: [], cost_usd: 0, deposited: [], progress: "", progress_at: "", turn: 0, paused: false, paused_since: "", paused_reason: "", waits_for: "", waits_on: "", waits_at: "", kept_by: "", failure: "", quota_cut_at: "", missed: [], jobs: [] },
  title_provisional: false, lot: null, lots: [], tuned: null, seen: 0, gate: 0, walked: [], marks: [], journal: [], sessions: [], moves: [], gates: [], handler: null, type: null, outcome: "", stray: false, retypes: [], writable: [], artifacts: [], decisions: [], awaited: [AWAITED], held: [], waiting: [],
  course: [
    { stage: "framing", label: "Cadrage", status: "visited", seconds: 60, result: false, decisions: [], pieces: [], steps: [{ state: "framing", label: "Cadrage", status: "visited", visits: [{ entered: "a", left: "b" }], seconds: 60 }] },
    { stage: "validation", label: "À valider", status: "current", seconds: 60, result: true, decisions: [{ decision: "validation", label: "Validation", status: "awaited", option: "", option_label: "", green: false, before: "delivered", opens: "validation", pieces: [{ type: "demo", role: "judged" }] }], pieces: [], steps: [{ state: "validation", label: "À valider", status: "current", visits: [{ entered: "b", left: null }], seconds: 60 }] },
  ],
  since: "2026-11-09T09:06:00Z", groups: GROUPS, waited: 14_940, demands: [], ask_steps: [], agents: [], recapped_at: "", split: null, measure: null, contract: null, targets: [], signal: { out: 0, of: 0, others: 0, outside: false, within: false, unranged: 0, n: 0, need: 8 },
  ...more,
});

const shot = (id: number, side: string, ref: string, more = {}) => deposit(id, "screens", `${side}.png`, { key: "board", config: "device=mobile,theme=dark", side, ref, ...more });
export const CAPTURES: CardShelf = {
  type: "screens", label: "Les écrans", form: "captures", description: "", cite: true, count: 3, awaited: false, open: 0, questions: 0, answered: 0,
  versions: [{
    n: 1, decision: null, commit: "", commit_at: "", conform: 0, adjust: 0, deposits: [deposit(20, "screens", "plan.toml", { plan: true })],
    proofs: [
      { key: "board", label: "Le board", expect: "La colonne Activité tient sans déborder.", config: "device=mobile,theme=dark", reference: true, mark: null, before: shot(21, "before", "v5"), after: shot(22, "after", "card-8", { comments: [{ text: "Le bandeau déborde.", at: "2026-11-09T10:00:00Z", actor: "director", actor_name: "director", id: 1, mark: null }] }) },
      { key: "board", label: "Le board", expect: "La colonne Activité tient sans déborder.", config: "device=desktop,theme=light", reference: false, mark: null, before: null, after: shot(23, "after", "card-8", { config: "device=desktop,theme=light" }) },
      { key: "card", label: "La page d'une carte", expect: "Le bandeau de verdict reste visible.", config: "", reference: true, mark: null, before: null, after: null },
    ],
  }],
};
/** The same screens at two commits: the second version has the board in both its configs, both sides, and the card's key with nothing yet. */
const paired = (id: number, ref: string, config = "device=mobile,theme=dark") => ({
  key: "board", label: "Le board", expect: "", config, reference: config === "device=mobile,theme=dark", mark: null,
  before: shot(id, "before", "v5", { config }), after: shot(id + 1, "after", ref, { config }),
});
export const CAPTURES_AT_COMMITS: CardShelf = {
  ...CAPTURES, count: 6,
  versions: [
    { ...CAPTURES.versions[0]!, commit: "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678", commit_at: "2026-11-09T10:00:00Z" },
    { n: 2, decision: null, conform: 0, adjust: 0, commit: "9f8e7d6c5b4a39281706f5e4d3c2b1a098765432", commit_at: "2026-11-10T16:30:00Z", deposits: [], proofs: [paired(31, "9f8e7d6"), paired(33, "9f8e7d6", "device=desktop,theme=light"), { key: "card", label: "La page d'une carte", expect: "", config: "", reference: true, mark: null, before: null, after: null }] },
  ],
};
/** The same screens as clips (card 507): the names end in `.webm`, so the console reads them as videos. */
const clipped = <T extends { name: string } | null>(shot: T): T => (shot ? { ...shot, name: shot.name.replace(/\.png$/, ".webm") } : shot);
export const CAPTURES_CLIPS: CardShelf = {
  ...CAPTURES,
  versions: CAPTURES.versions.map((v) => ({ ...v, proofs: v.proofs.map((p) => ({ ...p, before: clipped(p.before), after: clipped(p.after) })) })),
};
/** What the card's branch changed: an edit with two hunks' worth of context, and a new file. */
export const CHANGES: CardChange[] = [
  { path: "core/tri.py", nature: "source", kind: "edit", added: 1, removed: 1, truncated: false, comments: [], repository: "app", pull: 0, rows: [
    { kind: "hunk", old: null, new: null, text: "@@ -4,3 +4,3 @@" },
    { kind: "ctx", old: 4, new: 4, text: "def tri(xs):" },
    { kind: "del", old: 5, new: null, text: "    return xs" },
    { kind: "add", old: null, new: 5, text: "    return sorted(xs)" },
  ] },
  { path: "notes.md", nature: "docs", kind: "write", added: 2, removed: 0, truncated: false, comments: [], repository: "app", pull: 0, rows: [
    { kind: "hunk", old: null, new: null, text: "@@ -0,0 +1,2 @@" },
    { kind: "add", old: null, new: 1, text: "un" },
    { kind: "add", old: null, new: 2, text: "deux" },
  ] },
];

/** What the diff of `CHANGES` was read on: one repository, nothing missing. */
export const SOURCE: CardDiffSource = { repository: "app", repository_name: "acme/app", clone: "/c/app", head: "card-42", base: "origin/HEAD", source: "default", missing: "", missing_from: "", looked: [], files: 2, added: 3, removed: 1, pull: 0, pull_url: "", pull_state: "", stale: false, fetched_at: "", copied: false, runner_name: "", pulls: [], chosen: false, artifact: 0, merge: null, publish: null };

/** A box's question, answered (« x ») at 09:12 or not. */
const boxQuestion = (id: string, answered = false) => ({
  id, text: `Question ${id} ?`, context: "", background: "", options: [{ id: "x", label: "X" }, { id: "y", label: "Y" }], recommend: "x", why: "Parce que.", after: null, asked: true,
  answer: answered ? { option: "x", label: "X", note: "", at: "2026-11-20T09:12:00", actor: "director", actor_name: "Directeur" } : null,
});
const box = (id: string, label: string, state: string, level: number, needs: string[], more: Record<string, unknown> = {}) => ({
  id, label, needs, unblocks: [] as string[], context: "", level, state, questions: [] as ReturnType<typeof boxQuestion>[], prints: {} as Record<string, string>, comments: [], progress: "", taken: 0, ...more,
});
const asked = (id: string, n: number, answered = 0) => {
  const questions = Array.from({ length: n }, (_, i) => boxQuestion(`${id}${i + 1}`, i < answered));
  return { questions, prints: Object.fromEntries(questions.map((q) => [q.id, `p-${q.id}`])) };
};
/** A dag on four levels: « Périmètre » treated, « Données » and « Canal » ready (3 and 2 questions), « Stockage » blocked after « Données », « Rythme » dashed after « Stockage ». */
export const DAG_NODES = [
  box("perimetre", "Périmètre", "done", 0, [], { unblocks: ["donnees", "canal"], context: "Ce que le dag couvre.", ...asked("perimetre", 2, 2) }),
  box("donnees", "Données", "ready", 1, ["perimetre"], { unblocks: ["stockage"], context: "Où vivent les données.", ...asked("donnees", 3) }),
  box("canal", "Canal", "ready", 1, ["perimetre"], asked("canal", 2)),
  box("stockage", "Stockage", "blocked", 2, ["donnees"], { unblocks: ["rythme"], ...asked("stockage", 2) }),
  box("rythme", "Rythme", "dashed", 3, ["stockage"], { context: "Selon le stockage." }),
];
export const DAG_TALLY = { done: 1, ready: 2, blocked: 1, dashed: 1 };
export const DAG: CardShelf = {
  type: "plan", label: "Le DAG", form: "dag", description: "", cite: true, count: 1, awaited: false, open: 5, questions: 9, answered: 2,
  versions: [{ n: 3, conform: 0, adjust: 0, proofs: [], commit: "", commit_at: "", decision: null, deposits: [deposit(40, "plan", "plan.toml", { nodes: DAG_NODES, tally: DAG_TALLY })] }],
};

// The course of a Debussy-shaped type: Cadrage ◆ Verdict de cadrage (the framing judged, the questions to answer before), Construction, then « À valider » as the result stage (the demo judged ◆ Validation, then the PR).

/** A course of three stages: the framing visited, the build with its verdict taken, the validation current with one awaited; and the shelves it is drawn with. */
export const courseStep = (state: string, status = "visited") => ({ state, label: state, status, visits: [], seconds: 0 });
export const COURSE_TAKEN = { decision: "framing", label: "Verdict de cadrage", status: "taken", option: "go", option_label: "Go", green: true, before: "build", opens: "build", pieces: [{ type: "framing", role: "judged" }, { type: "questions", role: "answer" }] };
export const COURSE_AWAITS = { decision: "validation", label: "Validation", status: "awaited", option: "", option_label: "", green: false, before: "landing", opens: "validation", pieces: [{ type: "demo", role: "judged" }] };
export const COURSE = [
  { stage: "framing", label: "Cadrage", status: "visited", seconds: 0, result: false, decisions: [], pieces: [], steps: [courseStep("framing")] },
  { stage: "build", label: "Construction", status: "visited", seconds: 0, result: false, decisions: [COURSE_TAKEN], pieces: [], steps: [courseStep("build")] },
  { stage: "validation", label: "À valider", status: "current", seconds: 0, result: true, decisions: [COURSE_AWAITS], pieces: [{ type: "pr", role: "entry" }], steps: [courseStep("validation", "current"), courseStep("landing", "never")] },
] as unknown as CardDetail["course"];
export const SHELVES = [FRAMING, QUESTIONS, DEMO, PR];

/** A walkthrough of two steps (deposit 21, version 1), anchored on `CHANGES`: the first on `core/tri.py` (its point of attention, one context), the second on `notes.md` and on `core/tri.py` again. */
export const WALKTHROUGH: CardShelf = {
  type: "walkthrough", label: "La visite", form: "file", description: "", cite: true, count: 1, awaited: false, open: 0, questions: 0, answered: 0,
  versions: [{ n: 1, conform: 0, adjust: 0, proofs: [], commit: "", commit_at: "", decision: null, deposits: [deposit(21, "walkthrough", "visite.md", { preamble: "Le **tri** devient stable, et les notes le disent.", commit: "abc1234def", steps: [
    { title: "Le tri devient stable", print: "p1", line: 3, why: "Le tri **garde** l'ordre.", attention: "Un `sorted` copie la liste.", anchors: [{ path: "core/tri.py", side: "new", line: 4, end: 5, legend: "" }], contexts: [{ lang: "python", path: "core/tri.py", line: 1, end: 2, body: "def f():\n    pass" }] },
    { title: "Les notes", print: "p2", line: 12, why: "On le dit.", attention: "", anchors: [{ path: "notes.md", side: "new", line: 1, end: 2, legend: "" }, { path: "core/tri.py", side: "new", line: 4, end: 5, legend: "" }], contexts: [] },
  ] })] }],
};
/** The diff of the card with the second anchor of the second step moved since the deposit. */
export const WALKTHROUGH_OUTDATED = [{ artifact: 21, step: 2, anchor: 1 }];
