"""role_settings: what each session role runs on, and where each value comes from.

Pure: the caller reads operating/model-policy.json (and, when it has them, operating/workflows.json and
operating/workers.json) and the values of guildery.conf (`CONF_KEYS`), and calls `template`. Nothing here reads a file.

A role's settings, the TEMPLATE (the whole instance), are six fields, each a `Field` (value, source, applied):
  model    scout | default | slow, and `model_id`, the MODEL_<model> of guildery.conf. Builders: operating/workers.json
           `build.model`, else BUILD_MODEL, over the policy; a role with no model runs on `default` (the engine's, not
           the policy's).
  effort   the policy's, builders: workers.json `build.effort`, else BUILD_EFFORT; absent, the model's own default
           (value None: that is a state, not a value).
  budget   the run's cap in USD: builders BUILD_HARD_USD, a role a launcher starts with `--budget` the launcher's
           (`LAUNCHERS`), `card` CARD_RUN_BUDGET_USD, the others SESSION_BUDGET_USD; `governor-ops` is no session.
           A flag on the command line wins over all of them (Sessions.open), the launcher's number is what runs by
           default. `alert` (builders: BUILD_ALERT_USD) and `total` (`card`: CARD_BUDGET_USD, the runs together).
  skill    a folder name of .claude/skills/: validated, applied by no launch (`applied` False).
  enabled  False: the role does not start (applied at launch); absent: yes.
`Template.for_role(role)` is the rule Sessions applies to a role name: the longest key that equals it or prefixes it.
"""
import re
from dataclasses import dataclass
from typing import Any, Mapping, Optional, Tuple

from guildery.domain.policy import Model, Policy

MODELS = ("scout", "default", "slow")
EFFORTS = ("low", "medium", "high", "xhigh", "max")
CONF_KEYS = ("MODEL_scout", "MODEL_default", "MODEL_slow", "SESSION_BUDGET_USD", "BUILD_MODEL", "BUILD_EFFORT",
             "BUILD_ALERT_USD", "BUILD_HARD_USD", "CARD_RUN_BUDGET_USD", "CARD_BUDGET_USD")

# The launchers that start a role with their own `--budget`: role key -> (script, USD). A test reads each script
# and checks the number is still there; bin/compact.bash's budget depends on the mode (COMPACT_MODES).
LAUNCHERS = {"committee": ("bin/committee.bash", 8), "grill": ("bin/grill", 6), "grill-judge": ("bin/grill", 3),
             "straighten": ("bin/straighten", 2), "postmortem": ("bin/postmortem", 8)}
COMPACT_MODES = (("daily", 2), ("weekly", 5), ("production", 3))

_NOT_A_SESSION = {"governor-ops"}   # bin/tick reads its model; no session of that role
_NO_WORKFLOWS = {"version": 1, "threads": {}, "roles": [], "topic_owners": [], "issue_gestures": {}}
_DECIMAL = re.compile(r"\d+(\.\d+)?")
_POLICY = "operating/model-policy.json"
_WORKERS = "operating/workers.json"


@dataclass(frozen=True)
class Field:
    """A value, the file it comes from, and whether a launch applies it."""
    value: Any
    source: str
    applied: bool = True


@dataclass(frozen=True)
class RoleSetting:
    key: str
    dept: str                       # "" when no row of workflows.json `roles` names one
    session: bool                   # False: bin/tick reads it, no session has this role
    model: Field
    model_id: str                   # MODEL_<model> of guildery.conf, "" when unset
    effort: Field
    budget: Field
    alert: Optional[Field]          # builders only
    total: Optional[Field]          # `card` only
    skill: Field
    enabled: Field


class Template:
    """The settings of every role of model-policy.json, in file order, and the rule for a role name."""

    def __init__(self, roles: Tuple[RoleSetting, ...], policy: Policy, conf: Mapping[str, str], workers: Mapping):
        self.roles = roles
        self._policy, self._conf, self._workers = policy, conf, workers

    def for_role(self, role: str) -> RoleSetting:
        keys = [r.key for r in self.roles if role == r.key or role.startswith(r.key + "-")]
        if keys:
            return next(r for r in self.roles if r.key == max(keys, key=len))
        return _setting(role, Model(), self._policy, self._conf, self._workers)


def template(model_policy: Mapping, conf: Mapping[str, str], workflows: Optional[Mapping] = None,
             workers: Optional[Mapping] = None) -> Template:
    """`conf`: the values of guildery.conf under `CONF_KEYS` (a missing or empty one is unset); `workers`: the parsed
    operating/workers.json, None when absent. A malformed policy raises ValueError (`Policy.from_docs`)."""
    policy = Policy.from_docs(workflows or _NO_WORKFLOWS, model_policy)
    workers = workers if isinstance(workers, Mapping) else {}
    roles = tuple(_setting(key, entry, policy, conf, workers) for key, entry in policy.entries().items())
    return Template(roles, policy, conf, workers)


# ---------------------------------------------------------------- one role

def _setting(key: str, entry: Model, policy: Policy, conf: Mapping[str, str], workers: Mapping) -> RoleSetting:
    build = key == "build" or key.startswith("build-")
    w = workers.get("build") if build and isinstance(workers.get("build"), Mapping) else {}
    model = _model(entry, conf, w, build)
    return RoleSetting(
        key=key, dept=policy.role_scope(key + "-")[0] or "", session=key not in _NOT_A_SESSION,
        model=model, model_id=conf.get(f"MODEL_{model.value}", "") or "",
        effort=_effort(entry, conf, w, build),
        budget=_budget(key, conf, w, build),
        alert=_alert(conf, w) if build else None,
        total=_card_total(conf) if key == "card" or key.startswith("card-") else None,
        skill=Field(entry.skill, _POLICY, False) if entry.skill else Field(None, "aucun skill", False),
        enabled=Field(entry.enabled, _POLICY) if entry.enabled is not None else Field(True, "défaut : aucune clé enabled"))


def _model(entry: Model, conf, w, build: bool) -> Field:
    if build and w.get("model") in MODELS:
        return Field(w["model"], f"{_WORKERS} build.model")
    if build and conf.get("BUILD_MODEL"):
        return Field(conf["BUILD_MODEL"], "guildery.conf BUILD_MODEL")
    if entry.model:
        return Field(entry.model, _POLICY)
    return Field("default", "défaut du moteur (sessions.py)")


def _effort(entry: Model, conf, w, build: bool) -> Field:
    if build and w.get("effort") in EFFORTS:
        return Field(w["effort"], f"{_WORKERS} build.effort")
    if build and conf.get("BUILD_EFFORT"):
        return Field(conf["BUILD_EFFORT"], "guildery.conf BUILD_EFFORT")
    if entry.effort:
        return Field(entry.effort, _POLICY)
    return Field(None, "défaut du modèle (aucune clé effort)")


def _budget(key: str, conf, w, build: bool) -> Field:
    if key in _NOT_A_SESSION:
        return Field(None, "pas une session (lu par bin/tick)", False)
    if build:
        if "hard_usd" in w:
            if w["hard_usd"] == "never":
                return Field(None, f"{_WORKERS} build.hard_usd (never)")
            if (n := _number(w["hard_usd"])) is not None:
                return Field(n, f"{_WORKERS} build.hard_usd")
        return Field(_number(conf.get("BUILD_HARD_USD")), "guildery.conf BUILD_HARD_USD")
    if key in LAUNCHERS:
        script, usd = LAUNCHERS[key]
        return Field(usd, f"lanceur {script} (--budget {usd})")
    if key == "compact" or key.startswith("compact-"):
        modes = ", ".join(f"{m} {usd}" for m, usd in COMPACT_MODES)
        return Field(None, f"lanceur bin/compact.bash (selon le mode : {modes})")
    if key == "card" or key.startswith("card-"):
        if (n := _number(conf.get("CARD_RUN_BUDGET_USD"))) is not None:
            return Field(n, "guildery.conf CARD_RUN_BUDGET_USD")
        return Field(20, "défaut du tick (CARD_RUN_BUDGET_USD absent)")
    if (n := _number(conf.get("SESSION_BUDGET_USD"))) is not None:
        return Field(n, "guildery.conf SESSION_BUDGET_USD")
    return Field(None, "aucun plafond (SESSION_BUDGET_USD vide)")


def _alert(conf, w) -> Field:
    if (n := _number(w.get("alert_usd"))) is not None:
        return Field(n, f"{_WORKERS} build.alert_usd")
    return Field(_number(conf.get("BUILD_ALERT_USD")), "guildery.conf BUILD_ALERT_USD")


def _card_total(conf) -> Field:
    if (n := _number(conf.get("CARD_BUDGET_USD"))) is not None:
        return Field(n, "guildery.conf CARD_BUDGET_USD")
    return Field(60, "défaut du tick (CARD_BUDGET_USD absent)")


def _number(x) -> Optional[float]:
    """An int when it reads as one, else a float; None for anything but a plain non-negative number."""
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return x if x >= 0 else None
    text = str(x).strip() if x is not None else ""
    if not _DECIMAL.fullmatch(text):
        return None
    return float(text) if "." in text else int(text)
