"""policy: who does a session's work and on what: its model, its department, its proofs.

Pure: the caller reads operating/model-policy.json, operating/workflows.json and
operating/proofs.json once, parses them, and builds a `Policy` with `Policy.from_docs`.
Rules (one copy, here):
  model_for(role)    the model-policy.json entry whose key equals the role or is a
                     `<key>-` prefix of it, the longest key winning; None when none.
  dept_for(thread)   who answers a conversation whose first message named no one: its
                     thread's lead (workflows.json `threads`, longest prefix); the
                     governor when no thread; "owner" resolves to the department a
                     dept-<id> thread names (a grill-topic's owner: the governor).
  voices_for(thread) who may speak in it besides the departments that already did.
  role_scope(role)   (dept, item) of a session record without a scope: the first
                     `roles` row with a dept whose regex matches the start of the role,
                     the first with an item (its {0}, {1} groups filled); dept-<id> is <id>.
  proofs_for(kind)   the proofs of a context (`for`: inklyne, amélioration, release,
                     notes), or, for an improvement card's kind (ux...), those it owes
                     whatever its framing (`required_kinds`).
topic_owners and issue_gestures are plain data of workflows.json.
operating/proofs.json is the source: bin/console's built-in copy (PROOFS_BUILTIN)
differs on four fields and is not used here.
"""
import re
from dataclasses import dataclass
from typing import Mapping, Optional, Tuple

GOVERNOR = "governor"
_TICK_SUFFIX = re.compile(r"-\d{8}-\d{6}$")   # a second conversation on the same subject


@dataclass(frozen=True)
class Model:
    """A model-policy.json entry, every field optional: model (scout | default | slow), effort, `skill` (the name of a
    folder of .claude/skills/: validated here, applied by no launch) and `enabled` (False: the role does not start)."""
    model: Optional[str] = None
    effort: Optional[str] = None
    skill: Optional[str] = None
    enabled: Optional[bool] = None


@dataclass(frozen=True)
class Thread:
    lead: str                       # a department id, committee, or "owner"
    holds: bool = False
    voices: Tuple[str, ...] = ()


@dataclass(frozen=True)
class Proof:
    id: str
    label: str
    for_: Tuple[str, ...]
    when: str
    how: str
    required: bool = False
    axes: bool = False
    required_kinds: Tuple[str, ...] = ()


class Policy:
    """The three documents, typed. Build with Policy.from_docs; a malformed document raises ValueError."""

    def __init__(self, models: Mapping[str, Model], threads: Mapping[str, Thread], roles: tuple,
                 topic_owners: Tuple[str, ...], issue_gestures: Mapping[str, str], proofs: Tuple[Proof, ...]):
        self._models = dict(models)
        self._threads = dict(threads)
        self._roles = roles
        self.topic_owners = topic_owners
        self.issue_gestures = dict(issue_gestures)
        self._proofs = proofs

    @classmethod
    def from_docs(cls, workflows: Mapping, model_policy: Optional[Mapping] = None,
                  proofs: Optional[Mapping] = None) -> "Policy":
        """model_policy and proofs left out: no model entry, no proof (a caller that needs only workflows)."""
        return cls(_models(model_policy or {}), _threads(workflows), _roles(workflows),
                   _ids(workflows.get("topic_owners"), "topic_owners"),
                   _gestures(workflows.get("issue_gestures")),
                   _proofs(proofs) if proofs is not None else ())

    def model_for(self, role: str) -> Optional[Model]:
        keys = [k for k in self._models if role == k or role.startswith(k + "-")]
        return self._models[max(keys, key=len)] if keys else None

    def entries(self) -> dict:
        """The model-policy.json entries by key, in file order (`_doc` and the other `_` keys left out)."""
        return dict(self._models)

    def dept_for(self, thread: str) -> str:
        subj = _TICK_SUFFIX.sub("", thread)
        prefix, entry = self._thread_of(subj)
        lead = entry.lead if entry else GOVERNOR
        if lead != "owner":
            return lead
        return GOVERNOR if prefix == "grill-topic" else subj[len(prefix) + 1:]

    def holder_for(self, thread: str) -> str:
        """The department that holds a conversation whoever spoke first (a cadrage, a grill: `holds`), else ""."""
        entry = self._thread_of(_TICK_SUFFIX.sub("", thread))[1]
        return self.dept_for(thread) if entry and entry.holds else ""

    def voices_for(self, thread: str) -> Tuple[str, ...]:
        entry = self._thread_of(_TICK_SUFFIX.sub("", thread))[1]
        return entry.voices if entry else ()

    def role_scope(self, role: str) -> Tuple[Optional[str], Optional[str]]:
        item = next((tpl.format(*m.groups()) for rx, _, tpl in self._roles if tpl and (m := re.match(rx, role))), None)
        head = re.match(r"dept-(.+)$", role)   # a department head names its department
        dept = head[1] if head else next((d for rx, d, _ in self._roles if d and re.match(rx, role)), None)
        return dept, item

    def proofs_for(self, kind: str) -> Tuple[Proof, ...]:
        context = tuple(p for p in self._proofs if kind in p.for_)
        return context or tuple(p for p in self._proofs if kind in p.required_kinds)

    def _thread_of(self, subject: str) -> Tuple[str, Optional[Thread]]:
        prefix = max((p for p in self._threads if subject.startswith(p + "-")), key=len, default="")
        return prefix, self._threads.get(prefix)


# ---------------------------------------------------------------- parsing

def _ids(x, what: str) -> Tuple[str, ...]:
    if not isinstance(x, list) or not all(isinstance(v, str) and v for v in x):
        raise ValueError(f"{what}: a list of ids expected")
    return tuple(x)


def _models(doc) -> dict:
    if not isinstance(doc, dict):
        raise ValueError("model-policy: an object expected")
    out = {}
    for key, val in doc.items():
        if key.startswith("_"):
            continue
        if not isinstance(val, dict):
            raise ValueError(f"model-policy.{key}: an object expected")
        out[key] = Model(val.get("model"), val.get("effort"), _skill(key, val.get("skill")), _enabled(key, val.get("enabled")))
    return out


_SKILL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")   # one folder name: no slash, no leading dot


def _skill(key: str, x) -> Optional[str]:
    if x is not None and not (isinstance(x, str) and _SKILL_NAME.fullmatch(x) and ".." not in x):
        raise ValueError(f"model-policy.{key}.skill: a folder name of .claude/skills/ expected")
    return x


def _enabled(key: str, x) -> Optional[bool]:
    if x is not None and not isinstance(x, bool):
        raise ValueError(f"model-policy.{key}.enabled: true or false expected")
    return x


def _threads(w) -> dict:
    if not isinstance(w, dict) or w.get("version") != 1 or not isinstance(w.get("threads"), dict):
        raise ValueError("workflows: version 1 with threads expected")
    out = {}
    for prefix, k in w["threads"].items():
        if not isinstance(k, dict) or not isinstance(k.get("lead"), str) or not k["lead"]:
            raise ValueError(f"threads.{prefix}: a lead expected")
        out[prefix] = Thread(k["lead"], bool(k.get("holds", False)), _ids(k.get("voices"), f"threads.{prefix}.voices"))
    return out


def _roles(w) -> tuple:
    rows = w.get("roles")
    if not isinstance(rows, list):
        raise ValueError("roles: a list expected")
    out = []
    for i, row in enumerate(rows):
        if not (isinstance(row, list) and len(row) == 3 and isinstance(row[0], str) and (row[1] or row[2])):
            raise ValueError(f"roles[{i}]: [regex, dept or null, item or null] expected")
        try:
            groups = re.compile(row[0]).groups
            if row[2]:
                row[2].format(*[""] * groups)
        except (re.error, IndexError, KeyError) as e:
            raise ValueError(f"roles[{i}]: {e}") from None
        out.append((row[0], row[1], row[2]))
    return tuple(out)


def _gestures(g) -> dict:
    if not isinstance(g, dict) or not all(isinstance(v, str) and v for v in g.values()):
        raise ValueError("issue_gestures: {gesture: dept} expected")
    return dict(g)


def _proofs(doc) -> Tuple[Proof, ...]:
    if not isinstance(doc, dict) or doc.get("version") != 1 or not isinstance(doc.get("types"), list):
        raise ValueError("proofs: version 1 with types expected")
    out = []
    for t in doc["types"]:
        if not isinstance(t, dict) or not isinstance(t.get("id"), str):
            raise ValueError("proofs.types: an id expected")
        out.append(Proof(t["id"], t.get("label", ""), tuple(t.get("for", ())), t.get("when", ""), t.get("how", ""),
                         bool(t.get("required", False)), bool(t.get("axes", False)),
                         tuple(t.get("required_kinds", ()))))
    return tuple(out)
