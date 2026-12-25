"""plan: the Plan brick, what the Director means to do before a card is born (ADR 0110): the ideas taken in and sorted, then, slice by
slice, the issues, the features, the dependencies and the releases. It names no Session; it makes a card only by arming a ready intake, through Card's creation, and moves none. Its state is the ledger's `plan_*` tables, written by its store alone.

Its interface is this package, and nothing else may be imported from outside the brick (the CLI, the gateway, `debussy.build`,
another brick, an extension):

    from debussy.plan import PlanChange, Cut, NewIdea, Plan
    plans.read(Cut(columns="horizon", rows="none", scope="all"))   # PlanView: the columns, a tile each, and the intakes still raw (the ledger alone)
    plans.create(NewIdea(title="Un tri", brief=""), caller)        # IntakeView: raw, no card
    plans.set("intake:3", PlanChange.triaged("ready", board="self", type="feature", brief="…"), caller)   # Changed(before, after): `before` undoes it
    plans.set("intake:3", PlanChange.dropped("en double")); PlanChange.merged("intake:2"); PlanChange.placed("next", after="intake:1")

    intake_key(3)           `intake:3`, how an intake is addressed
    plans.create(NewFeature(title="Un tri", destination="…"), caller)   # FeatureView `feature:1`: gathers intakes, in no horizon until placed
    plans.set("intake:3", PlanChange.attached("feature:1")); plans.set("feature:1", PlanChange.placed("now"))   # the intake takes its feature's horizon (its own goes)
    plans.read(Cut(columns="horizon", rows="feature"|"board")); plans.read(Cut(scope="feature:1"))   # PlanView.rows; PlanView.feature, one feature's view
    plans.read(Cut(boards=("p", "q")))   # limited to those boards (empty: all): their intakes and those without a board, the features on them (whole); an unknown board is INVALID `CUT`
    plans.issues(fresh, boards)   PlanIssues, of those boards alone when given: the issues of the boards' groups still to take in, read through Card (GitHub is asked anew only with `fresh`)
    plans.take(TakeIssue(board="p", group="backlog", number=12), caller)   # an issue taken in: a raw intake, offered no more
    plans.arming("intake:3")  PlanArming: the load of the board a ready intake would be armed on, its addressee, their runner (name, absent), the handoffs its brief will receive (asked when the arming opens)
    plans.read(cut, caller).yours   the frontier's intakes (views) addressed to the caller's login (a named Director's: the console filters nothing)
    plans.counts(caller)    PlanCounts: how many of those there are, and how many intakes are still raw (what the console says on every page)
    plans.arm("intake:3", caller)   the Director's alone (DIRECTOR for a session): the intake born as a card by Card's common creation (`NewCard` for an idea, `Arm` for an issue), once: CardView;
                            an armed intake reads its card's state (`IntakeView.progress`), and sits in the read's `live` column
    plans.set("intake:3", PlanChange.blocked_by("intake:2"))   # waits for these, all of them replaced; refused: itself, a cycle (CYCLE), an armed one (ARMED)
                            IntakeView.blockers/blocked/frontier and FeatureView.frontier: read at each reading, never kept; `arm` is refused BLOCKED while one holds
    plans.create(NewRelease(name="1.0", date="2027-03-01"), caller)   # ReleaseView `release:1`: gathers features, ordered; open, ready (every intake finished, one at least), delivered or reopened
    plans.set("feature:1", PlanChange.filed("release:1"))   # the feature takes its release's horizon (its own goes); `filed("", horizon=…)` takes it out
    plans.set("release:1", PlanChange.delivered(), caller)  # the Director's alone (DIRECTOR, exit 3 for a session): it freezes the composition and leaves the read, unless a card reopens
    plans.read(Cut(columns="release"))   # a column per release to deliver, in order, and one for what has none; PlanView.releases
    plans.recruits()        [PlanRecruit]: the plan's team (`recruits = [...]` of its file), each agent with its name, face, and whether a conversation runs or awaits
    plans.talk("satie", "Trie ceci", caller)   Told: a message from the Director to a recruit, in a conversation `plan:plan` owns (`talk-plan-<agent>`), read-only, in the
                            instance's folder; `conversation=`, `new=True`, `files=`; refused NOT_RECRUIT (not of the team), DIRECTOR (a session), PAUSED, UNKNOWN
    plans.talks("satie")    Talks: that agent's conversations about the plan, newest first, archived too, with how it is held to read (`declared`)
    plans.named(owners)     {"plan:plan": "Planification"}: what Agent shows of the plan's owner, handed to it by `build.py`
    plans.set("intake:3", PlanChange.addressed("boris"))   # the Director its card is born in the name of (a login, active: ADDRESSEE; ARMED once armed); `addressed("")` to nobody
    plans.addressees()      [PlanAddressee]: the active logins, to address an intake to (a file outside the ledger: read when the triage opens, never polled)
    plans.sync()            the plan's file (`plans/plan.toml`: `horizons = [...]`, `recruits = [...]`) read into the ledger, the last valid definition standing
    wire(ledger, file=…, boards=…, cards=…)   the brick on the ledger
    SCHEMA_V1, SCHEMA_V2, SCHEMA_V3, SCHEMA_V4    its tables, entries of the one ledger's migrations (`debussy.schema`)

Behind it, the brick's own files: model.py (an intake, its sorting and `PlanChange`: pure), progress.py (what an intake reads of its card, and a feature's count of its intakes: pure), graph.py (the dependencies as a graph over intake numbers, its cycles and its merged survivors: pure), cut.py (the closed list of cuts: pure),
definition.py (the horizons and the team, as a file says them: pure), prompts.py (what a recruit is told first about the plan: pure), files.py (the plan's file, read), views.py (what crosses the interface), store.py (its tables), service.py (`Plan`). Refusals are
`kernel.errors.DomainError`s."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

from debussy.agent import Assignments
from debussy.board import Boards
from debussy.card import Cards
from debussy.kernel.director import Login
from debussy.kernel.sqlite import Ledger
from debussy.plan.cut import Cut
from debussy.plan.model import PlanChange, intake_key
from debussy.plan.service import Plan
from debussy.plan.store import SCHEMA_V1, SCHEMA_V2, SCHEMA_V3, SCHEMA_V4
from debussy.plan.views import (
    Changed,
    FeatureView,
    IntakeView,
    NewFeature,
    NewIdea,
    NewRelease,
    PlanAddressee,
    PlanArming,
    PlanCounts,
    PlanIssues,
    PlanRecruit,
    PlanView,
    ReleaseView,
    TakeIssue,
)
from debussy.runners import Runners


def wire(
    ledger: Ledger,
    *,
    file: Path | None = None,
    boards: Boards | None = None,
    cards: Cards | None = None,
    agents: Assignments | None = None,
    directors: Callable[[], Sequence[Login]] | None = None,
    runners: Runners | None = None,
) -> Plan:
    """The brick on the ledger, on the plan's file when the instance has one, and on the boards' groups and their cards (Board and Card,
    below) for the issues it offers to triage."""
    return Plan(ledger, file=file, boards=boards, cards=cards, agents=agents, directors=directors, runners=runners)


__all__ = [
    "SCHEMA_V1",
    "SCHEMA_V2",
    "SCHEMA_V3",
    "SCHEMA_V4",
    "Changed",
    "Cut",
    "FeatureView",
    "IntakeView",
    "NewFeature",
    "NewIdea",
    "NewRelease",
    "Plan",
    "PlanAddressee",
    "PlanArming",
    "PlanChange",
    "PlanCounts",
    "PlanIssues",
    "PlanRecruit",
    "PlanView",
    "ReleaseView",
    "TakeIssue",
    "intake_key",
    "wire",
]
