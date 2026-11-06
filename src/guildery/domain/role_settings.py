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
           (`LAUNCHERS`), `card` CARD_RUN_BUDGET_USD, `card-rebase` (the land tick's short session) CARD_REBASE_BUDGET_USD, a supervisor (`tm`, `boardmaster`) SUP_WAKE_USD (Supervision.wake),
           the others SESSION_BUDGET_USD; `governor-ops` is no session.
           A flag on the command line wins over all of them (Sessions.open), the launcher's number is what runs by
           default. `alert` (builders: BUILD_ALERT_USD) and `total` (`card`: CARD_BUDGET_USD, the runs together).
  skill    a folder name of .claude/skills/: validated, applied by no launch (`applied` False).
  enabled  False: the role does not start (applied at launch); absent: yes.
`Template.for_role(role)` is the rule Sessions applies to a role name: the longest key that equals it or prefixes it.

The BOARD layer: a contexts/<id>.json may carry `roles`: {<role>: {model?, effort?, budget_usd?, skill?, enabled?}}.
`board_roles` validates the block whole (the caller gives the known skill folder names): one fault and nothing of it
applies. `Template.on_board` then resolves every role of the template for that board: each field `inherit` or `over`
(source « surchargé · contexts/<id>.json »), or `na` (« sans objet ») when the role is off there, and the role's
`state`: inherit | over | off (disabled here) | offInh (disabled by the template) | re (re-enabled here).
"""
import re
from dataclasses import dataclass
from typing import Any, Collection, Mapping, Optional, Tuple

from guildery.domain.policy import Model, Policy

MODELS = ("scout", "default", "slow")
EFFORTS = ("low", "medium", "high", "xhigh", "max")
CONF_KEYS = ("MODEL_scout", "MODEL_default", "MODEL_slow", "SESSION_BUDGET_USD", "BUILD_MODEL", "BUILD_EFFORT",
             "BUILD_ALERT_USD", "BUILD_HARD_USD", "CARD_RUN_BUDGET_USD", "CARD_BUDGET_USD", "CARD_REBASE_BUDGET_USD", "SUP_WAKE_USD")

# The launchers that start a role with their own `--budget`: role key -> (script, USD). A test reads each script
# and checks the number is still there; bin/compact.bash's budget depends on the mode (COMPACT_MODES).
LAUNCHERS = {"committee": ("bin/committee.bash", 8), "grill": ("bin/grill", 6), "grill-judge": ("bin/grill", 3),
             "straighten": ("bin/straighten", 2), "postmortem": ("bin/postmortem", 8)}
COMPACT_MODES = (("daily", 2), ("weekly", 5), ("production", 3))

_WAKES = {"tm", "boardmaster"}       # Supervision.wake opens them at SUP_WAKE_USD (Settings.number, default 1)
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

    def on_board(self, board: BoardRoles) -> Tuple[BoardRole, ...]:
        """Every role of the template as this board sees it, in template order."""
        return tuple(_on_board(r, board.overrides.get(r.key, {}), board.file) for r in self.roles)


@dataclass(frozen=True)
class BoardField:
    """A field of a role on one board: `state` inherit | over | na; `applied`: a launch in that board applies it."""
    value: Any
    source: str
    state: str
    applied: bool = True


@dataclass(frozen=True)
class BoardRole:
    key: str
    state: str                      # inherit | over | off | offInh | re
    model: BoardField
    effort: BoardField
    budget: BoardField
    skill: BoardField
    enabled: BoardField


@dataclass(frozen=True)
class BoardRoles:
    """The validated `roles` block of one board file: `overrides` is {} whenever `faults` is not empty."""
    board: str
    file: str
    overrides: Mapping[str, Mapping[str, Any]]
    faults: Tuple[str, ...] = ()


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
        total=_card_total(conf) if (key == "card" or key.startswith("card-")) and not _rebase(key) else None,
        skill=Field(entry.skill, _POLICY, False) if entry.skill else Field(None, "aucun skill", False),
        enabled=Field(entry.enabled, _POLICY) if entry.enabled is not None else Field(True, "défaut : aucune clé enabled"))


def _rebase(key: str) -> bool:
    """The land tick's short session card-rebase-<id>: its own key, budget and no card total."""
    return key == "card-rebase" or key.startswith("card-rebase-")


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
        return Field(_conf_number(conf.get("BUILD_HARD_USD")), "guildery.conf BUILD_HARD_USD")
    if key in _WAKES or key.startswith("tm-"):
        if (n := _number(conf.get("SUP_WAKE_USD"))) is not None:
            return Field(n, "guildery.conf SUP_WAKE_USD (un réveil)")
        return Field(1, "défaut de Supervision.wake (SUP_WAKE_USD absent)")
    if key in LAUNCHERS:
        script, usd = LAUNCHERS[key]
        return Field(usd, f"lanceur {script} (--budget {usd})")
    if key == "compact" or key.startswith("compact-"):
        modes = ", ".join(f"{m} {usd}" for m, usd in COMPACT_MODES)
        return Field(None, f"lanceur bin/compact.bash (selon le mode : {modes})")
    if _rebase(key):
        if (n := _number(conf.get("CARD_REBASE_BUDGET_USD"))) is not None:
            return Field(n, "guildery.conf CARD_REBASE_BUDGET_USD")
        return Field(3, "défaut du tick (CARD_REBASE_BUDGET_USD absent)")
    if key == "card" or key.startswith("card-"):
        if (n := _number(conf.get("CARD_RUN_BUDGET_USD"))) is not None:
            return Field(n, "guildery.conf CARD_RUN_BUDGET_USD")
        return Field(20, "défaut du tick (CARD_RUN_BUDGET_USD absent)")
    if (n := _conf_number(conf.get("SESSION_BUDGET_USD"))) is not None:
        return Field(n, "guildery.conf SESSION_BUDGET_USD")
    return Field(None, "aucun plafond (SESSION_BUDGET_USD vide)")


def _alert(conf, w) -> Field:
    if (n := _number(w.get("alert_usd"))) is not None:
        return Field(n, f"{_WORKERS} build.alert_usd")
    return Field(_conf_number(conf.get("BUILD_ALERT_USD")), "guildery.conf BUILD_ALERT_USD")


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


def _conf_number(x) -> Optional[float]:
    """A cap of guildery.conf as `Settings.number(key, 0)` read it where the cap is set: None when unset or empty (no cap),
    else its number, and 0 for a value that is no plain number (« abc », « -3 »). A whitespace-only value counts as unset, so it gives
    no cap, while a set non-numeric value gives 0: this mirrors Settings.number(key, 0), whose default 0 is what a garbled
    value reads as, so the page shows the cap the launch really applies."""
    if x is None or not str(x).strip():
        return None
    n = _number(x)
    return 0 if n is None else n


# ---------------------------------------------------------------- the board layer

_FIELDS = ("model", "effort", "budget_usd", "skill", "enabled")
_NA = "sans objet"
_SKILL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")   # as policy.py: one folder name


def board_roles(board: str, doc: Any, tpl: Template, skills: Collection[str]) -> BoardRoles:
    """The `roles` block of the parsed contexts/<board>.json `doc`, validated against the template's role keys and the
    skill folder names `skills`. Faults are texts; with any, no override is kept."""
    file = f"contexts/{board}.json"
    if not isinstance(doc, Mapping):
        return BoardRoles(board, file, {}, (f"{file}: an object expected",))
    block = doc.get("roles")
    if block is None:
        return BoardRoles(board, file, {}, ())
    if not isinstance(block, Mapping):
        return BoardRoles(board, file, {}, (f"{file} roles: an object expected",))
    known = {r.key for r in tpl.roles}
    faults, overrides = [], {}
    for role, fields in block.items():
        at = f"{file} roles.{role}"
        if role not in known:
            faults.append(f"{at}: not a role of model-policy.json")
        elif not isinstance(fields, Mapping):
            faults.append(f"{at}: an object expected")
        else:
            bad = [f"{at}.{name}: unknown field" for name in fields if name not in _FIELDS]
            bad += [f for name in _FIELDS if name in fields if (f := _fault(f"{at}.{name}", name, fields[name], skills))]
            faults += bad
            overrides[role] = dict(fields)
    return BoardRoles(board, file, {} if faults else overrides, tuple(faults))


def _fault(at: str, name: str, x, skills: Collection[str]) -> Optional[str]:
    if name == "model" and x not in MODELS:
        return f"{at}: scout, default or slow expected, got {x!r}"
    if name == "effort" and x not in EFFORTS:
        return f"{at}: low, medium, high, xhigh or max expected, got {x!r}"
    if name == "budget_usd" and not (isinstance(x, (int, float)) and not isinstance(x, bool) and x > 0):
        return f"{at}: a number above 0 expected, got {x!r}"
    if name == "skill":
        if not (isinstance(x, str) and _SKILL_NAME.fullmatch(x) and ".." not in x):
            return f"{at}: a folder name of .claude/skills/ expected, got {x!r}"
        if x not in skills:
            return f"{at}: no such folder in .claude/skills/, got {x!r}"
    if name == "enabled" and not isinstance(x, bool):
        return f"{at}: true or false expected, got {x!r}"
    return None


def _on_board(base: RoleSetting, over: Mapping[str, Any], file: str) -> BoardRole:
    template_on = base.enabled.value is not False
    enabled = over.get("enabled", base.enabled.value)
    if "enabled" in over:
        en = BoardField(over["enabled"], f"surchargé · {file}", "over")
    else:
        en = BoardField(base.enabled.value, base.enabled.source, "inherit")
    state = ("offInh" if not template_on and enabled is not True else "re" if not template_on else
             "off" if enabled is False else "over" if over else "inherit")
    if state in ("off", "offInh"):
        gone = BoardField(None, _NA, "na", False)
        return BoardRole(base.key, state, gone, gone, gone, gone, en)
    launcher = base.key in LAUNCHERS or base.key.startswith("compact")
    return BoardRole(
        base.key, state,
        _field(base.model, over, "model", file, base.session),
        _field(base.effort, over, "effort", file, base.session),
        _field(base.budget, over, "budget_usd", file, base.session and not launcher),   # a launcher's --budget wins
        _field(base.skill, over, "skill", file, False),                                 # no launch applies a skill
        en)


def _field(base: Field, over: Mapping[str, Any], name: str, file: str, applied: bool) -> BoardField:
    if name in over:
        return BoardField(over[name], f"surchargé · {file}", "over", applied)
    return BoardField(base.value, base.source, "inherit", base.applied)
