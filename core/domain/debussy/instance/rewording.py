"""rewording: an agent rewords a draft when the Director asks it, and only proposes (ADR 0081). The agent is the one the word `reword`
names (a template the instance pulls; with no file, a generic agent); a rewording is one of its assignments, owned by the surface the
draft is written on (`reword:<surface>`, a kind the instance gives itself) and held for one session. It is the instance's (card 385):
the Keeper asks it of Agent, as any client does. Pure: the Keeper reads the ledger.

    Rewording, Reworded            the Director's request and the proposal its session makes
    REWORD                         the word that names its agent: a template's, which the instance pulls
    owner(surface)                 the owner of a rewording asked on `surface`
    brief(draft, surface, about)   what it is told first: the draft, the word of the surface and a pointer, never a command
    settle(status, result, …)      the proposal its session's last run makes: working, held, done or failed, its text and why
    held_why(budget, pace, running, cap) why a barrier holds the run that would start"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from debussy.kernel.views import View

REWORD = "reword"
THREAD = "reword"  # what an assignment of a rewording is born with (`Birth.thread`): the pass reads it, never a name
KIND = "reword"  # the kind of a rewording's owner: the surface, by its word
SURFACE = r"[a-z][a-z0-9-]{0,39}"
type State = Literal["working", "held", "done", "failed"]


class Rewording(BaseModel):
    """A draft the Director asks an agent to reword (ADR 0081): its text, the word of the surface it is written on (`brief-form`) and what
    that surface points at (`ticket:7`; empty: nothing), an opaque pointer."""

    draft: str = Field(max_length=50_000)
    surface: str = Field(pattern=f"^{SURFACE}$")
    about: str = Field(default="", max_length=120, pattern=r"^\S*$")

    model_config = ConfigDict(extra="forbid")


class Reworded(View):
    """The proposal of a rewording's session: `working` while its run goes, `held` while a barrier holds it (`why` says which), `done` with
    the proposed `text`, `failed` with `why`."""

    state: State
    text: str = ""
    why: str = ""


def owner(surface: str) -> str:
    return f"{KIND}:{surface}"


def brief(draft: str, surface: str, about: str) -> str:
    """What a rewording is told: the surface the draft is written on, what it points at (`about`, an opaque `<kind>:<ref>`, empty when it
    points at nothing) and the draft itself. Data and pointers: what to do with them is its file's."""
    return "\n".join(
        [
            f"Surface : {surface}",
            f"Pointeur : {about or 'aucun'}",
            "",
            "Brouillon du Directeur :",
            "",
            "````",
            draft.strip("\n"),
            "````",
        ]
    )


def settle(status: str, result: str, failure: str, stopped: bool) -> tuple[State, str, str]:
    """The proposal a rewording's session makes, from its status and its last run's `result` and `failure` (`stopped`: the run was stopped
    on purpose): (state, text, why). A run that is done with no text failed: there is nothing to propose."""
    if status in ("starting", "running"):
        return "working", "", ""
    if status == "done":
        text = result.strip()
        return ("done", text, "") if text else ("failed", "", "la reformulation est vide")
    if status == "held":
        return "held", "", ""
    if stopped:
        return "failed", "", "la reformulation a été annulée"
    return "failed", "", failure or result.strip() or "le run a échoué"


def held_why(budget: bool, pace: bool, running: int, cap: int) -> str:
    """Why the run of a rewording waits: the budget reached, the quota's pace passed, the cap of runs taken, else its turn."""
    if budget:
        return "le budget est atteint : la reformulation partira quand il le permettra"
    if pace:
        return "le rythme du quota est dépassé : la reformulation partira quand la cible rattrapera"
    if running >= cap:
        return f"les {cap} runs du plafond sont pris : la reformulation attend son tour"
    return "la reformulation attend son tour"
