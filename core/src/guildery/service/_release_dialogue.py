"""_release_dialogue: the Director's words to the agents: the grill (answer, "show me", free message), the answers to the open asks, the briefs and the mail to a department."""
from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Callable

from guildery.domain.release_model import AUTO_LOT, VERSION
from guildery.repository.state_store import StateStore
from guildery.service._release_common import _clean, _conflict, _ID, _invalid, NOTE_MAX, _one_line, PARIS, _REF, _subject

if TYPE_CHECKING:
    from guildery.service.release_flow import ReleaseFlow


MESSAGE_MAX = 4000     # RELEASE_MESSAGE_MAX
NO_AUTO = "un lot (auto ou deps) n'a ni milestone, ni cadrage, ni grill, ni mise au carré, ni notes de release"
_KEY = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$")
_ASK_KEY = re.compile(r"^[0-9a-f]{10}$")
_CHOICE = re.compile(r"^(?:[A-D]|later|other)$")
_DEPT = re.compile(r"^[a-z][a-z0-9_-]{0,19}$")
_MAIL_THREAD = re.compile(r"^[a-z][a-z0-9]*-[\w.\-]{1,70}$")
ASK_NOTE_MAX = 3000
BRIEF_MAX = 2000       # the remark made to the reader
MAIL_MAX = 4000        # a message: refusing beats cutting it silently


class Dialogue:
    """The grill, the asks and the mail; `o` is the ReleaseFlow that owns the state and the locks."""

    def __init__(self, o: "ReleaseFlow"):
        self._o = o

    def _grill_fields(self, raw: dict, fields: tuple[str, ...]) -> dict:
        self._o._cmds.only(raw, fields)
        for name, rx in (("id", _ID), ("question", _REF), ("key", _KEY)):
            if name in fields and (not isinstance(raw.get(name), str) or not rx.match(raw[name])):
                raise _invalid(f"{name} invalide", name)
        note = raw.get("note", "")
        if not isinstance(note, str) or len(note.strip()) > NOTE_MAX:
            raise _invalid(f"note : texte de {NOTE_MAX} caractères au plus", "note")
        return {f: raw[f] for f in ("id", "question", "key") if f in fields} | {"note": note.strip()}

    def _grill_question(self, version: str, qid: str, lots_refused: bool) -> dict:
        if not VERSION.fullmatch(version):   # never a topic grill's
            raise _invalid("release inconnue", "id")
        if lots_refused and AUTO_LOT.fullmatch(version):
            raise _conflict(f"{version} : {NO_AUTO}")
        doc = self._o._store.read(f"bridge/grills/{version}.json")
        questions = doc.get("questions") if isinstance(doc, dict) and isinstance(doc.get("questions"), list) else []
        q = next((x for x in questions if isinstance(x, dict) and x.get("id") == qid), None)
        if not q:
            raise _invalid("question introuvable (le grill a changé ?)", "question")
        return q

    @staticmethod
    def thread(version: str, prefix: str) -> str:
        return f"{prefix}-{version}"

    def _grill_do(self, kind: str, a: dict, act: Callable[[], str]) -> dict:
        sig = (kind, *sorted(a.items()))
        with self._o._lock:
            self._o._cmds.guard(sig, f"déjà envoyée à l'instant ({kind}, question {a['question']}) : Product la traite")
            try:
                act()
            except OSError as e:
                raise self._o._cmds.unavailable(e)
            self._o._cmds.mark(sig)
        return {"task": a["id"]}

    def grill_answer(self, raw: dict) -> dict:
        a = self._grill_fields(raw, ("id", "question", "key", "note"))
        version, qid, choice, note = a["id"], a["question"], a["key"], _clean(a["note"], NOTE_MAX)

        def act() -> str:
            q = self._grill_question(version, qid, True)
            meta, body = self._grill_answer_message(version, q, _one_line(choice, 20), note)
            return self._o._cmds.post(meta | {"thread": self.thread(version, "grill"), "channel": "console"}, body)
        return self._grill_do("grill-answer", a, act)

    def _grill_answer_message(self, version: str, q: dict, choice: str, note: str) -> tuple[dict, str]:
        """One answer to a grill question as the inbox message Product applies: (frontmatter fields, body)."""
        qid = _one_line(q.get("id"), 20)
        opts = {o.get("key"): o for o in q.get("options") or [] if isinstance(o, dict) and o.get("key")}
        rec = q.get("recommendation") if isinstance(q.get("recommendation"), dict) else {}
        apply = "Applique-la au plan de la release, puis dis-moi dans ce fil ce que tu as changé."
        if choice in opts:
            head, tail = f"**{choice}** — {_one_line(opts[choice].get('label'), 300)}", apply
        elif choice == "agree":
            head, tail = "**D'accord** avec la recommandation de la Guildery.", apply
        elif choice == "other":
            if not note:
                raise _invalid("une note est requise pour répondre autrement", "note")
            head, tail = "**Autrement** : ma note remplace l'approche de la Guildery.", apply
        elif choice == "no":
            head, tail = "**Non** : on ne fait pas ce que la question propose, aucune option.", \
                "Retire-le du plan de la release, puis dis-moi dans ce fil ce que tu as changé."
        elif choice == "dig":
            head, tail = "**À creuser.**", "Explique-moi d'abord, depuis les sources, dans ce fil. Ne change rien au plan tant que je n'ai pas tranché."
        elif choice == "later":
            head, tail = "**Plus tard** : laisse ce point ouvert.", "Ne change rien au plan."
        else:
            raise _invalid("choix inconnu", "key")
        body = f"Grill de la release {version} · question {qid} ({_one_line(q.get('theme'), 20)}) : « {_one_line(q.get('question'), 400)} »\n\n"
        if q.get("approach"):
            body += f"Approche de la Guildery : {_one_line(q['approach'], 800)}\n"
        if rec.get("text"):
            body += f"Recommandation{' ' + str(rec['key']) if rec.get('key') else ''} : {_one_line(rec['text'], 800)}\n"
        body += f"\n{head}" + (f"\n\nNote : {note}" if note else "") + f"\n\n{tail}"
        # « À creuser » goes straight to the department that owns the question; every other answer to Product.
        owner = _one_line(q.get("owner"), 20)
        owner = owner if owner in set(self._o._departments()) - {"governor"} else "product"
        if owner != "product":
            body += f"\n\nPorteur de la question : {owner}."
        return ({"to": owner if choice == "dig" else "product", "grill": version, "question": qid, "answer": choice, "release": version}, body)

    def grill_visual(self, raw: dict) -> dict:
        a = self._grill_fields(raw, ("id", "question", "note"))
        version, qid, note = a["id"], a["question"], _clean(a["note"], NOTE_MAX)

        def act() -> str:
            q = self._grill_question(version, qid, False)
            rec = q.get("recommendation") if isinstance(q.get("recommendation"), dict) else {}
            body = f"Grill de la release {version} · question {qid} ({_one_line(q.get('theme'), 20)}) : « {_one_line(q.get('question'), 400)} »\n\n"
            if q.get("context"):
                body += f"Contexte : {_one_line(q['context'], 1200)}\n"
            if q.get("approach"):
                body += f"Approche de la Guildery : {_one_line(q['approach'], 800)}\n"
            for o in q.get("options") or []:
                if isinstance(o, dict) and o.get("key"):
                    body += f"Option {_one_line(o['key'], 4)} — {_one_line(o.get('label'), 300)} : {_one_line(o.get('effect'), 600)}\n"
            if rec.get("text"):
                body += f"Recommandation{' ' + str(rec['key']) if rec.get('key') else ''} : {_one_line(rec['text'], 800)}\n"
            body += ("\n**Montre-moi** : je veux voir l'écran avant de trancher." + (f"\n\nNote : {note}" if note else "")
                     + "\n\nPrépare le visuel (department.md *Grill*, « Visuel demandé ») : "
                     f"`bridge/review/grill-{version}-{qid}-<slug>.<png|webm>`, puis une ligne dans ce fil. "
                     "Ce n'est pas une réponse : ne change rien au plan.")
            mid = self._o._cmds.post({"to": "design", "visual": "request", "grill": version, "question": qid, "release": version,
                              "thread": self.thread(version, "grill"), "channel": "console"}, body)
            path = f"bridge/grills/{version}.visuals.json"
            reg = self._o._store.read(path)
            reg = {k: e for k, e in reg.items() if isinstance(e, dict)} if isinstance(reg, dict) else {}
            reg[qid] = {"by": "director", "at": self._o._clock().astimezone(PARIS).isoformat(timespec="seconds"), "message_id": mid}
            self._o._store.write(path, reg)
            return mid
        return self._grill_do("grill-visual", a, act)

    def grill_message(self, raw: dict) -> dict:
        """A free message from the Director in the grill's conversation (thread `grill-<version>`, which Product holds)."""
        self._o._cmds.only(raw, ("id", "text"))
        version, text = raw.get("id"), raw.get("text")
        if not isinstance(version, str) or not _ID.match(version):
            raise _invalid("id invalide", "id")
        if not isinstance(text, str) or not text.strip():
            raise _invalid("message vide", "text")
        text = text.strip()
        if len(text) > MESSAGE_MAX:
            raise _invalid(f"text : {MESSAGE_MAX} caractères au plus", "text")
        sig = ("grill-message", version, text)
        with self._o._lock:
            self._o._cmds.guard(sig, "ce message vient d'être envoyé : Product le traite")
            if not VERSION.fullmatch(version):   # the grill's own guards: a version, never a lot
                raise _invalid("release inconnue", "id")
            if AUTO_LOT.fullmatch(version):
                raise _conflict(f"{version} : {NO_AUTO}")
            try:
                thread = self._conversation(f"grill-{version}")
                self._o._cmds.post({"to": self._o._policy.dept_for(thread), "thread": thread, "channel": "console", "release": version}, text)
            except OSError as e:
                raise self._o._cmds.unavailable(e)
            self._o._cmds.mark(sig)
        return {"task": version}

    def _conversation(self, subject: str) -> str:
        """The conversation to write in: the most recently active, not archived, of the subject; else a new one."""
        last: dict[str, datetime] = {}
        boxes = ["bridge/inbox", "bridge/inbox/processed", "bridge/outbox", "bridge/outbox/sent",
                 *(str(p.relative_to(self._o._home)) for p in sorted((self._o._home / "bridge/inbox").glob("to-*")) if p.is_dir())]
        for box in boxes:
            for p in (self._o._home / box).glob("*.md"):
                meta, _ = StateStore.frontmatter(self._o._store.read(p))
                thread = meta.get("thread") or "dept-governor"
                if re.sub(r"-\d{8}-\d{6}$", "", thread) != subject:
                    continue
                try:
                    at = datetime.fromisoformat(meta["at"].replace("Z", "+00:00")) if meta.get("at") else None
                    if at is not None and at.tzinfo is None:
                        at = at.replace(tzinfo=PARIS)
                except ValueError:
                    at = None
                try:
                    at = at or datetime.fromtimestamp(p.stat().st_mtime, timezone.utc)
                except OSError:
                    continue
                last[thread] = max(last.get(thread, at), at)
        for tid in sorted(last, key=last.get, reverse=True):
            settings = self._o._store.read(f"bridge/conversations/{tid}.json")
            if not (isinstance(settings, dict) and settings.get("archived")):
                return tid
        return f"{subject}-{self._o._clock().astimezone(PARIS):%Y%m%d-%H%M%S}"

    def _ask_text(self, raw: dict, name: str, limit: int, required: bool = False) -> str:
        v = raw.get(name, "")
        if not isinstance(v, str):
            raise _invalid(f"{name} : texte attendu", name)
        v = v.strip()
        if required and not v:
            raise _invalid("message vide" if name == "text" else f"{name} manquant", name)
        if len(v) > limit:
            raise _invalid(f"{name} : {limit} caractères au plus", name)
        return v.replace("\r", "")

    def _ask_key(self, raw: dict) -> str:
        key = raw.get("key")
        if not isinstance(key, str) or not _ASK_KEY.match(key):
            raise _invalid("clé d'ask invalide", "key")
        return key

    def _open_asks(self) -> list[dict]:
        """The open entries of bridge/asks.md (`- [ ] <date> <question> — options: A) … / B) … — context: …` and its indented
        continuation lines, the grammar of bin/lib/asks.py), each {key, date, question, options}; the key is bin/observe's."""
        entries, cur = [], None
        for line in self._o._store.read("bridge/asks.md").splitlines():
            m = re.match(r"^- \[( |x)\] (.*)$", line)
            if m:
                cur = {"done": m.group(1) == "x", "first": m.group(2).strip(), "lines": [m.group(2)]}
                entries.append(cur)
            elif cur and (line.startswith("  ") or not line.strip()):
                cur["lines"].append(line.strip())
            else:
                cur = None
        out = []
        for e in entries:
            if e["done"]:
                continue
            first = re.sub(r"\s+", " ", " ".join(x for x in e["lines"] if x).strip())
            date = first[:10] if re.match(r"\d{4}-\d{2}-\d{2}", first) else ""
            question, _, tail = first[len(date):].strip().partition(" — options:")
            options_s, options = tail.partition(" — context:")[0].strip(), []
            for part in re.split(r"\s+/\s+(?=[A-D](?:\)|\s|$))", options_s) if options_s else []:
                o = re.match(r"([A-D])\)?\s*[:\-—]?\s*(.*)", part.strip(), re.S)
                if o:
                    options.append({"key": o.group(1), "label": o.group(2).strip(" .") or o.group(1)})
            core = re.sub(r"\s*\(answered[^)]*\)", "", e["first"])
            out.append({"key": hashlib.sha1(core[:90].encode()).hexdigest()[:10], "date": date, "question": question.strip(), "options": options})
        return out

    def _open_thread(self, subj: str) -> str:
        """The conversation to write in: the most recently active, not archived, of the subject; else a new `<subject>-YYYYmmdd-HHMMSS` (Paris)."""
        last: dict[str, str] = {}
        for m in self._o._boards.messages():
            if m["thread"] and _subject(m["thread"]) == subj:
                last[m["thread"]] = m["at"]
        for tid in sorted(last, key=last.get, reverse=True):
            if not self._thread_settings(tid).get("archived"):
                return tid
        return f"{subj}-{self._o._clock().astimezone(PARIS):%Y%m%d-%H%M%S}"

    def _thread_settings(self, thread: str) -> dict:
        st = self._o._store.read(f"bridge/conversations/{thread}.json")
        return st if isinstance(st, dict) else {}

    def _mailed(self, sig: tuple, send: Callable[[], Any]) -> Any:
        """The duplicate guard, then `send()`; a refusal or a failed write arms nothing."""
        with self._o._lock:
            self._o._cmds.guard(sig, "ce courrier vient d'être envoyé : le maestro le traite")
            try:
                out = send()
            except OSError as e:
                raise self._o._cmds.unavailable(e)
            self._o._cmds.mark(sig)
        return out

    def ask_answer(self, raw: dict) -> dict:
        """`ask-answer` {key, choice, note?}: his answer to an open ask, A to D, `later` (not now) or `other` (a note is required); one
        message in the ask's own conversation `ask-<key>`, where the governor's reply and the follow-up stay on the card."""
        self._o._cmds.only(raw, ("key", "choice", "note"))
        key = self._ask_key(raw)
        choice = raw.get("choice")
        if not isinstance(choice, str) or not _CHOICE.match(choice):
            raise _invalid("choix inconnu : A à D, later ou other", "choice")
        note = self._ask_text(raw, "note", ASK_NOTE_MAX)
        if choice == "other" and not note:
            raise _invalid("une note est requise pour une autre réponse", "note")

        def send() -> dict:
            a = next((x for x in self._open_asks() if x["key"] == key), None)
            if not a:
                raise _conflict("ask introuvable (déjà fermée ?)")
            opt = next((o for o in a["options"] if o["key"] == choice), None)
            if not a["options"] and not opt:   # options only in the reader's card
                brief = self._o._store.read(f"bridge/briefs/{key}.json")
                opt = next((o for o in (brief.get("options") if isinstance(brief, dict) and brief.get("key") == key else None) or []
                            if isinstance(o, dict) and o.get("key") == choice), None)
            if choice == "later":
                line = "**Pas maintenant.** Garde l'ask ouverte, sans relancer avant que je revienne dessus."
            elif choice == "other":
                line = "**Autre réponse** (voir la note)."
            elif opt:
                line = f"**{opt['key']}** — {opt['label']}"
            else:
                raise _invalid("choix inconnu", "choice")
            body = f"Réponse à l'ask du {a['date']} : « {_one_line(a['question'], 300)} »\n\n{line}"
            if note:
                body += f"\n\nNote : {note}"
            body += "\n\nCoche l'ask dans bridge/asks.md avec cette réponse, puis applique-la."
            return {"id": self._o._cmds.post({"ask": key, "answer": choice, "thread": self._open_thread(f"ask-{key}"), "channel": "console"}, body)}
        self._mailed(("ask-answer", key, choice, note), send)
        return {"task": key}

    def ask_brief(self, raw: dict) -> dict:
        """`ask-brief` {key, note}: « Pas assez clair »: the reader redoes the ask's card with the remark at the next tick (bridge/briefs/<key>.redo)."""
        self._o._cmds.only(raw, ("key", "note"))
        key = self._ask_key(raw)
        note = self._ask_text(raw, "note", BRIEF_MAX, required=True)

        def send() -> None:
            if (self._o._home / f"bridge/briefs/{key}.redo").exists():   # the page does not offer the button once the redo is asked
                raise _conflict("ask introuvable : relecture déjà demandée")
            if not any(x["key"] == key for x in self._open_asks()):
                raise _conflict("ask introuvable (déjà fermée ?)")
            self._o._store.write(f"bridge/briefs/{key}.redo", note + "\n")
        self._mailed(("ask-brief", key, note), send)
        return {"task": key}

    def mail_send(self, raw: dict) -> dict:
        """`mail-send` {to, text, thread?}: a message from the Director to a department (or the governor), in a conversation (the most recent
        of `dept-<to>` when none is named; writing in an archived one takes it out of the archives). A cadrage or a grill is its lead's."""
        self._o._cmds.only(raw, ("to", "text", "thread"))
        to = raw.get("to")
        if not isinstance(to, str) or not _DEPT.match(to):
            raise _invalid("destinataire invalide", "to")
        text = self._ask_text(raw, "text", MAIL_MAX, required=True)
        thread = raw.get("thread")
        if thread is not None and (not isinstance(thread, str) or not _MAIL_THREAD.match(thread)):
            raise _invalid("fil invalide", "thread")

        def send() -> str:
            if to not in {*self._o._departments(), "governor"}:
                raise _invalid("destinataire inconnu", "to")
            th = thread or self._open_thread(f"dept-{to}")
            if not re.fullmatch(r"[a-z]+-[\w.\-]{1,60}", th):
                raise _invalid("fil invalide", "thread")
            st = self._thread_settings(th)
            if st.get("archived"):   # writing in it takes it out of the archives (sendConv of the page)
                self._o._store.write(f"bridge/conversations/{th}.json", {k: v for k, v in st.items() if v and k not in ("archived", "archive_after_summary")})
            meta = {"to": (self._o._policy.holder_for(th) or to) if to == "governor" else to, "thread": th}
            if _subject(th) != "dept-governor":   # the governor's main chat is the one that is pushed to his devices; every other conversation stays in the console
                meta["channel"] = "console"
            return self._o._cmds.post(meta, text)
        return {"task": self._mailed(("mail-send", to, thread or "", text), send)}
