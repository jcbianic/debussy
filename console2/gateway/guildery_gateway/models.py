"""Les modèles Pydantic qui IMPLÉMENTENT le contrat de Debussy (référence : src/gateway/contract.ts et contract/*.ts, 791c1b0,
vendus en console2/contract/). Mêmes noms de champs que le TypeScript (camelCase), mêmes optionnels. Ils ne définissent rien :
un écart avec le TypeScript est un bogue d'ici. Sérialisation : `dump()` retire les champs absents (None), jamais les `null` voulus.
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

CONTRACT_VERSION = 1

# contract/settings.ts SETTINGS_FEATURES et contract/features.ts FUTURE_FEATURES (test_contract_drift les compare au vendu).
SETTINGS_FEATURES = ("settings-read", "settings-levers", "settings-write", "settings-assistant", "roles-models", "secrets", "extensions-registry")
FUTURE_FEATURES = (
    "sessions", "conversations", "host", "contexts", "agents-switch", "themes", "production-board", "instance-version",
    "card-usage", "card-diff", "card-runs", "card-metrics", "card-questions", "card-comments", "card-thread", "card-pistes", "card-visual", "card-postmortem",
    "card-proto",
    "card-deliverables",
    "card-exchanges",
    "consumption",
    *SETTINGS_FEATURES,
)


class View(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    def dump(self) -> dict:
        return self.model_dump(mode="json", exclude_none=True, by_alias=True)


# ── contract/card.ts ──
class StepView(View):
    id: str
    label: str
    waitCause: str | None = None


class FramingView(View):
    version: int
    status: Literal["awaiting-verdict", "validated", "adjusting", "rejected"]
    fields: dict[str, str]
    note: str | None = None


class PrView(View):
    n: int
    state: Literal["draft", "open", "merged", "closed"]
    checks: Literal["pass", "fail", "pending"]


class StoppedView(View):
    reason: str
    at: str


class PoolWaitView(View):
    running: int
    max: int


class BlockedView(View):
    kind: Literal["delivery", "framing"]
    reason: str
    at: str
    pool: PoolWaitView | None = None   # écart local n° 16 : la carte attend une place, le pool d'auto-amélioration est plein (running/max)


class ScopeWaitView(View):
    session: str
    since: str
    text: str


class LandingView(View):
    phase: Literal["queued", "running"]
    since: str


class OrchestratedView(View):
    """Écart local n° 10 (contract/LOCAL-PATCHES.md) : une carte dont le journal est en mode orchestrated ; `phase` : la dernière du journal ; `why`, `who` :
    ce que le moteur dit de son état ; `awaiting` : le Director est attendu (question, cadrage à trancher) ; `validating` : une demande de validation est ouverte ;
    `agents` : les sous-agents actifs du run `card-<id>` en cours (absent sinon), lus au recalcul du snapshot ; `held` : le Go attend l'extinction du Mode
    présence (écart local n° 17) : la carte attend exprès, `why` en dit la raison, elle n'est ni calée ni à relancer."""
    phase: str | None = None
    why: str
    who: str
    awaiting: Literal[True] | None = None
    validating: Literal[True] | None = None
    agents: int | None = None
    held: Literal[True] | None = None


class WaitingDirectorView(View):
    """Écart local n° 16 (contract/LOCAL-PATCHES.md, SUP-5) : une carte orchestrée qui attend le Director, du même scan que le superviseur.
    `since` : quand l'item le plus ancien s'est ouvert ; `item` : `verdict` (le cadrage) ou l'id de la question ; `gesture` : ce qu'il a à faire ;
    `cta` : la phrase qui le dit ; `overdue` : attendue depuis SUP_WAIT_MIN alors qu'il était présent (l'âge se calcule côté console, de `since`)."""
    since: str
    item: str
    gesture: Literal["answer", "go", "validate"]
    cta: str
    overdue: Literal[True] | None = None


class CardTotalView(View):
    """Écart local n° 19 (contract/LOCAL-PATCHES.md) : le temps et le coût cumulés d'une carte, du dépôt de l'idée à sa livraison (`until`, absent tant qu'elle n'est pas livrée) ;
    `costUsd` : la somme des coûts connus de ses runs, absent sans coût connu (jamais 0)."""
    since: str
    until: str | None = None
    costUsd: float | None = None


class CardView(View):
    context: str
    task: str
    step: str
    since: str
    title: str | None = None
    description: str | None = None
    framing: FramingView | None = None
    theme: str | None = None
    session: str | None = None
    where: Literal["local", "cloud"] | None = None
    pr: PrView | None = None
    deliveryMs: int | None = None
    unpublished: Literal[True] | None = None
    publishPr: dict[str, str] | None = None
    awaitingMerge: Literal[True] | None = None
    rev: str | None = None
    stopped: StoppedView | None = None
    blocked: BlockedView | None = None
    landing: LandingView | None = None   # écart local n° 3 (contract/LOCAL-PATCHES.md) : bin/land en file ou en cours pour cette carte
    scopeWait: ScopeWaitView | None = None   # écart local n° 7 (contract/LOCAL-PATCHES.md) : le périmètre que le builder d'une carte de contexte a écrit et qui attend le verdict
    orchestrated: OrchestratedView | None = None   # écart local n° 10 (contract/LOCAL-PATCHES.md) : une carte orchestrée (mode, phase, raison)
    waitingDirector: WaitingDirectorView | None = None   # écart local n° 16 (contract/LOCAL-PATCHES.md) : elle attend le Director (SUP-5)
    total: CardTotalView | None = None   # écart local n° 19 (contract/LOCAL-PATCHES.md) : son temps et son coût cumulés
    # testQueue : aucune source dans Guildery, jamais produit.


# ── contract/instance.ts (ce qui est servi) ──
class ContextAgentsView(View):
    state: Literal["active", "suspended"]
    since: str | None = None
    reason: str | None = None


class AgentsView(ContextAgentsView):
    contexts: dict[str, ContextAgentsView] | None = None


class VersionView(View):
    running: str
    latest: str | None = None
    behind: bool | Literal["unknown"]


class ContextReadView(View):
    """La lecture GitHub d'un contexte de production (MAPPING.md § 25) : `at` = la dernière réussie (l'âge des cartes servies),
    `failedAt` et `reason` = le dernier échec quand la lecture n'est pas `ok`."""
    state: Literal["pending", "ok", "stale", "failed"]
    at: str | None = None
    failedAt: str | None = None
    reason: str | None = None


class BoardWhereView(View):
    """Le mode d'exécution d'un board (proposition 2026-11-04-d16) : `local` ou `cloud` seulement, ou `both` ; `default`, où part un Go."""
    mode: Literal["local", "cloud", "both"]
    default: Literal["local", "cloud"]


# Extensions Guildery (hors contrat vendu) : les fichiers qui définissent un board, en lecture seule (GET /api/board/{kind}/files et /file, board_files.py).
class BoardFileEntryView(View):
    path: str
    label: str
    format: Literal["json", "yaml", "md", "text"]
    bytes: int


class BoardFilesView(View):
    """La liste des fichiers du catalogue d'un board qui existent dans le home (le board « self » seul pour l'instant)."""
    kind: str
    files: list[BoardFileEntryView]


class BoardFileView(View):
    """Le contenu brut d'un de ces fichiers : `text`, tel quel (jamais interprété), `bytes` sa taille."""
    kind: str
    path: str
    format: Literal["json", "yaml", "md", "text"]
    bytes: int
    text: str


class BoardFlowColumnView(View):
    id: str
    label: str
    steps: list[str]


class BoardFlowEnterView(View):
    """Ce qui fait entrer une carte dans l'étape : `from` est une étape, ou « start » (la carte naît là)."""
    from_: str = Field(alias="from")   # `from` est un mot réservé de Python
    when: str


class BoardFlowExitView(View):
    to: str
    when: str
    verdict: str | None = None   # le verdict du Director qui emmène la carte (go, reframe, close) ; absent : c'est le moteur


class BoardFlowStepView(View):
    id: str
    label: str
    column: str
    optional: bool
    enters: list[BoardFlowEnterView]
    exits: list[BoardFlowExitView]


class BoardFlowView(View):
    """Le board décrit par operating/board-self.yaml (extension Guildery, hors du contrat vendu) : ses colonnes et ses étapes, pour que la console les dessine."""
    kind: str
    mode: Literal["orchestrated"]
    columns: list[BoardFlowColumnView]
    steps: list[BoardFlowStepView]


class Context(View):
    id: str
    label: str
    steps: list[StepView] | None = None      # un contexte de production : les étapes de son workflow (les colonnes de son board)
    read: ContextReadView | None = None      # un contexte de production avec dépôt : l'état de sa lecture GitHub
    where: BoardWhereView | None = None      # le board a un mode d'exécution (ProposalFlow.modes) : « self » seul pour l'instant
    cards: Literal["classic", "orchestrated"] | None = None   # comment naissent ses nouvelles cartes (ProposalFlow.modes, card_mode) : « self » seul
    focus: bool | None = None                # Mode présence (card_focus) : les Go des cartes orchestrées sont en réserve : « self » seul
    held: int | None = None                  # allumé : le nombre de Go en réserve (journaux dont la dernière ligne est le Go), une estimation


class Versions(View):
    core: VersionView | None = None
    console: VersionView | None = None
    instance: VersionView | None = None


class BrandView(View):
    """La marque de l'instance : INSTANCE_NAME de la v1 et l'URL de son icône (/api/brand/icon, sinon /debussy.svg de la console)."""
    name: str
    icon: str


# ── contract/instance.ts : QuotaView (cache de la v1 + compte local de Claude Code, quota.py) ──
class QuotaWindowView(View):
    percent: float
    resetsAt: str | None = None


class QuotaAccountView(View):
    known: bool
    loggedIn: bool | None = None
    email: str | None = None
    organization: str | None = None
    subscription: str | None = None
    reason: str | None = None


class QuotaLimitView(View):
    message: str
    resetsAt: str | None = None


class QuotaView(View):
    account: QuotaAccountView
    fiveHour: QuotaWindowView | None = None
    sevenDay: QuotaWindowView | None = None
    probedAt: str | None = None
    error: str | None = None
    limit: QuotaLimitView | None = None
    # mismatch : la v1 n'a pas de « compte attendu », jamais produit.


# ── contract/instance.ts : StatsView (stats.py) ──
class StatsDelivered(View):
    count: int
    meanMs: int | None
    medianMs: int | None


class StatsView(View):
    windowDays: int
    delivered: StatsDelivered
    targetDeliveryMs: int
    rejected: int
    reverted: int
    unpublished: int | None = None
    waitingMs: dict[str, int]

    def dump(self) -> dict:
        d = super().dump()   # le contrat veut `null` (pas l'absence) pour une moyenne ou une médiane sans livraison mesurée
        d["delivered"] = self.delivered.model_dump(mode="json")
        return d


class Snapshot(View):
    v: Literal[1] = CONTRACT_VERSION
    rev: int
    at: str
    contexts: list[Context]
    steps: list[StepView]
    cards: list[CardView]
    versions: Versions
    incidents: list[dict]
    capabilities: list[str]
    unavailable: list[str]
    features: list[str] | None = None
    agents: AgentsView | None = None
    sessionsRunning: int | None = None
    sessionsWhere: dict[str, int] | None = None
    quota: QuotaView | None = None
    stats: StatsView | None = None
    brand: BrandView | None = None
    # settings, settingsState : jamais produits ici (voir MAPPING.md § 5).

    def dump(self) -> dict:
        d = super().dump()
        if self.stats is not None:
            d["stats"] = self.stats.dump()
        return d


# ── contract/host.ts ──
class HostCpu(View):
    percent: float
    load: tuple[float, float, float]


class HostMem(View):
    usedGb: float
    totalGb: float
    swapGb: float | None = None


class HostSessions(View):
    running: int
    shared: int
    reserved: int
    max: int
    cloud: dict[str, int] | None = None


class HostView(View):
    at: str
    name: str
    os: str
    cores: int
    cpu: HostCpu
    mem: HostMem
    diskFreeGb: float | None = None
    sessions: HostSessions
    # sensors / sensorsStatus : les capteurs Apple Silicon (macmon) n'existent pas ici, rien d'inventé.


# ── contract/consumption.ts : UsageView (l'usage d'une session, bin/guildery _finish l'écrit dans son enregistrement) ──
class ModelUsageView(View):
    costUsd: float
    in_: int = Field(alias="in")
    out: int


class UsageView(View):
    in_: int = Field(alias="in")
    out: int
    cacheRead: int
    cacheWrite: int
    costUsd: float
    turns: int | None = None
    models: dict[str, ModelUsageView] | None = None


# ── contract/sessions.ts ──
class SessionView(View):
    id: str
    task: str
    role: Literal["cadrage", "build", "review", "lecture", "analyse", "autre"]
    profile: str
    state: Literal["running", "done", "failed"]
    where: Literal["local", "cloud"]
    startedAt: str
    finishedAt: str | None = None
    durationMs: int | None = None
    stepAtStart: str | None = None
    error: str | None = None
    model: str | None = None
    context: str | None = None
    # usage : `.usage` de l'enregistrement, absent pour une session finie avant que bin/guildery ne l'écrive (coût seul, dans les événements).
    usage: UsageView | None = None
    # exitCode, adopted, queuedMs : non journalisés par la v1.


class SessionEventView(View):
    at: str
    kind: Literal["started", "adopted", "finished", "usage", "error"]
    text: str


class SessionDetailView(SessionView):
    events: list[SessionEventView]
    # slot, url, claudeSessionId : aucune source.


# ── contract/sessions.ts, écart local n° 2 (LOCAL-PATCHES.md) : le fil d'une session, en lecture (sessions.thread_view) ──
class SessionStepView(View):
    at: str | None = None   # l'instant de la ligne du transcript ; absent quand elle n'en porte pas (jamais inventé)
    kind: Literal["prompt", "say", "tool", "result", "error"]
    text: str


class SessionThreadView(View):
    live: bool
    steps: list[SessionStepView]



# ── contract/consumption.ts : ConsumptionRow (consumption.py) ──
class ConsumptionRow(View):
    day: str
    arrivedAt: str
    context: str
    task: str
    activity: Literal["cadrage", "production", "review", "discussion", "moteur", "orchestration", "inconnu"]
    model: str
    place: Literal["local", "cloud", "inconnu"]
    durationMs: int
    outcome: Literal["ok", "failed", "stopped"]
    cause: str | None = None
    costUsd: float | None = None
    turns: int | None = None
    # queuedMs, quota : la v1 ne les journalise pas par session, jamais produits.


# ── contract/detail.ts (ce que la v1 sait réellement dire d'une carte) ──
class StepPassView(View):
    enteredAt: str
    leftAt: str | None = None


class CardStepView(View):
    id: str
    label: str
    status: Literal["done", "now", "planned"]
    passes: list[StepPassView]
    ms: int
    humanWaitMs: int
    waitCause: str | None = None
    usage: UsageView | None = None


class CardJournalEntryView(View):
    id: str
    at: str
    kind: Literal["framing", "verdict", "build", "review", "landing", "session", "incident", "lesson", "error", "interaction", "other"]
    who: str
    text: str
    step: str | None = None
    ref: str | None = None


class SessionNodeView(View):
    id: str
    kind: Literal["orchestration", "session", "planned"]
    label: str
    state: Literal["running", "done", "failed", "planned"]
    profile: str | None = None
    sessionId: str | None = None
    step: str | None = None
    startedAt: str | None = None
    finishedAt: str | None = None
    durationMs: int | None = None
    error: str | None = None
    usage: UsageView | None = None


class CardSessionsView(View):
    nodes: list[SessionNodeView]
    edges: list[dict]


class CardUsageView(View):
    total: UsageView
    bySession: dict[str, UsageView]


class BuildIterationView(View):
    iteration: int
    startedAt: str
    branch: str | None = None
    cause: str | None = None
    # tests, testState, review : la v1 ne les journalise pas par itération.


class LandingAttemptView(View):
    at: str
    outcome: Literal["succeeded", "refused", "reverted"]
    branch: str | None = None
    reason: str | None = None
    tests: int | None = None
    before: int | None = None
    after: int | None = None
    from_: str | None = Field(None, alias="from")   # `from` est un mot réservé de Python
    to: str | None = None
    revert: str | None = None


class StoppedDetailView(View):
    at: str
    reason: str


class DeliveryDetailView(View):
    goAt: str | None = None
    iterations: list[BuildIterationView]
    landings: list[LandingAttemptView]
    stopped: StoppedDetailView | None = None


class DiffLineView(View):
    t: Literal["ctx", "add", "del"]
    text: str


class DiffHunkView(View):
    header: str
    lines: list[DiffLineView]


class DiffFileView(View):
    path: str
    status: Literal["modified", "added", "deleted", "renamed"]
    added: int
    removed: int
    hunks: list[DiffHunkView]


class DiffView(View):
    source: Literal["branch", "landed"]
    ref: str
    files: list[DiffFileView]
    truncated: Literal[True] | None = None


class DiffCommentView(View):
    """contract/interactions.ts DiffCommentView : un retour envoyé sur le diff (diffs.comments_of)."""
    id: str
    file: str
    hunk: int
    line: int
    text: str
    at: str
    status: Literal["sent", "considered"]
    consumedIteration: int | None = None


class QuestionOptionView(View):
    """contract/interactions.ts QuestionOptionView : une option du cadrage (`origin` : jamais, la v1 n'a pas de tour de discussion)."""
    id: str
    label: str
    hint: str | None = None


class QuestionRecommendationView(View):
    optionId: str
    why: str


class QuestionAnswerView(View):
    optionId: str | None = None
    text: str | None = None
    at: str


class CardQuestionView(View):
    """contract/interactions.ts CardQuestionView : une question du cadrage (detail.questions_of). `turns` : pas servi (`clarify` ne l'est pas)."""
    id: str
    text: str
    context: str | None = None
    options: list[QuestionOptionView]
    recommendation: QuestionRecommendationView
    status: Literal["open", "answered"]
    answer: QuestionAnswerView | None = None
    asAtVersion: int


class ThreadEntryView(View):
    id: str
    at: str
    from_: Literal["humain", "agent", "moteur"] = Field(alias="from")
    kind: Literal["message", "comment", "answer", "turn", "piste", "verdict", "system"]
    text: str
    # consumedIteration : la v1 n'a pas d'itération de build qui « lit » un message.


class MetricView(View):
    id: str
    label: str
    value: float
    direction: Literal["lower", "higher"]
    state: Literal["ok", "warn", "bad"]
    unit: str | None = None
    reference: float | None = None
    note: str | None = None


class PostmortemView(View):
    status: Literal["à écrire", "écrit"]
    expected: str | None = None
    deliveryMs: int | None = None
    costUsd: float | None = None
    # targetDeliveryMs : Guildery n'a pas de cible de délai. outcome, observed, wentWell, toImprove, followups, recordedAt : écrits par un humain, nulle part ici.


class ProofVariantView(View):
    device: Literal["mobile", "desktop"]
    lang: Literal["fr", "en"]
    theme: Literal["light", "dark"]
    beforeUrl: str | None = None
    afterUrl: str


class ProofKeyView(View):
    id: str
    name: str
    expected: str
    commit: str
    capturedAt: str
    stale: bool | None = None
    devices: list[Literal["mobile", "desktop"]]
    langs: list[Literal["fr", "en"]]
    themes: list[Literal["light", "dark"]]
    variants: list[ProofVariantView]
    comments: list[dict] = []   # Guildery n'a pas de commentaires sur une capture


class VisualView(View):
    head: str | None = None
    keys: list[ProofKeyView]


class ProtoScreenView(View):
    """Un écran du prototype d'une carte (`card-proto`, LOCAL-PATCHES.md n° 4) : bridge/review/improve-<id>-proto-<écran>.<ext>, sa légende le .txt du même nom."""
    id: str
    name: str
    url: str
    caption: str | None = None
    capturedAt: str


class ProtoView(View):
    screens: list[ProtoScreenView]


class DeliverableView(View):
    """Un livrable d'une carte (`card-deliverables`, LOCAL-PATCHES.md n° 5) : un fichier que sa session a déposé (bridge/review/improve-<id>-*,
    ni une paire avant/après, ni le prototype, ni une légende), sa note de preuve (improve-<id>.md) ou le rapport de l'étude. Lecture seule."""
    id: str
    name: str
    kind: Literal["image", "video", "text"]
    source: Literal["session", "note", "report"]
    url: str
    at: str


class DeliverablesView(View):
    files: list[DeliverableView]


class ExchangeOptionView(View):
    id: str
    label: str


class ExchangeAnswerView(View):
    """Ce que le Director a répondu (une ligne `answer` du journal) : un verdict, une option d'une question, un texte."""
    verdict: Literal["go", "later", "reframe", "close", "validate", "refuse"] | None = None
    question: str | None = None
    optionId: str | None = None
    text: str | None = None
    at: str


class ExchangeAskView(View):
    id: str
    text: str
    context: str | None = None
    options: list[ExchangeOptionView]
    recommendation: QuestionRecommendationView | None = None
    validate_: bool = Field(False, alias="validate")   # `validate` masquerait BaseModel.validate
    status: Literal["open", "answered"]
    answer: ExchangeAnswerView | None = None
    topic: Literal["conception"] | None = None   # LOCAL-PATCHES.md n° 12 : la phase Conception, séparée d'Échanges


class ExchangeProofView(View):
    name: str
    url: str
    kind: Literal["image", "video", "text"]
    note: bool
    caption: str | None = None
    topic: Literal["conception"] | None = None   # n° 12 : un écran de proto (improve-<id>-proto-*)


class ExchangeView(View):
    """Une ligne du journal de la carte (memory/log/cards/<id>.jsonl), dans l'ordre du fichier. `id` : `<at>:<rang>`."""
    id: str
    at: str
    kind: Literal["armed", "say", "frame", "ask", "answer", "phase", "proof", "build", "ready", "blocked", "note"]
    from_: Literal["orchestrator", "director", "engine", "taskmaster"] = Field(alias="from")   # `from` est un mot réservé de Python
    say: Literal["update", "plan", "cadrage"] | None = None
    text: str | None = None
    title: str | None = None
    asks: list[ExchangeAskView] | None = None
    ask: ExchangeAskView | None = None
    answer: ExchangeAnswerView | None = None
    label: str | None = None
    proof: ExchangeProofView | None = None
    topic: Literal["flag", "diagnosis", "act", "escalated"] | None = None   # n° 9, SUP-6 : la note d'un superviseur (`kind: note`)
    by: str | None = None                                                   # qui la signe (`boardmaster`, `tm-<…>`)


class ExchangesView(View):
    """Le fil d'une carte orchestrée (`card-exchanges`, LOCAL-PATCHES.md n° 9) : le journal lu, jamais écrit ici."""
    phase: str | None = None
    awaiting: bool
    validating: bool
    ready: bool
    blocked: str | None = None
    openQuestions: list[str]
    entries: list[ExchangeView]


# ── DAG de session d'une carte orchestrée (MAPPING.md § 29, contract-guildery/orchestrated.ts) ──
DagLane = Literal["director", "orchestrator", "po", "architect", "planner", "implementer", "reviewer", "prover", "land", "other"]


class DagRunView(View):
    n: int
    session: str
    startedAt: str
    endedAt: str | None = None
    state: Literal["running", "done", "failed"]
    costUsd: float | None = None


class DagToolView(View):
    name: str
    n: int


class DagTokensView(View):
    in_: int = Field(alias="in")   # `in` est un mot réservé de Python
    out: int
    cacheRead: int
    cacheWrite: int


class DagNodeView(View):
    id: str
    lane: DagLane
    kind: Literal["director", "orchestrator", "agent", "land", "land-refused"]
    label: str
    caption: str | None = None
    at: str
    endedAt: str | None = None
    run: int | None = None
    digest: Literal[True] | None = None
    step: str | None = None
    phase: str | None = None
    title: str
    brief: str | None = None
    returned: str | None = None
    artifacts: list[str] | None = None       # un nœud d'agent : les chemins écrits (Write/Edit/MultiEdit/NotebookEdit), tels qu'écrits, 50 au plus
    artifactsPartial: Literal[True] | None = None   # fichier du sous-agent lu en partie (tête et queue) : la liste peut être incomplète
    kept: str | None = None
    note: str | None = None
    command: str | None = None
    model: str | None = None
    tools: list[DagToolView] | None = None
    calls: int | None = None
    transcript: str | None = None
    waitFrom: str | None = None
    running: Literal[True] | None = None
    agentId: str | None = None
    costUsd: float | None = None             # estimation au barème MODEL_PRICES, déjà comprise dans stats.costUsd : jamais à ajouter
    tokens: DagTokensView | None = None
    costApprox: Literal[True] | None = None  # le fichier du sous-agent n'est lu qu'en partie : le coût est un minimum


class DagEdgeView(View):
    from_: str = Field(alias="from")   # `from` est un mot réservé de Python
    to: str
    kind: Literal["dispatch", "return", "human", "flow"]


class DagStatsView(View):
    durationMs: int
    agents: int
    agentMs: int
    waitMs: int
    runs: int
    tools: int
    costUsd: float | None = None


class CardDagView(View):
    task: str
    at: str
    live: bool
    partial: Literal[True] | None = None
    runs: list[DagRunView]
    nodes: list[DagNodeView]
    edges: list[DagEdgeView]
    stats: DagStatsView


# ── La chronologie d'une carte orchestrée (`CardDetailView.timeline`, LOCAL-PATCHES.md n° 18) : guildery.domain.card_time.Timeline, durées en secondes, instants ISO UTC ──
TimelineSignalKind = Literal["refused", "held", "resume", "long_wait", "free_text"]


class TimelineSignalView(View):
    """Un signal de friction : un atterrissage refusé ou retenu, une reprise de session, un « pool plein », une attente du Director de plus de 20 min, un message libre."""
    kind: TimelineSignalKind
    at: str
    label: str
    seconds: float | None = None   # sa durée, quand il en a une (une attente, un pool plein)


class TimelineWaitView(View):
    start: str
    end: str
    kind: Literal["frame", "ask"]
    seconds: float
    open: bool = False             # sans réponse à la fin de la carte


class TimelineAgentView(View):
    type: str                      # po, architect, planner, implementer, reviewer, prover… (sans `card-`)
    label: str
    start: str | None = None
    end: str | None = None
    durationSec: float | None = None
    costUsd: float | None = None   # déjà compris dans celui des runs : jamais à ajouter
    id: str = ""
    source: Literal["journal", "dag"]


class TimelineAttemptView(View):
    """Un essai d'atterrissage (un événement land.* d'improve-<id>)."""
    at: str
    outcome: Literal["ok", "refused", "held"]
    reason: str
    code: int                      # le code de sortie de bin/land (0 : atterri, ou raison inconnue)
    detail: str
    testsSec: float | None = None  # le temps de son bin/test, quand l'événement le dit


class TimelineCheckView(View):
    at: str
    label: str
    ok: bool | None = None
    durationSec: float | None = None


class TimelineRunView(View):
    n: int
    id: str
    start: str
    end: str | None = None
    durationSec: float | None = None
    costUsd: float | None = None   # le sien : l'enregistrement d'une reprise porte le coût cumulé de la session, la différence est ici
    status: str
    session: str


class TimelinePhaseView(View):
    """Une phase : cadrage, conception, plan, implémentation, revue, preuves, validation, atterrissage, ou « autre » (`raw` : les libellés écrits). Les phases se suivent sans trou."""
    label: str
    start: str
    end: str
    open: bool                     # la dernière phase d'une carte sans land.ok
    durationSec: float
    workSec: float
    waitSec: float                 # l'attente du Director
    systemSec: float               # le reste : pool, files, verrou, carte bloquée
    costUsd: float | None = None
    raw: list[str]
    actors: list[str]              # orchestrator, director, les types d'agent, land
    agents: list[TimelineAgentView]
    lands: list[TimelineAttemptView]
    checks: list[TimelineCheckView]
    waits: list[TimelineWaitView]
    signals: list[TimelineSignalView]


class TimelineFrictionView(View):
    kind: TimelineSignalKind
    count: int


class TimelineView(View):
    start: str
    end: str
    live: bool                     # sans land.ok : en cours, ou à l'attente du Director (l'instant de fin est alors `at` de la fiche)
    totalSec: float
    workSec: float
    waitSec: float
    systemSec: float
    costUsd: float | None = None
    heldSec: float                 # le temps perdu à un pool plein
    friction: list[TimelineFrictionView]   # un compte par genre de signal, dans l'ordre de `TimelineSignalKind`
    frictionCount: int             # tous les signaux sauf les reprises
    phases: list[TimelinePhaseView]
    signals: list[TimelineSignalView]
    runs: list[TimelineRunView]


class CardDetailView(View):
    task: str
    rev: str
    at: str | None = None
    description: str | None = None
    deliveryMs: int | None = None
    steps: list[CardStepView] | None = None
    journal: list[CardJournalEntryView] | None = None
    sessions: CardSessionsView | None = None
    delivery: DeliveryDetailView | None = None
    diff: DiffView | None = None
    comments: list[DiffCommentView] | None = None
    metrics: list[MetricView] | None = None
    visual: VisualView | None = None
    proto: ProtoView | None = None
    deliverables: DeliverablesView | None = None
    exchanges: ExchangesView | None = None
    timeline: TimelineView | None = None
    postmortem: PostmortemView | None = None
    thread: list[ThreadEntryView] | None = None
    questions: list[CardQuestionView] | None = None
    usage: CardUsageView | None = None


# ── contract/settings.ts (settings-read : GET /api/settings/schema et /api/settings, settings.py) ──
SettingLayer = Literal["core", "instance", "host", "lever", "env"]


class SettingKeyView(View):
    key: str
    type: Literal["string", "int", "number", "bool", "duration", "enum", "command", "list", "table"]
    enum: list[str] | None = None
    min: float | None = None
    max: float | None = None
    default: Any = None
    label: str
    doc: str
    docLong: str | None = None
    effect: Literal["immediate", "next-sessions", "reload", "restart"]
    layers: list[Literal["instance", "host", "lever"]]
    risk: Literal["low", "medium", "high"]
    protected: Literal[True] | None = None
    secret: Literal[True] | None = None
    produced: bool
    group: str
    scope: Literal["context"] | None = None


class SettingsSchemaView(View):
    schema_: int = Field(alias="schema")   # `schema` masquerait BaseModel.schema
    keys: list[SettingKeyView]


class ShadowedValueView(View):
    layer: SettingLayer
    value: Any
    source: str


class SettingLeverView(View):
    until: str | None = None
    by: Literal["human"]
    at: str
    reason: str | None = None


class SettingValueView(View):
    key: str
    value: Any = None   # absente pour un secret
    layer: SettingLayer
    source: str
    shadowed: list[ShadowedValueView] | None = None
    drift: Literal["lever-differs", "env-override", "not-pulled"] | None = None
    lever: SettingLeverView | None = None
    editable: bool
    why: Literal["env", "unavailable", "protected-locked", "no-manifest"] | None = None


class EffectiveSettingsView(View):
    rev: str | None = None
    head: str | None = None
    manifest: Literal["toml", "legacy"]
    values: list[SettingValueView]
    orphans: list[str]
    envOverrides: list[str]
    obsoleteEnv: list[str]


# ── contract-guildery/supervision.ts (SUP-12, extension Guildery) : GET /api/supervision, des instants seulement ──
class SupervisionEpisodeView(View):
    id: str
    cause: str
    since: str | None = None
    step: str
    detail: str | None = None


class SupervisionNoteView(View):
    at: str
    topic: str                      # flag | diagnosis | act | escalated
    by: str                         # l'instance qui l'a signée
    text: str


class SupervisionSlotView(View):
    card: str
    assignedAt: str
    endedAt: str | None = None
    outcome: Literal["landed", "close", "reassigned"] | None = None
    cardClass: str | None = None    # la classe de la carte (runtime/supervision/cards/<id>.json), slot vivant seulement
    classSince: str | None = None
    episodes: list[SupervisionEpisodeView]
    lastNote: SupervisionNoteView | None = None   # la dernière note d'un task-master au journal de la carte (SUP-16)


class SupervisionWakeView(View):
    run: str
    at: str | None = None
    reason: str
    status: str                     # running | done | failed | stopped | lost | unknown
    wakesToday: int


class SupervisionMemoView(View):
    text: str
    at: str


class SupervisionMessageView(View):
    at: str
    from_: str = Field(alias="from")
    text: str
    state: Literal["pending", "read", "reply"]


class SupervisionInstanceView(View):
    id: str
    board: str
    createdAt: str
    retiredAt: str | None = None
    failures: int
    lastFailureAt: str | None = None
    down: bool                      # vivante et 2 réveils ratés de suite (taskmaster_wake.FAILURES)
    slots: list[SupervisionSlotView]
    wake: SupervisionWakeView | None = None
    memo: SupervisionMemoView | None = None
    threads: list[SupervisionMessageView]


class SupervisionCostView(View):
    family: str                     # tm-<board> | boardmaster
    spentUsd: float
    capUsd: float


class BoardMasterReportView(View):
    text: str
    at: str | None = None


class SupervisionToldView(View):
    at: str
    text: str


class BoardMasterView(View):
    state: Literal["absent", "off", "idle", "running", "down"]   # absent : operating/prompts/boardmaster.md manque ; off : SUP_BM=off
    mode: Literal["off", "dry", "on"]   # SUP_BM
    failures: int
    report: BoardMasterReportView | None = None
    tellDirector: list[SupervisionToldView]
    memo: SupervisionMemoView | None = None
    threads: list[SupervisionMessageView]


class SupervisionAsideView(View):
    at: str
    by: str
    card: str
    q: str
    a: str
    costUsd: float | None = None


class SupervisionView(View):
    at: str                         # l'instant de la lecture : la console en tire les âges
    mode: Literal["off", "dry", "on"]
    paused: Literal["NO_IMPROVE", "PAUSE"] | None = None
    down: list[str]
    costs: list[SupervisionCostView]
    instances: list[SupervisionInstanceView]
    boardMaster: BoardMasterView
    asides: list[SupervisionAsideView]
    custodyFaults: list[str] = []   # les fichiers de la garde illisibles, mis de côté jusqu'à leur réparation


# ── GET /api/incidents (SUP-12) : de simples entrées, listées et agrégées (guildery.domain.incidents) ──
# ── GET /api/supervision/instances/{id} (SUP-16) : le détail d'un superviseur, pour l'onglet Actions de sa fiche sur le board ──
class SupervisorActionView(View):
    at: str
    verb: str
    card: str | None = None
    run: str | None = None
    episode: str | None = None
    costUsd: float | None = None
    result: str                     # ok … | pending | failed: … | refused: <pourquoi>


class SupervisorWakeRecordView(View):
    run: str
    startedAt: str | None = None
    endedAt: str | None = None
    status: str
    costUsd: float | None = None
    reason: str                     # "" : inconnue


class SupervisorNoteLineView(View):
    at: str
    card: str
    topic: str
    text: str


class SupervisorAsideLineView(View):
    at: str
    card: str
    q: str
    a: str
    tier: str | None = None
    costUsd: float | None = None


class SupervisorSpendView(View):
    wakesUsd: float
    asidesUsd: float


class SupervisorDetailView(View):
    id: str
    at: str
    actions: list[SupervisorActionView]
    wakes: list[SupervisorWakeRecordView]
    notes: list[SupervisorNoteLineView]
    asides: list[SupervisorAsideLineView]
    spentToday: SupervisorSpendView
    postmortem: dict | None = None  # SUP-17 le remplira


class IncidentRemedyView(View):
    at: str | None = None
    by: str
    act: str
    run: str | None = None


class IncidentView(View):
    at: str | None = None           # écrit à la fermeture de l'épisode
    kind: Literal["incident.card", "incident.board", "incident.core"]
    cause: str
    v: int
    episode: str | None = None
    board: str | None = None
    card: str | None = None
    step: str | None = None
    detail: str | None = None
    since: str | None = None
    until: str | None = None
    durationS: float | None = None
    detectedBy: str | None = None
    remedies: list[IncidentRemedyView]
    outcome: Literal["moved", "cleared", "director-acted", "closed", "superseded"] | None = None


class IncidentCardCountView(View):
    card: str
    n: int


class IncidentBucketView(View):
    key: str                        # la cause, ou l'étape ("" : sans étape)
    n: int
    p50S: float | None = None
    p90S: float | None = None
    remediedPct: int
    outcomes: dict[str, int]        # issue (ou "none") -> nombre
    topCards: list[IncidentCardCountView]


class IncidentsView(View):
    days: int
    n: int                          # tous ceux qui passent les filtres (la liste en garde 200 au plus)
    truncated: bool | None = None
    list: list[IncidentView]
    byCause: list[IncidentBucketView]
    byStep: list[IncidentBucketView]
