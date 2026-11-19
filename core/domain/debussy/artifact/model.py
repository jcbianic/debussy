"""model: the words and the pure rules of the module Artefact (ADR 0060). Nothing here touches a file, a process or the ledger.

An **artifact** is a file or a link deposited on something it is told of only as an opaque owner, of a **type** whoever declares
the types gives it (`ArtifactType`: its id, label, category, **form**, whether it is optional or interactive, its axes). A form is one
of `FORMS`: a file shown as it is, a **questionnaire** (questions, each with its options), a **link** (an https address), **captures**
(screenshots, each a `Shot` of a key, a side and a config) or a **prototype** (one HTML page). What one deposit holds is a `Deposit`;
each form is checked once, when it is deposited, by the rules below (`questionnaire`, `manifest` and `configured`, `prototype`,
`is_image`, `checked_url`), which `Artifacts.prepare` picks by form. `applicable` says which questions of a questionnaire are asked,
given the options chosen; `versions`, how an owner's artifacts make versions of each type, and `shelves`, how they are shown, by
category and type."""

from __future__ import annotations

import json
import re
import tomllib
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol
from urllib.parse import urlsplit

from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, invalid
from debussy.kernel.text import TITLE_MAX, checked_title

FORMS = ("file", "questionnaire", "link", "captures", "prototype")  # an artifact type's `form`
INTERACTIVES = ("never", "optional", "always")  # an artifact type's `interactive`: whether a deposit of it may suspend the verdict
AXES_MAX = 4  # the most axes a captures artifact declares
AXIS_VALUES_MAX = 12  # the most values an axis has
URL_MAX = 2000  # the longest address of a link


@dataclass(frozen=True)
class ArtifactType:
    """A type of artifact as its declarant gives it."""

    id: str
    label: str
    group: str = ""  # the category it is filed under, with the others of the same group; empty: none
    form: str = "file"  # FORMS: a file shown as it is, a questionnaire answered question by question, a link, captures (screenshots), or a prototype (one HTML page, played apart)
    optional: bool = False  # its owner may never carry it: it is shown from its first deposit, and nothing may require it
    interactive: str = "never"  # INTERACTIVES: "always" suspends the verdict at each deposit, "optional" when deposited with the flag
    description: str = ""  # what it must hold, in a few lines of free text: told to whoever deposits it when it is asked for
    axes: tuple[tuple[str, tuple[str, ...]], ...] = ()  # captures only: the axes a capture's config gives a value on, each with its values
    default: tuple[
        tuple[str, str], ...
    ] = ()  # captures only: the value of each axis a capture takes when it names none; empty: the first of each axis
    skill: str = (
        ""  # the recipe (ADR 0067): the name of the skill that knows how to produce and deposit this type; told to whoever deposits it
    )

    @property
    def reference(self) -> str:
        """The config of reference of a captures type, canonical (`axis=value,…`): the one a capture with no config is taken in, the one
        a page opens on. The declared default, an axis it leaves out on its first value; empty: no axis."""
        given = dict(self.default)
        return ",".join(f"{a}={given.get(a, v[0])}" for a, v in sorted(self.axes))


@dataclass(frozen=True)
class Question:
    """A question of a questionnaire: its id (a word), its text, its options (id, label), and what may come with it: its context, its
    background (the wider context, Markdown, folded in the console), the option whoever deposits it recommends and why, and the option of an earlier question it follows (`after`: (question, option); it is
    asked only when that option was chosen)."""

    id: str
    text: str
    options: tuple[tuple[str, str], ...]
    context: str = ""
    recommend: str = ""
    why: str = ""
    after: tuple[str, str] | None = None
    background: str = ""

    def option(self, id: str) -> str | None:
        """The label of the option `id`, or None."""
        return next((label for o, label in self.options if o == id), None)


@dataclass(frozen=True)
class Proof:
    """A key of a proof plan: what a capture proves (a screen), what to expect of it, and the configs it is asked in (each canonical,
    `axis=value,…` by axis name; empty: the plan has no axes)."""

    id: str
    label: str
    expect: str
    configs: tuple[str, ...] = ("",)


@dataclass(frozen=True)
class Plan:
    """A proof plan, read from the manifest of a deposit: the axes a config varies on (each with its values) and the keys."""

    axes: tuple[tuple[str, tuple[str, ...]], ...] = ()
    keys: tuple[Proof, ...] = ()


@dataclass(frozen=True)
class Shot:
    """What makes a file a capture: the key it proves, its one-line description, its side (one of SIDES), and, optionally, its config
    (`axis=value,…`), what to expect of it, and the label of what it was taken from (`ref`: a branch, a commit; the commit of its
    version is `Deposit.commit`, given by the owner)."""

    key: str
    description: str
    side: str
    config: str = ""
    expect: str = ""
    ref: str = ""


@dataclass(frozen=True)
class Deposit:
    """What one deposit holds: its type (one its declarant gives), the name of its file where Debussy keeps it (empty for a link),
    its address when its type is a link, its questions when its type is a questionnaire, the capture it is when it is captures (read at
    the deposit; `plan`: the manifest's plan, on the lines from before), the `commit` the capture is tied to and its date `commit_at`
    (empty on a line from before), `set`, the token the files of one deposit share (empty on a line from before: it joins the
    version open, as it always did), and whether it is interactive: it suspends the verdict until it is answered."""

    type: str
    file: str
    questions: tuple[Question, ...] = ()
    set: str = ""
    url: str = ""
    plan: Plan | None = None
    shot: Shot | None = None
    interactive: bool = False
    commit: str = ""
    commit_at: str = ""


@dataclass(frozen=True)
class Artifact:
    """An artifact as its table keeps it (ADR 0060): its place, the place of its line in its owner's journal, which is also how it is
    known; when and by whom it was deposited, the name it was deposited with (a link's title), what it holds, and the place of the line
    that pruned its file (0: kept)."""

    place: int
    at: str
    actor: Caller
    name: str
    deposit: Deposit
    pruned: int = 0


@dataclass(frozen=True)
class Version:
    """A version of a type of artifact: its artifacts, in order, and the place of the last seal that closed it (0: still open)."""

    artifacts: tuple[Artifact, ...]
    closed: int = 0


def versions(held: Iterable[Artifact], seals: Mapping[int, Collection[str]]) -> dict[str, list[Version]]:
    """The versions of each type its owner holds, in order. Artifacts and seals (a place, and the types it closes) are of one sequence,
    the places of the owner's journal, so a version closes where its owner says. A version is closed by a seal on its type; captures tied
    to a commit open a new one at a new commit (two deposits at one commit are one version); any other deposit joins the open version
    when it shares the token of the last (one from before the tokens has none: it joins, as it always did). A seal on a closed version
    closes it again, at its own place. The one rule the owner's page and its recap both count by."""
    found: dict[str, list[tuple[list[Artifact], int]]] = {}
    closed: dict[str, bool] = {}
    last: dict[str, tuple[str, str]] = {}  # the token and the commit of a type's last deposit
    events: list[tuple[int, Artifact | Collection[str]]] = [(a.place, a) for a in held] + list(seals.items())
    for place, x in sorted(events, key=lambda e: e[0]):
        if isinstance(x, Artifact):
            d, t = x.deposit, x.deposit.type
            token, commit = last.get(t, ("", ""))
            if closed.get(t, True) or (d.commit and d.commit != commit) or (not d.commit and d.set and d.set != token):
                found.setdefault(t, []).append(([], 0))
                closed[t] = False
            last[t] = (d.set, d.commit)
            found[t][-1][0].append(x)
        else:
            for t in x:
                if found.get(t):
                    found[t][-1] = (found[t][-1][0], place)
                    closed[t] = True
    return {t: [Version(tuple(a), c) for a, c in vs] for t, vs in found.items()}


class Declared(Protocol):
    """A type of artifact as its declarant gives it, whatever carries it (an `ArtifactType`, or a view of one): what a shelf reads."""

    @property
    def id(self) -> str: ...
    @property
    def group(self) -> str: ...
    @property
    def optional(self) -> bool: ...


def shelves(
    held: Iterable[Artifact], seals: Mapping[int, Collection[str]], declared: Sequence[Declared]
) -> dict[str, list[tuple[str, list[Version]]]]:
    """What an owner holds, by category (its type's `group`, in the order it first comes; empty: none) and type (the order `declared`
    gives; a type no longer declared after, in the order it came), each type with its `versions`: every type declared, even with
    nothing deposited, but an optional one, which comes with its first deposit; a category left with no type is omitted."""
    found = sorted(held, key=lambda a: a.place)
    shelved = versions(found, seals)
    known = {t.id: t for t in declared}
    seen = list(known)
    seen += [t for t in dict.fromkeys(a.deposit.type for a in found) if t not in known]
    out: dict[str, list[tuple[str, list[Version]]]] = {}
    for t in seen:
        a = known.get(t)
        if a and a.optional and not shelved.get(t):
            continue
        out.setdefault(a.group if a else "", []).append((t, shelved.get(t, [])))
    return out


def content(d: Deposit) -> str:
    """What only its form carries, as the table keeps it (JSON): a questionnaire's questions, a capture's shot, a plan from before."""
    found: dict[str, Any] = {}
    if d.questions:
        found["questions"] = [_question_data(q) for q in d.questions]
    if d.plan:
        found["plan"] = {
            "axes": {a: list(v) for a, v in d.plan.axes},
            "keys": [{"id": k.id, "label": k.label, "expect": k.expect, "configs": list(k.configs)} for k in d.plan.keys],
        }
    if d.shot:
        s = d.shot
        found["shot"] = {"key": s.key, "description": s.description, "side": s.side, "config": s.config, "expect": s.expect, "ref": s.ref}
    return json.dumps(found, ensure_ascii=False)


def held(type: str, file: str, url: str, token: str, interactive: bool, text: str, commit: str, commit_at: str) -> Deposit:
    """A deposit read back from its row: `text`, its `content`."""
    x = json.loads(text)
    plan = x.get("plan")
    shot = x.get("shot")
    return Deposit(
        type=type,
        file=file,
        questions=tuple(_question_of(q) for q in x.get("questions", ())),
        set=token,
        url=url,
        plan=Plan(
            tuple((a, tuple(v)) for a, v in plan["axes"].items()),
            tuple(Proof(k["id"], k["label"], k["expect"], tuple(k["configs"])) for k in plan["keys"]),
        )
        if plan
        else None,
        shot=Shot(shot["key"], shot["description"], shot["side"], shot["config"], shot["expect"], shot["ref"]) if shot else None,
        interactive=interactive,
        commit=commit,
        commit_at=commit_at,
    )


def _question_data(q: Question) -> dict[str, Any]:
    return {
        "id": q.id,
        "text": q.text,
        "options": [list(o) for o in q.options],
        "context": q.context,
        "recommend": q.recommend,
        "why": q.why,
        "after": list(q.after) if q.after else None,
        "background": q.background,
    }


def _question_of(x: dict[str, Any]) -> Question:
    options = tuple((str(o), str(label)) for o, label in x["options"])
    after = x.get("after")
    return Question(
        x["id"],
        x["text"],
        options,
        x.get("context", ""),
        x.get("recommend", ""),
        x.get("why", ""),
        (after[0], after[1]) if after else None,
        background=x.get("background", ""),
    )


# ---------------------------------------------------------------------------------------------------------------- the forms' rules

TEXT_MAX = 300  # a question's text, a capture's `expect`: one line
QUESTIONS_MAX = 20
CONTEXT_MAX = 600  # a question's context: its description, always shown under its title, 2 to 3 lines
BACKGROUND_MAX = 4000  # a question's background: the wider context, Markdown, folded under its description
SIDES = ("before", "after")
_REF = re.compile(r"[A-Za-z0-9._/@+-]{1,100}")
_IMAGES = (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff", b"GIF87a", b"GIF89a")  # what an image starts with (WebP: RIFF…WEBP, below)
_NUMBERED = re.compile(
    r"\s*[A-Za-z]{0,2}\d{1,2}\s*[.):\u2013-]"
)  # « Q1. », « 2) », « S1 - » (and its en dash): a title that reads only next to another
_WORD = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")


def questionnaire(text: str) -> tuple[Question, ...]:
    """The questions of a questionnaire's file, checked whole (a mistake is refused with its place): TOML, a `[[questions]]` table per
    question, each with `id` (a word), `text` (one line), `context` (`CONTEXT_MAX` characters at most, not blank), `options` (two at
    least, `{ id, label }`), and, optionally, `background` (Markdown, `BACKGROUND_MAX` characters at most), `recommend` (one of its options), `why`, and
    `after = { question, option }` (an option of an earlier question: it is asked only when that one was
    chosen)."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise invalid("QUESTIONNAIRE", f"un questionnaire est un fichier TOML : {e}") from None
    if set(data) - {"questions"}:
        raise invalid("QUESTIONNAIRE", f"clé inconnue {sorted(set(data) - {'questions'})[0]!r} (connue : questions)")
    raw = data.get("questions")
    if not isinstance(raw, list) or not raw or not all(isinstance(q, dict) for q in raw):
        raise invalid("QUESTIONNAIRE", "un questionnaire pose au moins une question ([[questions]])")
    if len(raw) > QUESTIONS_MAX:
        raise invalid("QUESTIONNAIRE", f"{QUESTIONS_MAX} questions au plus, pas {len(raw)}")
    found = tuple(_question(q, f"questions[{i}]") for i, q in enumerate(raw))
    ids = [q.id for q in found]
    if twice := sorted({x for x in ids if ids.count(x) > 1}):
        raise invalid("QUESTIONNAIRE", f"questions : {twice[0]} est posée deux fois")
    for i, q in enumerate(found):
        if q.after:
            _checked_after(q, found, i)
    return found


def _checked_after(q: Question, found: tuple[Question, ...], i: int) -> None:
    """A condition names an earlier question and one of its options: a question after itself or a later one is refused, so no cycle."""
    at = f"questions[{i}].after"
    parent, option = q.after or ("", "")
    names = [x.id for x in found]
    if parent not in names:
        raise invalid("QUESTIONNAIRE", f"{at}.question : {parent} n'existe pas ({', '.join(names)})")
    if parent == q.id:
        raise invalid("QUESTIONNAIRE", f"{at}.question : {parent} ne peut pas dépendre d'elle-même")
    if names.index(parent) > i:
        raise invalid("QUESTIONNAIRE", f"{at}.question : {parent} vient après, une condition porte sur une question d'avant")
    if found[names.index(parent)].option(option) is None:
        raise invalid("QUESTIONNAIRE", f"{at}.option : {option} n'est pas une option de {parent}")


def applicable(questions: Sequence[Question], chosen: Mapping[str, str]) -> list[Question]:
    """The questions that are asked, in order, given the option chosen for each question (`chosen`: question id → option id; a question
    with no entry or a free answer has none): one that follows an option is asked only when that question is asked and chose it."""
    asked: list[Question] = []
    for q in questions:
        if q.after is None or (any(a.id == q.after[0] for a in asked) and chosen.get(q.after[0]) == q.after[1]):
            asked.append(q)
    return asked


def _question(q: dict[str, Any], at: str) -> Question:
    def bad(where: str, why: str) -> DomainError:
        return invalid("QUESTIONNAIRE", f"{at}.{where} : {why}")

    if unknown := sorted(set(q) - {"id", "text", "options", "context", "background", "recommend", "why", "after"}):
        raise bad(unknown[0], "clé inconnue (connues : after, background, context, id, options, recommend, text, why)")
    id = q.get("id")
    if not isinstance(id, str) or not _WORD.fullmatch(id):
        raise bad("id", f"un mot est attendu (minuscules, chiffres, _ -), pas {id!r}")
    text = q.get("text")
    if not isinstance(text, str) or not text.strip() or "\n" in text.strip() or len(text) > TEXT_MAX:
        raise bad("text", f"une ligne, {TEXT_MAX} caractères au plus")
    if _NUMBERED.match(text):
        raise bad("text", "pas de numéro en tête (« Q1. », « 2) ») : le titre se lit seul")
    options = q.get("options")
    if not isinstance(options, list) or len(options) < 2 or not all(isinstance(o, dict) for o in options):
        raise bad("options", 'deux options au moins, { id = "…", label = "…" }')
    pairs: list[tuple[str, str]] = []
    for i, o in enumerate(options):
        oid, label = o.get("id"), o.get("label")
        if (
            set(o) - {"id", "label"}
            or not isinstance(oid, str)
            or not _WORD.fullmatch(oid)
            or not isinstance(label, str)
            or not label.strip()
        ):
            raise bad(f"options[{i}]", '{ id = "<un mot>", label = "<un texte>" }')
        pairs.append((oid, label.strip()))
    if len({p[0] for p in pairs}) < len(pairs):
        raise bad("options", "deux options ont le même id")
    extra = {k: q.get(k, "") for k in ("context", "background", "recommend", "why")}
    for k, v in extra.items():
        if not isinstance(v, str):
            raise bad(k, "un texte est attendu")
    if extra["recommend"] and extra["recommend"] not in {p[0] for p in pairs}:
        raise bad("recommend", f"{extra['recommend']!r} n'est pas une de ses options")
    if not extra["context"].strip() or len(extra["context"].strip()) > CONTEXT_MAX:
        raise bad(
            "context",
            f"obligatoire, {CONTEXT_MAX} caractères au plus : 2 à 3 lignes qui disent ce qui est demandé et ce qu'engage chaque option",
        )
    if len(extra["background"].strip()) > BACKGROUND_MAX:
        raise bad("background", f"{BACKGROUND_MAX} caractères au plus")
    after = q.get("after")
    cond: tuple[str, str] | None = None
    if after is not None:
        if not isinstance(after, dict) or set(after) != {"question", "option"} or not all(isinstance(v, str) and v for v in after.values()):
            raise bad("after", '{ question = "<id>", option = "<id>" }')
        cond = (after["question"], after["option"])
    return Question(
        id,
        text.strip(),
        tuple(pairs),
        extra["context"].strip(),
        extra["recommend"],
        extra["why"].strip(),
        cond,
        background=extra["background"].strip(),
    )


PROTOTYPE_MAX = 200_000  # bytes: a page with everything inline, no library


def prototype(name: str, data: bytes) -> None:
    """A prototype's file is checked: an HTML page (`.html`), UTF-8, `PROTOTYPE_MAX` bytes at most. Refused with its place otherwise."""
    if not name.lower().endswith(".html"):
        raise invalid("PROTOTYPE", f"{name} : un prototype est un fichier .html")
    if len(data) > PROTOTYPE_MAX:
        raise invalid(
            "PROTOTYPE", f"{name} : un prototype fait {PROTOTYPE_MAX // 1000} Ko au plus (tout est dedans : script, style, images)"
        )
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        raise invalid("PROTOTYPE", f"{name} : un prototype est en UTF-8") from None


def is_image(head: bytes) -> bool:
    """Whether a file that starts with `head` (twelve bytes) is a PNG, a JPEG, a GIF or a WebP."""
    return head.startswith(_IMAGES) or (head[:4] == b"RIFF" and head[8:12] == b"WEBP")


def manifest(text: str, files: Sequence[str]) -> tuple[str, tuple[tuple[str, Shot], ...]]:
    """The commit the captures were taken at and the captures a manifest describes, by the name of their file, checked whole (a
    mistake is refused with its place) against the names of the files deposited with it: TOML with, optionally, a `commit` (declared
    by whoever deposits, never read: empty, each deposit is its own version) and a `[[shots]]` table per image (`file`, one of the
    files; `key`, a word; `description`, one line; `side`, before or after; optionally `config`, `expect`, `ref`). Every file is a
    capture; the keys are born of the captures, the axes are those its type declares."""

    def bad(where: str, why: str) -> DomainError:
        return invalid("PLAN", f"{where} : {why}" if where else why)

    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise invalid("PLAN", f"un manifeste de captures est un fichier TOML : {e}") from None
    if old := sorted(set(data) & {"axes", "keys"}):
        raise bad(old[0], "plus déclaré ici : les clés naissent des captures, les axes sont ceux de la déclaration du type")
    if unknown := sorted(set(data) - {"commit", "shots"}):
        raise bad("", f"clé inconnue {unknown[0]!r} (connues : commit, shots)")
    commit = data.get("commit", "")
    if not isinstance(commit, str) or (commit and not _REF.fullmatch(commit)):
        raise invalid("COMMIT", "commit : le commit où les captures sont prises, sans espace, 100 caractères au plus")
    raw = data.get("shots", [])
    if not isinstance(raw, list) or not all(isinstance(x, dict) for x in raw):
        raise bad("shots", "une liste de tables est attendue ([[shots]])")
    if not raw:
        raise invalid("SHOT", "un manifeste sans capture ne dit rien : un [[shots]] par image")
    shots = tuple(_shot(x, f"shots[{i}]", files) for i, x in enumerate(raw))
    named = [f for f, _ in shots]
    if twice := sorted({x for x in named if named.count(x) > 1}):
        raise bad("shots", f"le fichier {twice[0]} est décrit deux fois")
    if loose := [f for f in files if f not in named]:
        raise bad(
            "shots", f"le fichier {loose[0]} n'est décrit par aucune capture : un dépôt de captures n'a que des captures et son manifeste"
        )
    return commit, shots


def _shot(x: dict[str, Any], at: str, files: Sequence[str]) -> tuple[str, Shot]:
    def bad(where: str, code: str, why: str) -> DomainError:
        return invalid(code, f"{at}.{where} : {why}")

    if unknown := sorted(set(x) - {"file", "key", "description", "side", "config", "expect", "ref"}):
        raise bad(unknown[0], "PLAN", "clé inconnue (connues : config, description, expect, file, key, ref, side)")
    got = {k: x.get(k, "") for k in ("file", "key", "description", "side", "config", "expect", "ref")}
    if not all(isinstance(v, str) for v in got.values()):
        raise bad("file", "PLAN", "des textes sont attendus")
    if got["file"] not in files:
        raise bad("file", "SHOT", f"{got['file']!r} n'est pas un des fichiers déposés : {', '.join(files)}")
    if not _WORD.fullmatch(got["key"]):
        raise bad("key", "KEY", f"un mot est attendu (minuscules, chiffres, _ -), pas {got['key']!r}")
    try:
        description = checked_title(got["description"], required=True)
    except DomainError:
        raise bad("description", "DESCRIPTION", f"une ligne, {TITLE_MAX} caractères au plus, ce que la capture montre") from None
    if got["side"] not in SIDES:
        raise bad("side", "SIDE", f"avant ou après, pas {got['side']!r} : {' ou '.join(SIDES)}")
    expect = got["expect"].strip()
    if "\n" in expect or len(expect) > TEXT_MAX:
        raise bad("expect", "EXPECT", f"une ligne, {TEXT_MAX} caractères au plus")
    try:
        cfg = config(got["config"])
    except DomainError as e:
        raise bad("config", e.code, e.why) from None
    if got["ref"] and not _REF.fullmatch(got["ref"]):
        raise bad("ref", "REF", "le commit ou la branche dont la capture est tirée, sans espace, 100 caractères au plus")
    return got["file"], Shot(got["key"], description, got["side"], cfg, expect, got["ref"])


def configured(shots: Sequence[tuple[str, Shot]], axes: Mapping[str, Sequence[str]]) -> None:
    """Every capture's config checked against the axes its type declares, or refused (`CONFIG`) with what is allowed: a capture
    may carry none; one that does gives a value for each axis, none for an axis or a value undeclared (no axis declared, no config)."""
    for file, s in shots:
        if not s.config:
            continue
        given = dict(p.split("=", 1) for p in s.config.split(","))
        if not axes:
            raise invalid("CONFIG", f"{file} : le type ne déclare aucun axe pour cet artefact, une capture n'y a pas de config")
        allowed = "; ".join(f"{a} ({', '.join(v)})" for a, v in axes.items())
        if bad := [f"{a}={v}" for a, v in given.items() if v not in axes.get(a, ())]:
            raise invalid("CONFIG", f"{file} : {bad[0]} n'est pas permis ; permis : {allowed}")
        if missing := [a for a in axes if a not in given]:
            raise invalid(
                "CONFIG", f"{file} : la config donne une valeur pour chaque axe, il manque {', '.join(missing)} ; permis : {allowed}"
            )


def config(text: str) -> str:
    """A config in its canonical form (`axis=value,…`, by axis name, each a word), or refused; empty: a capture with no axis."""
    pairs = [p.strip().split("=", 1) for p in text.split(",") if p.strip()]
    given = {a.strip(): v.strip() for a, v in (p for p in pairs if len(p) == 2)}
    if len(given) != len(pairs) or not all(_WORD.fullmatch(x) for x in (*given, *given.values())):
        raise invalid("CONFIG", f"une config est `axe=valeur,…`, des mots (minuscules, chiffres, _ -), pas {text!r}")
    return ",".join(f"{a}={given[a]}" for a in sorted(given))


def checked_url(text: str) -> str:
    """A link's address, trimmed, or refused: https, no blank in it, `URL_MAX` characters at most."""
    url = text.strip()
    try:
        ok = urlsplit(url).scheme == "https" and bool(urlsplit(url).netloc) and not any(c.isspace() for c in url)
    except ValueError:
        ok = False
    if not ok or len(url) > URL_MAX:
        raise invalid("URL", f"une adresse https d'au plus {URL_MAX} caractères, sans espace")
    return url
