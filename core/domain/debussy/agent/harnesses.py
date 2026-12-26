"""harnesses: `Harnesses`, what the harness an agent runs on allows (ADR 0090): its model, its effort, its plugins, and what a switch of harness
drops. Private to the brick.

    Harnesses(sessions, upstream)      over what each harness says of itself (`Sessions.harnesses`) and the fonds, which says which skills are plugins
    .runs_on()                         the harnesses the instance runs, the default first
    .on(agent)                         the one an agent runs on
    .model(agent)                      the model it gives an agent whose file names none
    .offered(agent, relief)            each harness an agent may be switched to, with what the switch drops and what it does not hold
    .switch(id, mine, req)             the keys an edit writes of the harness, the model and the effort, and what it drops; its refusals
    .refuse_plugins(id, mine, req)     refuses an edit that installs a plugin on a harness that holds none
    .tuned(agent, tuning)              an agent with the tuning its owner asked laid over it (ADR 0115)
    .tuning(role, file, asked)         that tuning said: each value retained and where it comes from, what is cleared, what is not held

It reads no agent's file: its caller does, and hands it the agent it read. `library.toml` is read with the lock released."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from typing import Any

from debussy.agent import identity
from debussy.agent.identity import Agent
from debussy.agent.views import AgentEdit, AgentHarness, AgentKey, AgentUnheld, Tuned, TunedHarness, Tuning
from debussy.kernel.errors import invalid, refused
from debussy.library import Upstream
from debussy.session import HarnessView, Sessions


class Harnesses:
    def __init__(self, sessions: Sessions, upstream: Upstream):
        self._sessions, self._upstream = sessions, upstream
        self._harnesses = tuple(sessions.harnesses())

    def runs_on(self) -> Sequence[HarnessView]:
        """The harnesses Session runs, as their adapters say them, the default first: read once, at the wiring (they are wired for the
        process's life). What is read of them here is what a harness is, never whether it can launch now (`why`, asked of
        `Sessions.harnesses` each time)."""
        return self._harnesses

    def on(self, agent: Agent | None) -> HarnessView:
        """The harness `agent` runs on: the one its file names, the default when it names none (ADR 0090, D5)."""
        held = self.runs_on()
        named = agent.harness if agent else None
        return next((h for h in held if h.harness == named), held[0]) if named else held[0]

    def model(self, agent: Agent | None) -> str:
        """What the harness of `agent` gives its sessions when its file names no model (`Sessions.harnesses`, asked now)."""
        on = self.on(agent).harness
        return next(h.model for h in self._sessions.harnesses() if h.harness == on)

    def offered(self, agent: Agent | None, relief: bool) -> list[AgentHarness]:
        """Each harness `agent` may be switched to: why it cannot launch, what the switch removes of its file and what that harness does
        not hold of it. The harness it is on drops and loses nothing."""
        mine = agent or Agent("")
        on = self.on(mine).harness
        return [
            AgentHarness(
                harness=h.harness,
                why=h.why,
                drops=[AgentKey(key=k, value=v) for k in ("model", "effort") if (v := getattr(mine, k))] if h.harness != on else [],
                unheld=[AgentUnheld(kind=u.kind, name=u.name) for u in identity.unheld(mine, h.unheld, relief, self._plugins_of(mine))]
                if h.harness != on
                else [],
            )
            for h in self._sessions.harnesses()
        ]

    def switch(self, id: str, mine: Agent | None, req: AgentEdit) -> tuple[dict[str, Any], list[AgentKey]]:
        """The keys of the harness, the model and the effort `req` writes, and what a switch of harness removes (`dropped`): a switch
        removes the model and the effort in the same write, unless the request gives one; asking the harness in place writes nothing.
        INVALID `BAD_AGENT` for a harness the grammar refuses, REFUSED `HARNESS` for one that cannot launch (Session's words), or for a model
        or an effort given to an agent that is to run on Vibe: it has no list of models yet. `mine`: None for an agent whose file does not read."""
        keys: dict[str, Any] = {k: getattr(req, k) for k in ("model", "effort") if k in req.model_fields_set}
        held = self.runs_on()
        current = self.on(mine).harness
        target = current
        dropped: list[AgentKey] = []
        if req.harness is not None:
            target = req.harness or held[0].harness
            if target not in [h.harness for h in held]:
                raise invalid("BAD_AGENT", f"harnais parmi {', '.join(h.harness for h in held)}, pas {target!r}")
            if target != current:
                why = next(h.why for h in self._sessions.harnesses() if h.harness == target)
                if why:
                    raise refused("HARNESS", why)
                keys["harness"] = None if target == held[0].harness else target
                for k in ("model", "effort"):
                    if k not in keys:
                        keys[k] = None
                        if mine is not None and getattr(mine, k):
                            dropped.append(AgentKey(key=k, value=getattr(mine, k)))
        if identity.untaken(next(h.models for h in held if h.harness == target), keys.get("model"), keys.get("effort")):
            raise refused("HARNESS", f"{id} tourne sur {target} : son modèle et son effort restent ceux du harnais")
        return keys, dropped

    def refuse_plugins(self, id: str, mine: Agent | None, req: AgentEdit) -> None:
        """REFUSED (`UNHELD`) when `req` installs a plugin on an agent whose harness, the one `req` switches it to or else its own, does not
        hold plugins (ADR 0090, D7): nothing is written then. Reads `library.toml`, the lock released."""
        held = self.runs_on()
        on = next((h for h in held if h.harness == (req.harness or held[0].harness)), None) if req.harness is not None else self.on(mine)
        assert on is not None  # a harness the instance does not run is `switch`'s INVALID, raised before
        if "plugin" in on.unheld and (named := self._upstream.skills.plugins(req.install)):
            raise refused(
                "UNHELD",
                f"{on.name or on.harness} ne tient pas les plugins (trait « plugin ») : {', '.join(named)} n'est pas installé sur {id}",
            )

    def tuned(self, agent: Agent, tuning: Tuning | None) -> Agent:
        """`agent` with the tuning its owner asked laid over it (ADR 0115, D4), before the assignment keeps it: its kept agent, its model, its
        effort, its harness and every launch's kit then carry it, never a `Start` (a kit is worked out again from the agent kept)."""
        if not tuning:
            return agent
        held = self.runs_on()
        if tuning.harness and tuning.harness not in [h.harness for h in held]:
            raise invalid("BAD_TUNING", f"harnais parmi {', '.join(h.harness for h in held)}, pas {tuning.harness!r}")
        asked = None if not tuning.harness else "" if tuning.harness == held[0].harness else tuning.harness
        on = tuning.harness or self.on(agent).harness
        models = next(h.models for h in held if h.harness == on)
        return identity.tuned(agent, asked, tuning.model, tuning.effort, models)

    def tuning(self, role: str, file: Agent | None, asked: Tuning | None = None, *, check: bool = True) -> Tuned:
        """The tuning an owner of `role` would give (`Assignments.tuning`), its `file` as its caller read it (None: it has none)."""
        agent = file or Agent(role)
        laid = self.tuned(agent, asked)
        views = self._sessions.harnesses()
        on = next(h for h in views if h.harness == self.on(laid).harness)
        if check and asked and asked.harness and on.why:
            raise refused("HARNESS", on.why)
        merged = replace(agent, model=(asked.model if asked else "") or agent.model, effort=(asked.effort if asked else "") or agent.effort)
        asked = asked or Tuning()

        def origin(value: str | None, chosen: str, kept: str | None, fallback: str) -> str:
            return "asked" if value and chosen else "agent" if value and kept else fallback

        return Tuned(
            harness=on.harness,
            harness_from="asked" if asked.harness else "agent" if agent.harness else "instance",
            model=laid.model or on.model,
            model_from=origin(laid.model, asked.model, agent.model, "instance" if on.model else "harness"),
            effort=laid.effort or "",
            effort_from=origin(laid.effort, asked.effort, agent.effort, "harness"),
            harnesses=[TunedHarness(harness=h.harness, name=h.name, default=h.default, models=h.models, why=h.why) for h in views],
            unheld=[
                AgentUnheld(kind=u.kind, name=u.name) for u in identity.unheld(laid, on.unheld, relief=True, plugins=self._plugins_of(laid))
            ],
            cleared=[AgentKey(key=k, value=v) for k in ("model", "effort") if (v := getattr(merged, k)) and not getattr(laid, k)],
            agent_file=file is not None,
        )

    def _plugins_of(self, agent: Agent | None) -> list[str]:
        """The plugins `agent` installs (`Skills.plugins`): one read of `library.toml`, with the lock released."""
        return self._upstream.skills.plugins(agent.skills or ()) if agent is not None and agent.skills else []
