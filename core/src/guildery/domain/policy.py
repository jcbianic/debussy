"""policy: what a session works on and with which model: its item, its model, its proofs.

Pure: the caller reads core/etc/model-policy.json, core/etc/workflows.json and
core/etc/proofs.json once, parses them, and builds a `Policy` with `Policy.from_docs`.
Rules (one copy, here):
  model_for(role)    the model-policy.json entry whose key equals the role or is a
                     `<key>-` prefix of it, the longest key winning; None when none.
  item_for(role)     the item of a session record without a scope: the first
                     `roles` row [regex, item] whose regex matches the start of the role
                     (its {0}, {1} groups filled); None when none.
  proofs_for(kind)   the proofs of a context (`for`: product, amélioration, release,
                     notes), or, for an improvement card's kind (ux...), those it owes
                     whatever its framing (`required_kinds`).
core/etc/proofs.json is the source: bin/console's built-in copy (PROOFS_BUILTIN)
differs on four fields and is not used here.
"""
import re
from dataclasses import dataclass
from typing import Mapping, Optional, Tuple



@dataclass(frozen=True)
class Model:
    """A model-policy.json entry, every field optional: model (scout | default | slow), effort, `skill` (the name of a
    folder of .claude/skills/: validated here, applied by no launch) and `enabled` (False: the role does not start)."""
    model: Optional[str] = None
    effort: Optional[str] = None
    skill: Optional[str] = None
    enabled: Optional[bool] = None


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

    def __init__(self, models: Mapping[str, Model], roles: tuple, proofs: Tuple[Proof, ...]):
        self._models = dict(models)
        self._roles = roles
        self._proofs = proofs

    @classmethod
    def from_docs(cls, workflows: Mapping, model_policy: Optional[Mapping] = None,
                  proofs: Optional[Mapping] = None) -> "Policy":
        """model_policy and proofs left out: no model entry, no proof (a caller that needs only workflows)."""
        if not isinstance(workflows, Mapping) or workflows.get("version") != 1:
            raise ValueError("workflows: version 1 expected")
        return cls(_models(model_policy or {}), _roles(workflows), _proofs(proofs) if proofs is not None else ())

    def model_for(self, role: str) -> Optional[Model]:
        keys = [k for k in self._models if role == k or role.startswith(k + "-")]
        return self._models[max(keys, key=len)] if keys else None

    def entries(self) -> dict:
        """The model-policy.json entries by key, in file order (`_doc` and the other `_` keys left out)."""
        return dict(self._models)

    def item_for(self, role: str) -> Optional[str]:
        return next((tpl.format(*m.groups()) for rx, tpl in self._roles if (m := re.match(rx, role))), None)

    def proofs_for(self, kind: str) -> Tuple[Proof, ...]:
        context = tuple(p for p in self._proofs if kind in p.for_)
        return context or tuple(p for p in self._proofs if kind in p.required_kinds)


# ---------------------------------------------------------------- parsing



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




def _roles(w) -> tuple:
    rows = w.get("roles")
    if not isinstance(rows, list):
        raise ValueError("roles: a list expected")
    out = []
    for i, row in enumerate(rows):
        if not (isinstance(row, list) and len(row) == 2 and isinstance(row[0], str) and isinstance(row[1], str) and row[1]):
            raise ValueError(f"roles[{i}]: [regex, item] expected")
        try:
            groups = re.compile(row[0]).groups
            row[1].format(*[""] * groups)
        except (re.error, IndexError, KeyError) as e:
            raise ValueError(f"roles[{i}]: {e}") from None
        out.append((row[0], row[1]))
    return tuple(out)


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
