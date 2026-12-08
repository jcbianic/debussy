"""setup: where an instance stands in its setup, worked out once here and read by the CLI, the gateway and the console (pure, ADR 0117).

    steps(...)   the seven steps, always in this order, each done or not, with the proof a person reads (`detail`):

        product    the Product is declared                                  `[instance] product`
        library    the default library is plugged                           `library.toml` declares it
        steward    the steward is drawn from it, with its persona           its post is held by an agent of the instance, the cast gives
                                                                            it a persona and, if it is born, it plays that agent
        proposal   the steward was asked for a proposal                     it holds an assignment on the thread `setup` (`session`)
        board      a board is drawn                                         the instance declares one besides the core's own
        agents     a team is started                                        the instance declares an agent besides the steward's
        card       a first card                                             a card exists on one of those boards

`next` is the first step not done ("" when all are); `open` says whether the console shows the region: not when all are done, nor when the
instance already runs (a board and a card) without ever having asked for a proposal. Nothing is stored: a flag would end up lying."""

from __future__ import annotations

from collections.abc import Sequence

from debussy.kernel.views import View

SETUP_THREAD = "setup"  # the thread of the steward's subject that holds the proposal
SETUP_TOPIC = "Mise en route"  # its title when the text says none

STEPS = ("product", "library", "steward", "proposal", "board", "agents", "card")


class SetupStep(View):
    id: str
    done: bool
    detail: str = ""  # the proof, when done: what a person reads (the Product, the source, the persona, a count)
    session: str = ""  # `proposal` only: the session of the subject, to take the conversation up


class Setup(View):
    steps: list[SetupStep]
    next: str  # the first step not done, "" when every one is
    open: bool  # whether the console shows the region
    count: int  # how many steps are done


def steps(
    *,
    product: str,
    sources: Sequence[str],
    source: str,
    steward_own: bool,
    persona: str,
    plays: str,
    proposal: str,
    boards: int,
    agents: int,
    card: bool,
) -> Setup:
    """`sources`: those `library.toml` declares, `source` the default one; `steward_own`: the steward's post is held by an agent of the
    instance (not the core's template), `persona` its word in the cast, `plays` who the born steward plays (`own`, `core`, "" when it is
    not born); `proposal`: the session of the subject on the thread `setup` ("" when none); `boards`: those declared besides the core's own;
    `agents`: those declared besides the steward's; `card`: whether a card exists on one of them."""
    steward = steward_own and bool(persona) and plays != "core"
    found = {
        "product": (bool(product), product),
        "library": (source in sources, source),
        "steward": (steward, persona),
        "proposal": (bool(proposal), ""),
        "board": (boards > 0, str(boards)),
        "agents": (agents > 0, str(agents)),
        "card": (card, ""),
    }
    made = [
        SetupStep(id=i, done=found[i][0], detail=found[i][1] if found[i][0] else "", session=proposal if i == "proposal" else "")
        for i in STEPS
    ]
    waiting = next((s.id for s in made if not s.done), "")
    running = found["board"][0] and card and not proposal
    return Setup(steps=made, next=waiting, open=bool(waiting) and not running, count=sum(s.done for s in made))


def brief(made: Setup, product: str, sources: Sequence[str]) -> str:
    """The subject of the steward's proposal: data and one pointer, no command (ADR 0117 D3); the instruction lives in the skill."""
    states = "\n".join(f"- `{s.id}` : {'faite' if s.done else 'à faire'}{f' ({s.detail})' if s.detail else ''}" for s in made.steps)
    plugged = ", ".join(f"`{s}`" for s in sources) or "aucune"
    return (
        "La mise en route de l'instance : le Directeur te demande de proposer un board et une équipe pour son dépôt.\n\n"
        f"Le Product (le dépôt à analyser) : `{product or 'non déclaré'}`.\nLes sources de la Bibliothèque branchées : {plugged}.\n\n"
        f"Où en est la mise en route :\n{states}\n\nLe skill `onboard-instance` dit comment faire cette analyse."
    )
