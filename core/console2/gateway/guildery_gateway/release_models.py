"""Les modèles Pydantic de l'extension Guildery « releases » (core/console2/contract-guildery/releases.ts). Même règle que models.py :
mêmes noms (camelCase), mêmes optionnels, `dump()` retire les champs absents. Un écart avec le TypeScript est un bogue d'ici."""
from __future__ import annotations

from typing import Literal

from .models import View

GateId = Literal["scope", "grill", "build", "review", "straighten", "ci", "notes", "ship", "publish", "postmortem"]
RELEASE_GATES = ("scope", "grill", "build", "review", "straighten", "ci", "notes", "ship", "publish", "postmortem")
GateStatus = Literal["done", "active", "you", "bad", "locked"]
ReleaseType = Literal["patch", "minor", "major"]
ReleaseCommandKind = Literal["release-plan-order", "release-plan-add", "release-plan-budget", "release-direction", "release-new", "grill-answer", "grill-visual", "grill-message", "review-answer", "ship-merge", "pr-verdict", "ask-answer", "ask-brief", "mail-send", "switch-set", "line-set", "wake", "quota-reread", "gh-refresh", "budget-set", "pace-set", "pool-set", "services-restart"]
ReleaseFeature = Literal["scope-priorities", "scope-estimates", "budget", "publish", "incidents", "commands"]


class GateView(View):
    id: GateId
    status: GateStatus
    progress: float
    done: int
    total: int
    waiting: int | None = None
    reason: str | None = None


class BudgetView(View):
    usd: float
    days: int


class Counts(View):
    issues: int
    issuesClosed: int
    prs: int
    prsMerged: int


class ReleaseRowView(View):
    id: str
    kind: Literal["release", "auto", "deps"]
    status: Literal["planned", "running", "shipped"]
    version: str
    provisional: bool | None = None
    branch: str | None = None
    type: ReleaseType | None = None
    title: str
    direction: str | None = None
    openedAt: str | None = None
    shippedAt: str | None = None
    head: str | None = None
    budget: BudgetView | None = None
    spentUsd: float | None = None
    order: int
    pinned: bool
    counts: Counts
    gates: list[GateView]
    waiting: int


class ProductionStepView(View):
    """Une étape du train d'un contexte de production (`train` de contexts/<id>.json) : l'état que disent les cartes lues sur GitHub."""
    id: str
    label: str
    kind: Literal["work", "pr", "base", "promotion"]
    status: GateStatus
    progress: float
    done: int
    total: int
    waiting: int | None = None
    reason: str | None = None
    at: str | None = None
    manual: Literal[True] | None = None


class ProductionLineView(View):
    """Une ligne de la page Releases par contexte de production : son train, étape par étape."""
    id: str
    context: str
    label: str
    repo: str | None = None
    base: str | None = None
    steps: list[ProductionStepView]
    waiting: int


class ReleasesView(View):
    rev: str
    at: str
    base: str | None = None
    next: dict[str, str] | None = None
    releases: list[ReleaseRowView]
    unavailable: list[ReleaseFeature]
    commands: list[ReleaseCommandKind] | None = None
    production: list[ProductionLineView] | None = None   # une ligne par contexte de production déclaré (production.py) ; absent sans contexte


class TicketView(View):
    n: int
    title: str
    url: str | None = None
    state: Literal["open", "closed"]
    dept: str | None = None
    type: str | None = None
    priority: str | None = None
    pr: Literal["merged", "open", "none"] | None = None
    labels: list[str] | None = None


class ScopeSection(View):
    direction: str
    agreedAt: str | None = None
    agreed: list[int] | None = None
    added: list[int] | None = None
    recheck: list[int] | None = None
    tickets: list[TicketView]


class GrillOption(View):
    key: str
    label: str
    effect: str


class Recommendation(View):
    key: str
    text: str


class GrillAnswer(View):
    key: str
    at: str
    note: str | None = None


class GrillQuestionView(View):
    id: str
    round: int
    theme: str | None = None
    owner: str | None = None
    high: bool
    question: str
    context: str | None = None
    approach: str | None = None
    options: list[GrillOption]
    recommendation: Recommendation | None = None
    refs: list[int] | None = None
    answer: GrillAnswer | None = None
    thread: list[dict]   # {from, at, text} : `from` est un mot réservé, donc pas de modèle ; releases.py écrit la clé telle quelle
    settled: bool


class GrillSection(View):
    discussion: list[dict] | None = None   # {from, at, text, me} : la conversation grill-<version> (le fil libre)
    open: bool
    waived: bool | None = None
    reason: str | None = None
    unanswered: list[str]
    questions: list[GrillQuestionView]


class FindingAnswer(View):
    verdict: Literal["fix", "issue", "follow-up", "accept", "dig"]
    at: str
    note: str | None = None


class FindingView(View):
    id: str
    round: int
    dimension: str
    severity: Literal["blocker", "major", "minor"]
    title: str
    detail: str
    evidence: list[str]
    refs: list[int]
    proposal: str | None = None
    effort: str | None = None
    recommendation: str | None = None
    answer: FindingAnswer | None = None


class Dimension(View):
    id: str
    verdict: str
    summary: str


class Debt(View):
    added: list[str]
    removed: list[str]


class ReviewSection(View):
    verdict: str | None = None
    summary: str | None = None
    stale: bool
    preview: bool
    dimensions: list[Dimension]
    findings: list[FindingView]
    debt: Debt | None = None
    metrics: list[str] | None = None


class CheckView(View):
    id: str
    level: Literal["ok", "info", "warn", "bad"]
    label: str
    detail: str | None = None
    nums: list[int] | None = None


class PullView(View):
    n: int
    title: str
    url: str | None = None
    state: Literal["draft", "open", "merged", "closed"]
    additions: int | None = None
    deletions: int | None = None
    labels: list[str] | None = None
    issues: list[int] | None = None
    draft: bool | None = None
    stage: Literal["merged", "building", "review", "fixes", "mergeq", "proving", "ready"] | None = None   # pr_stage.py, la règle de la v1


class PullSessionView(View):
    id: str
    role: str
    status: str
    startedAt: str | None = None


class PullReviewView(View):
    verdict: str
    at: str | None = None
    url: str | None = None
    needsFixes: bool | None = None
    baseBlocked: bool | None = None
    baseWait: str | None = None


class PullVerdictView(View):
    kind: str
    at: str
    handled: bool


class PullDemoView(View):
    path: str
    kind: str


class WhyIssueView(View):
    n: int
    title: str
    reason: list[str]


class ReleasePullDetailView(View):
    """GET /api/release/{id}/pr/{n} : une PR de la release et ce que la v1 en montre au clic (prCard, renderDetail)."""
    rev: str
    at: str
    release: str
    pull: PullView
    reasonKey: str
    reasonArgs: dict
    ci: Literal["ok", "pending", "failing"] | None = None
    ciFailing: list[str] | None = None
    tldr: str | None = None
    size: str | None = None
    review: PullReviewView | None = None
    verdict: PullVerdictView | None = None
    sessions: list[PullSessionView]
    demos: list[PullDemoView] | None = None
    stackedOn: int | None = None
    whyIssues: list[WhyIssueView] | None = None
    unavailable: list[str]


class CiRunView(View):
    sha: str | None = None
    state: Literal["pass", "fail", "pending"]
    at: str | None = None
    label: str | None = None


class BuildSection(View):
    pulls: list[PullView]
    integrated: bool
    todo: list[int]


class StraightenSection(View):
    level: Literal["ok", "info", "warn", "bad"]
    checks: list[CheckView]


class CiSection(View):
    runs: list[CiRunView]
    requested: bool


class ShipSection(View):
    ready: bool
    head: str | None = None
    pr: int | None = None   # le numéro de la PR release -> main (celle que ship-merge fusionne)
    checks: list[CheckView]


class PostmortemSection(View):
    archivedAt: str | None = None
    written: bool


class Facts(View):
    costUsd: float
    sessions: int


class ReleaseDetailView(View):
    rev: str
    at: str
    row: ReleaseRowView
    scope: ScopeSection | None = None
    grill: GrillSection | None = None
    build: BuildSection | None = None
    review: ReviewSection | None = None
    straighten: StraightenSection | None = None
    ci: CiSection | None = None
    notes: list[CheckView] | None = None
    ship: ShipSection | None = None
    postmortem: PostmortemSection | None = None
    facts: Facts | None = None
    unavailable: list[ReleaseFeature]
