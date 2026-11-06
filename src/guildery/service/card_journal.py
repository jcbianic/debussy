"""card_journal: the journal of an orchestrated card (memory/log/cards/<id>.jsonl), the one place that writes it.

An orchestrated card is run by one session (card-<id>) that talks to the Director through this journal: one JSON line
per word, appended, never rewritten (the rules of a line, of the fold and of the refusals: guildery.domain.card_log;
of a framing: guildery.domain.framing). This module does the I/O around those rules and nothing else:

    journal = CardJournal.for_tree(code_root)
    journal.record("a1", "armed", sender="engine", mode="orchestrated", idea="…", context="")
    journal.record("a1", "say", type="update", text="…")      # the line written
    journal.frame("a1", doc)                                  # memory/log/proposals/a1.json, the path
    journal.build("a1")                                       # the worktree .worktrees/improve-a1, the path
    journal.proof("a1", "/tmp/note.md", note=True)            # bridge/review/improve-a1.md, the path
    journal.thread("a1")                                      # the lines, oldest first
    journal.journals()                                        # {card id: Journal}, folded, for the board

Public interface: CardJournal with journals, thread, record, frame, build, proof; workspace(home, settings, card id, context), where a card
is built (repo root, base, branch, worktree). A refusal that wrote nothing is a
CardRefused whose `code` is the exit code of `bin/guildery card`: 1 unknown card, 2 invalid (`lines` lists the faults),
3 refused (the card's state, a switch, a card that is not orchestrated), 4 unavailable (the disk or git failed).

State is written under the home's state (GUILDERY_HOME), under the lock runtime/cards/<id>.lock: the guards read the
journal again inside it, so two writers never both pass a guard the other just closed. Readers take no lock: a line cut
short is skipped when the journal is folded. Each write is a `card.<kind>` event.
"""
from __future__ import annotations

import json
import os
import re
from collections.abc import Callable, Mapping
from datetime import datetime
from pathlib import Path

from ..domain import card_log, framing
from ..domain.card_log import Journal
from ..domain.moment import PARIS
from ..repository.git import Git, GitError
from ..repository.settings import Settings
from ..repository.state_store import StateStore
from .custody import Custody
from .switches import Switches, supervisor_caller

CARDS_DIR = "memory/log/cards"
LOCKS_DIR = "runtime/cards"
PROPOSALS_DIR = "memory/log/proposals"
REVIEW_DIR = "bridge/review"
ID = card_log.CARD_ID
DELIVERABLE_KINDS = {".webm": "video", ".mp4": "video", ".png": "image", ".jpg": "image", ".jpeg": "image",
                     ".gif": "image", ".webp": "image", ".md": "md"}   # what bridge/review serves of a card's proof
PROOF_SUFFIXES = (*DELIVERABLE_KINDS, ".txt")
SESSIONS_DIR = "runtime/sessions"
SESSION_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,159}")
_VERB_OF = {"answer": "answer", "say": "say", "phase": "phase", "blocked": "blocked", "proof": "proof", "build": "build", "ready": "ready",
            "frame": "frame", "note": "note", "child": "split"}
_SENDER = {"armed": "engine", "run": "engine", "answer": "director", "note": "taskmaster", "child": "engine"}   # who writes these lines; every other line is the orchestrator's
_EVENT_FIELDS = {"armed": ("mode",), "say": ("type",), "phase": ("label",), "answer": ("verdict", "question"), "ask": ("id", "topic"),
                 "frame": ("title",), "proof": ("note",), "build": ("branch",), "blocked": ("why",), "note": ("topic", "by"), "child": ("id",),
                 "run": ("event", "run"), "agent": ("role", "state"), "check": ("what", "ok")}


def _in_custody(home: Path, store: StateStore, instance: str, cid: str) -> bool:
    """Whether the card `cid` is in the custody of the task-master `instance` (the registry runtime/supervision/tm/)."""
    return Custody(home, store).holder(cid) == instance


def _session_signer(home: Path, store: StateStore, environ: Mapping[str, str]) -> Callable[[str], str | None]:
    """The signer of the calling session (GUILDERY_SESSION_ID, its record runtime/sessions/<id>.json): `boardmaster` for the Board
    Master, the instance for a task-master that has the card in custody, else None (the note is refused)."""
    sid = environ.get("GUILDERY_SESSION_ID") or ""

    def sign(cid: str) -> str | None:
        if not SESSION_ID.fullmatch(sid):
            return None
        rec = store.read(f"{SESSIONS_DIR}/{sid}.json")
        role = rec.get("role") if isinstance(rec, dict) else None
        if role == "boardmaster":
            return "boardmaster"
        if isinstance(role, str) and role.startswith("tm-") and _in_custody(home, store, role, cid):
            return role
        return None

    return sign


class CardRefused(Exception):
    """A request refused before anything was written. `code`: 1 unknown card, 2 invalid, 3 refused, 4 unavailable;
    `lines`: the faults of an invalid one, `<field>: <what>`."""

    def __init__(self, code: int, message: str, lines: tuple[str, ...] = ()):
        super().__init__(message)
        self.code, self.lines = code, tuple(lines)


def workspace(home: Path | str, settings: Settings, card_id: str, context: str) -> tuple[Path, str, str, Path]:
    """Where a card is built: (repo root, base, branch, worktree). A self card (context '') is the home on `main`, branch and worktree
    improve-<id> under .worktrees/. A card of a context is the clone its `$INSTANCE_DIR/contexts/<context>.json` names (`repo.clone`, `~`
    expanded, a folder holding a .git), from `branches.from`, branch <id>, worktree <clone>/.claude/worktrees/<id>.
    CardRefused 4: an unknown or unreadable context, a missing clone."""
    home = Path(home)
    if not context:
        slug = f"improve-{card_id}"
        return home, "main", slug, home / ".worktrees" / slug
    file = Path(settings.get("INSTANCE_DIR") or home) / "contexts" / f"{context}.json"
    try:
        doc = json.loads(file.read_text())
    except (OSError, ValueError) as e:
        raise CardRefused(4, f"contexte inconnu: {context}") from e
    repo = doc.get("repo") if isinstance(doc, dict) else None
    raw = repo.get("clone") if isinstance(repo, dict) else None
    clone = Path(os.path.expanduser(raw)) if isinstance(raw, str) and raw.strip() else None
    if clone is None or not (clone / ".git").exists():
        raise CardRefused(4, f"clone manquant: {clone or ''}")
    branches = doc.get("branches")
    base = branches.get("from") if isinstance(branches, dict) else None
    if not isinstance(base, str) or not base.strip():
        raise CardRefused(4, f"base manquante: {context} (branches.from)")
    return clone, base, card_id, clone / ".claude" / "worktrees" / card_id


class CardJournal:
    """`home`: the state's root (GUILDERY_HOME), `store` its files, `settings` guildery.conf, `git` its checkout (the worktree of a
    build); `clock()` the aware now (default: Paris); `signer(card id)` the name a supervisor `note` is signed with (its `by`), None
    when the caller may not write one (default: no signer, every note refused)."""

    def __init__(self, home: Path | str, store: StateStore, settings: Settings, git: Git, *, clock: Callable[[], datetime] | None = None,
                 signer: Callable[[str], str | None] | None = None, environ: Mapping[str, str] | None = None,
                 git_for: Callable[[Path], Git] = Git):
        """`environ`: the caller's environment (default: this process's): a supervisor's session writes no Director line.
        `git_for(checkout)`: the Git of the product's checkout (INKLYNE_DIR), where a context card is built."""
        self._home, self._store, self._git, self._git_for = Path(home), store, git, git_for
        self._signer = signer
        self._settings, self._environ = settings, environ
        self._switches = Switches(self._home, settings)
        self._clock = clock or (lambda: datetime.now(PARIS))
        self._folded: dict[Path, tuple[tuple[int, int], Journal]] = {}   # journal file -> (its mtime_ns and size, its fold)

    @classmethod
    def for_tree(cls, code_root: Path | str, environ: Mapping[str, str] | None = None) -> "CardJournal":
        """The service on the real adapters: guildery.conf of the tree `code_root`; the state is its GUILDERY_HOME (else the tree itself)."""
        env = dict(os.environ if environ is None else environ)
        code_root = Path(code_root)
        settings = Settings.load(code_root, env)
        state = Path(settings.get("GUILDERY_HOME") or code_root)
        store = StateStore(state)
        return cls(state, store, settings, Git(state), signer=_session_signer(state, store, env), environ=env)

    # ------------------------------------------------------------------ reading

    def journals(self) -> dict[str, Journal]:
        """Every armed card's journal, folded: {card id: Journal}. A journal is folded again only when its file changed."""
        out: dict[str, Journal] = {}
        root = self._home / CARDS_DIR
        for f in sorted(root.glob("*.jsonl")):
            try:
                st = f.stat()
            except OSError:
                continue
            sig = (st.st_mtime_ns, st.st_size)
            cached = self._folded.get(f)
            if cached is None or cached[0] != sig:
                cached = (sig, card_log.fold(self._lines(f)))
                self._folded[f] = cached
            if cached[1].mode:
                out[f.stem] = cached[1]
        return out

    def thread(self, card_id: str) -> list[dict]:
        """The card's journal, oldest first (the well-formed lines). CardRefused: 2 a bad id, 1 no such card, 3 not orchestrated.
        Reading is not held by operating/NO_IMPROVE."""
        self._ident(card_id)
        entries = self._entries(card_id)
        self._guard(card_log.fold(entries), "thread")
        return [e for e in entries if not card_log.entry_faults(e)]

    # ------------------------------------------------------------------ writing

    def record(self, card_id: str, kind: str, sender: str = "orchestrator", **fields) -> dict:
        """Add one line of `kind` from `sender` and return it. `armed` (the engine's) is the only line a new journal takes; the
        others need an armed orchestrated card and obey `card_log.refusal` (an `ask` with `validate` is a `validate`).
        An `armed`, a `run` or a `child` line is the engine's, an `answer` the Director's, a `note` the taskmaster's, every other the orchestrator's (else
        CardRefused 2); the orchestrator's and the taskmaster's are refused while operating/NO_IMPROVE holds. An `ask` without an `id`
        gets the first free `q<n>`. A `note` is signed by the journal (`by`, from the signer; a caller's `by` is 2), and refused (3)
        when the signer gives no name: no supervisor session, or a card outside its custody.
        A new `phase` line whose label is not in `card_log.PHASES` is refused (2): the old free labels only read."""
        return self._commit(card_id, kind, sender, fields)

    def frame(self, card_id: str, doc: dict) -> Path:
        """Put the card's framing `doc` (`proposals`: exactly one, `card_id`'s) in memory/log/proposals/<id>.json, `framed_at` the
        Paris day, `source` `director` unless it says; add the `frame` line; return the file. CardRefused 2 with the faults of the document."""
        rel = f"{PROPOSALS_DIR}/{card_id}.json"
        path = self._home / rel

        def check(_: Journal) -> None:
            if not isinstance(doc, dict):
                raise CardRefused(2, "invalid framing", ("proposals: exactly one proposal",))
            if faults := framing.card_faults(doc, card_id, self._theme_ids()):
                raise CardRefused(2, "invalid framing", tuple(faults))

        def write() -> None:
            self._store.write(path, doc | {"framed_at": self._clock().astimezone(PARIS).date().isoformat(),
                                           "source": doc.get("source") or "director"})

        p = doc.get("proposals") if isinstance(doc, dict) else None
        p = p[0] if isinstance(p, list) and len(p) == 1 and isinstance(p[0], dict) else {}
        qs = [q["id"] for q in p.get("questions") or [] if isinstance(q, dict) and isinstance(q.get("id"), str)] \
            if isinstance(p.get("questions"), list) else []
        title = p.get("title") if isinstance(p.get("title"), str) else ""
        self._commit(card_id, "frame", "orchestrator", {"file": rel, "title": title, "questions": qs}, precheck=check, effect=write)
        return path

    def build(self, card_id: str) -> Path:
        """The card's worktree, .worktrees/improve-<id> on the branch improve-<id> (made from main, or the branch as it is when
        it exists), once a Go is in the journal; add the `build` line; return the worktree. A context card (a wired context with a
        `branches.tag` and `pr_target`) is built in the product's checkout instead: $INKLYNE_DIR/.worktrees/<id>-<tag>-<title slug>,
        on that branch cut from origin/<pr_target> after a fetch (nothing pushed); CardRefused 3 when the context is not wired
        or lacks them, 4 when INKLYNE_DIR is not a folder. The `build` line then carries the absolute worktree."""
        self._ident(card_id)
        if ctx := card_log.fold(self._entries(card_id)).context:
            return self._build_product(card_id, ctx)
        slug = f"improve-{card_id}"
        path = self._home / ".worktrees" / slug
        self._commit(card_id, "build", "orchestrator", {"worktree": f".worktrees/{slug}", "branch": slug},
                     effect=lambda: self._git.worktree(path, slug, branch=True, base="main"))
        return path

    def _build_product(self, cid: str, ctx: str) -> Path:
        conf = self._store.read(Path(self._settings.get("INSTANCE_DIR") or self._home) / "contexts" / f"{ctx}.json") if ID.fullmatch(ctx) else None
        br = conf.get("branches") if isinstance(conf, dict) else None
        tag, target = (br.get("tag"), br.get("pr_target")) if isinstance(br, dict) else (None, None)
        if not isinstance(conf, dict) or conf.get("status") != "wired" or not (isinstance(tag, str) and tag and isinstance(target, str) and target):
            raise CardRefused(3, f"{ctx}: not a wired context with a branch tag and a pr_target")
        checkout = self._settings.get("INKLYNE_DIR")
        if not checkout or not Path(checkout).is_dir():
            raise CardRefused(4, f"unavailable: INKLYNE_DIR ({checkout or 'empty'}) is not a folder")
        title = self._proposal(cid).get("title")
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower() if isinstance(title, str) else "").strip("-")[:40].strip("-") or "card"
        branch = f"{cid}-{tag}-{slug}"
        path = Path(checkout) / ".worktrees" / branch
        git = self._git_for(Path(checkout))

        def make() -> None:
            git.fetch(target)
            git.worktree(path, branch, branch=True, base=f"origin/{target}")

        self._commit(cid, "build", "orchestrator", {"worktree": str(path), "branch": branch}, effect=make)
        return path

    def proof(self, card_id: str, source: Path | str, *, note: bool = False, caption: str = "") -> Path:
        """Deposit `source` as the card's proof in bridge/review (`note`: the note improve-<id>.md that bin/land and the board
        read, a .md; else improve-<id>-<name>), once a Go is in the journal; add the `proof` line; return the destination.
        CardRefused 2: no such file, a suffix that is not a deliverable or .txt, a note that is not .md."""
        src = Path(source)
        suffix = src.suffix.lower()
        name = f"improve-{card_id}.md" if note else f"improve-{card_id}-{self._safe(src.stem)}{suffix}"
        dest = self._home / REVIEW_DIR / name
        fields = {"file": f"{REVIEW_DIR}/{name}", "note": bool(note)} | ({"caption": caption.strip()} if caption.strip() else {})

        def check(_: Journal) -> None:
            if not src.is_file():
                raise CardRefused(2, f"{src}: no such file", ("file: not a file",))
            if suffix not in PROOF_SUFFIXES:
                raise CardRefused(2, f"{suffix or src.name}: not a proof", (f"file: one of {' '.join(PROOF_SUFFIXES)}",))
            if note and suffix != ".md":
                raise CardRefused(2, "a note is a .md", ("file: a note is a .md",))

        self._commit(card_id, "proof", "orchestrator", fields, precheck=check, effect=lambda: self._store.write(dest, src.read_bytes()))
        return dest

    # ------------------------------------------------------------------ internals

    def _commit(self, cid: str, kind: str, sender: str, fields: dict, *, precheck: Callable[[Journal], None] | None = None,
                effect: Callable[[], None] | None = None) -> dict:
        """The one write: guards, then (under the card's lock, the journal read again) refusal, `precheck`, the line's faults,
        `effect` (the file or the worktree the line speaks of), the append and its event."""
        self._ident(cid)
        if kind not in card_log.KINDS:
            raise CardRefused(2, f"kind: one of {'|'.join(card_log.KINDS)}", (f"kind: one of {'|'.join(card_log.KINDS)}",))
        if sender != _SENDER.get(kind, "orchestrator"):
            raise CardRefused(2, f"from: a {kind} line is the {_SENDER.get(kind, 'orchestrator')}'s", (f"from: {_SENDER.get(kind, 'orchestrator')}",))
        if kind == "note" and "by" in fields:
            raise CardRefused(2, "by: a note is signed by the journal", ("by: set by the journal from the calling session",))
        if sender == "director":
            who = supervisor_caller(self._home, os.environ if self._environ is None else self._environ, self._settings)
            if who:
                raise CardRefused(3, f"{who}: a supervisor never writes the Director's line ({kind})")
        if sender in ("orchestrator", "taskmaster") and self._switches.on("NO_IMPROVE"):
            raise CardRefused(3, self._switches.refusal("NO_IMPROVE"))
        try:
            with self._store.lock(f"{LOCKS_DIR}/{cid}.lock"):
                entries = self._entries(cid)
                j = card_log.fold(entries)
                if kind != "armed":
                    self._guard(j, self._verb(kind, fields), kind=kind, cid=cid, fields=fields)
                fields = {k: v.strip() if isinstance(v, str) else v for k, v in fields.items()}
                if kind == "note":
                    by = self._signer(cid) if self._signer else None
                    if not by:
                        raise CardRefused(3, "note: no supervisor session holds this card (task-master in custody, or the Board Master)")
                    fields["by"] = by
                if kind == "phase" and isinstance(fields.get("label"), str) and fields["label"] not in card_log.PHASES:
                    msg = f"label: one of {'|'.join(card_log.PHASES)}"
                    raise CardRefused(2, msg, (msg,))
                if kind == "ask" and not fields.get("id"):
                    fields["id"] = card_log.question_id(entries)
                if precheck:
                    precheck(j)
                entry = {"at": self._clock().astimezone(PARIS).isoformat(timespec="seconds"), "from": sender, "kind": kind, **fields}
                if faults := card_log.entry_faults(entry):
                    raise CardRefused(2, "invalid entry", tuple(faults))
                if effect:
                    effect()
                cut = "" if self._ends_clean(cid) else "\n"   # a line cut short stays its own, skipped by the fold
                self._store.append(self._file(cid), cut + json.dumps(entry, ensure_ascii=False) + "\n")
                extra = {k: entry[k] for k in _EVENT_FIELDS.get(kind, ()) if k in entry}
                self._store.log(f"card.{kind}", card=cid, **{"from": sender}, **extra)
                return entry
        except (OSError, GitError) as e:
            raise CardRefused(4, f"unavailable: {e}") from e

    @staticmethod
    def _verb(kind: str, fields: dict) -> str | None:
        if kind == "ask":
            return "validate" if fields.get("validate") is True else "ask"
        return _VERB_OF.get(kind)   # armed has no verb: the card must exist and be orchestrated

    def _guard(self, j: Journal, verb: str | None, *, kind: str = "", cid: str = "", fields: dict | None = None) -> None:
        extra = self._proof_facts(cid) if verb == "ready" else {}
        if verb == "answer":
            extra = {"question": str((fields or {}).get("question") or "").strip()}
        why = card_log.refusal(j, verb or "thread", **extra)
        if why:
            raise CardRefused(1 if why == "carte inconnue" else 3, why)

    def _proof_facts(self, cid: str) -> dict:
        """What `refusal('ready')` asks: whether the card's framing wants a proof (a `proof.types`, or kind ux: bin/land's rule) and
        whether its note bridge/review/improve-<id>.md is in the home."""
        p = self._proposal(cid)
        proof = p.get("proof")
        types = (proof.get("types") if isinstance(proof, dict) else None) or []
        needed = (len(types) > 0 if isinstance(types, (list, dict, str)) else False) or p.get("kind") == "ux"
        return {"proof_needed": needed, "proof_there": (self._home / REVIEW_DIR / f"improve-{cid}.md").is_file()}

    def _proposal(self, cid: str) -> dict:
        doc = self._store.read(f"{PROPOSALS_DIR}/{cid}.json")
        items = doc.get("proposals") if isinstance(doc, dict) else None
        return next((x for x in items if isinstance(x, dict) and x.get("id") == cid), {}) if isinstance(items, list) else {}

    def _theme_ids(self) -> set[str]:
        d = self._store.read("operating/improvement-themes.json")
        themes = d.get("themes") if isinstance(d, dict) and isinstance(d.get("themes"), list) else []
        return {t["id"] for t in themes if isinstance(t, dict) and isinstance(t.get("id"), str) and t["id"]}

    @staticmethod
    def _ident(cid: str) -> None:
        if not isinstance(cid, str) or not ID.fullmatch(cid):
            raise CardRefused(2, f"card id: not {ID.pattern}", (f"id: not {ID.pattern}",))

    @staticmethod
    def _safe(stem: str) -> str:
        return re.sub(r"[^a-z0-9._-]+", "-", stem.lower()).strip("-.") or "preuve"

    def _file(self, cid: str) -> Path:
        return self._home / CARDS_DIR / f"{cid}.jsonl"

    def _ends_clean(self, cid: str) -> bool:
        try:
            with open(self._file(cid), "rb") as f:
                f.seek(0, os.SEEK_END)
                if f.tell() == 0:
                    return True
                f.seek(-1, os.SEEK_END)
                return f.read(1) == b"\n"
        except OSError:
            return True

    def _entries(self, cid: str) -> list[dict]:
        return self._lines(self._file(cid))

    def _lines(self, path: Path) -> list[dict]:
        """The lines of a journal file that parse as objects, in order; a line cut short or garbled is skipped."""
        out = []
        for line in (self._store.read(path) or "").splitlines():
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if isinstance(e, dict):
                out.append(e)
        return out
