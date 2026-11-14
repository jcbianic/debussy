"""The module Artefact (ADR 0060): what may be deposited, in which form, checked once. A module of the domain, not a brick: it knows
what an artifact is deposited on only as an opaque owner, and is reached by those that hold artifacts and by those that declare their
types (who read the vocabulary: `FORMS`, `INTERACTIVES`, the axes' bounds, `ArtifactType`).

    from debussy.artifact import ArtifactType, Deposit, questionnaire
    questionnaire(text)            # the questions of a questionnaire's file, checked whole
    manifest(text, names)          # the captures a manifest describes; `configured(shots, axes)` checks their configs
    prototype(name, head)          # a prototype's page checked: .html, UTF-8, `PROTOTYPE_MAX` bytes at most
    is_image(head)                 # whether a file starts as a PNG, a JPEG, a GIF or a WebP
    checked_url(text)              # a link's address, https
    applicable(questions, chosen)  # the questions asked, given the options chosen
    versions(held, seals)          # the versions of each type, closed where the owner's seals say: one rule for a page and a recap

    artifacts = Artifacts(ledger)  # its table, `artifacts` (SCHEMA_V1): a row per deposit, by owner and place
    artifacts.add("ticket:12", place, at, actor, name, deposit)  # in the owner's transaction, with its line
    artifacts.of("ticket:12")      # what it holds, by place
    artifacts.prune("ticket:12", places, at)  # those files gone, said by the owner's line at `at`, in its transaction"""

from debussy.artifact.model import (
    AXES_MAX,
    AXIS_VALUES_MAX,
    FORMS,
    INTERACTIVES,
    PROTOTYPE_MAX,
    Artifact,
    ArtifactType,
    Deposit,
    Plan,
    Proof,
    Question,
    Shot,
    Version,
    applicable,
    checked_url,
    configured,
    is_image,
    manifest,
    prototype,
    questionnaire,
    versions,
)
from debussy.artifact.service import Artifacts
from debussy.artifact.store import SCHEMA_V1

__all__ = [
    "AXES_MAX",
    "AXIS_VALUES_MAX",
    "FORMS",
    "INTERACTIVES",
    "PROTOTYPE_MAX",
    "SCHEMA_V1",
    "Artifact",
    "ArtifactType",
    "Artifacts",
    "Deposit",
    "Plan",
    "Proof",
    "Question",
    "Shot",
    "Version",
    "applicable",
    "checked_url",
    "configured",
    "is_image",
    "manifest",
    "prototype",
    "questionnaire",
    "versions",
]
