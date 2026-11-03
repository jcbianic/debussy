"""_release_commands: the Director's commands that write the plan, start a release, answer a review's finding, give a verdict on a PR and merge a release, with the guard they all share (one write at a time, a double click refused)."""
from __future__ import annotations

import re
import secrets
import threading
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Callable, Iterable

from guildery.domain.release_model import AUTO_LOT, PROVISIONAL, VERSION, parse_name
from guildery.repository.github import GithubError
from guildery.service._release_common import _clean, _conflict, FINDING_ANSWERS, _ID, _invalid, LOT_KINDS, _NoName, NOTE_MAX, _one_line, PARIS, _REF, ReleaseRefused, SHIP_BASE

if TYPE_CHECKING:
    from guildery.service.release_flow import ReleaseFlow


DUPLICATE_S = 30       # the same command again inside this delay: a double click or a stale tab, refused
TITLE_MAX = 200        # RELPRIO_MAX of the v1: a release's direction, a planned release's title
PLAN_MAX = 200
ISSUES_MAX = 12
NATURE_FR = {"patch": "patch", "minor": "mineure", "major": "majeure"}
_CTRL = re.compile(r"[\x00-\x1f\x7f]")
_REVIEW_ALIAS = {"issue": "follow-up"}
PROOF_MAX = 300
_VERSION_ARG = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$")   # ID of the contract, bounded like one_line(..., 40) of the v1
_HEAD = re.compile(r"^[0-9a-f]{7,40}$", re.I)
VERDICTS = ("approve", "changes", "question", "hold", "proof")
_PROOF_LINE = re.compile(r"(?im)^[ \t>*_-]*preuve[*_]*[ \t]*:[ \t]*(.*?)[ \t*_]*$")   # the `preuve:` line, emphasis and a list marker tolerated
_PROOF_AXES = {"thème": ["clair", "sombre"], "langue": ["fr", "en"], "appareil": ["desktop", "mobile"]}   # operating/proofs.json's `axes`, when it has none


class Commands:
    """The commands that write the plan, start a release, give a verdict and merge; `o` is the ReleaseFlow that owns the state and the locks."""

    def __init__(self, o: "ReleaseFlow"):
        self._o = o

    def guard(self, sig: tuple, message: str) -> None:
        """Under the lock: refuse the same command again inside DUPLICATE_S; an old one is forgotten."""
        now = self._o._mono()
        for k in [k for k, t in self._o._recent.items() if now - t >= DUPLICATE_S]:
            del self._o._recent[k]
        if sig in self._o._recent:
            raise _conflict(message)

    def mark(self, sig: tuple) -> None:
        self._o._recent[sig] = self._o._mono()

    @staticmethod
    def only(raw: dict, allowed: Iterable[str]) -> None:
        extra = sorted(set(raw) - {"kind", *allowed})
        if extra:
            raise _invalid(f"champ inconnu : {extra[0]}", extra[0])

    @staticmethod
    def unavailable(e: OSError) -> ReleaseRefused:
        return ReleaseRefused("unavailable", f"écriture impossible dans l'état de Guildery : {e.strerror or e}")

    def _stamp(self) -> datetime:
        return self._o._clock().astimezone(timezone.utc)

    def post(self, meta: dict, body: str) -> str:
        """One message from the Director in bridge/inbox (what the v1's write_inbox writes); its id. The tick is woken."""
        now = self._stamp()
        stamp = now.strftime("%Y%m%dT%H%M%S")
        mid = f"console-{stamp}-{secrets.token_hex(2)}"
        head = {"from": "director", "via": "console", "to": "governor", "message_id": mid, "at": now.strftime("%Y-%m-%dT%H:%M:%SZ")} | meta
        text = "---\n" + "".join(f"{k}: {v}\n" for k, v in head.items() if v not in (None, "")) + "---\n" + body.strip() + "\n"
        name, i = f"{stamp}-director.md", 1
        while (self._o._home / "bridge/inbox" / name).exists():
            name, i = f"{stamp}-{i}-director.md", i + 1
        self._o._store.write(f"bridge/inbox/{name}", text)
        self._o._wake()
        return mid

    @staticmethod
    def _plan_text(raw: dict, name: str, required: bool) -> str | None:
        v = raw.get(name)
        if v is None and not required:
            return None
        if not isinstance(v, str):
            raise _invalid(f"{name} : un texte", name)
        v = v.strip()
        if required and not v:
            raise _invalid(f"{name} : un texte non vide", name)
        if len(v) > TITLE_MAX or _CTRL.search(v):
            raise _invalid(f"{name} : {TITLE_MAX} caractères au plus, sans saut de ligne", name)
        return v or None

    def _update_plan(self, mutate: Callable[[dict], None]) -> None:
        """Read the plan, apply `mutate` (which may refuse: nothing is written), write it at once. An unreadable file is never overwritten."""
        path = "operating/release-plan.json"
        with self._o._lock, self._o._store.lock("runtime/release-plan.lock"):
            if (self._o._home / path).exists():
                plan = self._o._store.read(path)
                if not isinstance(plan, dict):
                    raise ReleaseRefused("unavailable", "le plan des releases (operating/release-plan.json) n'est pas un JSON lisible : rien n'est écrit, corrige le fichier")
            else:
                plan = {}
            mutate(plan)
            try:
                self._o._store.write(path, plan)
            except OSError as e:
                raise ReleaseRefused("unavailable", f"le plan des releases est illisible ({e.__class__.__name__}) : rien n'est écrit")

    @staticmethod
    def _planned_ids(plan: dict) -> list[str]:
        """The planned releases a read shows (valid id and nature), in the plan's order, then their creation order."""
        items = [p for p in plan.get("planned") or [] if isinstance(p, dict) and p.get("id") and p.get("type") in ("patch", "minor", "major")]
        want = [x for x in plan.get("order") or [] if isinstance(x, str)]
        items.sort(key=lambda p: want.index(p["id"]) if p["id"] in want else len(want))
        return [p["id"] for p in items]

    def plan_add(self, raw: dict) -> dict:
        self.only(raw, ("type", "title", "direction"))
        if raw.get("type") not in ("patch", "minor", "major"):
            raise _invalid("type : patch, minor ou major", "type")
        title, direction = self._plan_text(raw, "title", True), self._plan_text(raw, "direction", False)
        now = self._stamp()
        pid = f"p-{now:%Y%m%d%H%M%S}-{secrets.token_hex(3)}"

        def mutate(plan: dict) -> None:
            planned = plan.get("planned")
            if planned is None:
                planned = plan["planned"] = []
            if not isinstance(planned, list):
                raise ReleaseRefused("unavailable", "le plan (operating/release-plan.json) a un champ « planned » illisible : rien n'est écrit")
            if len(planned) >= PLAN_MAX:
                raise _conflict(f"le plan compte déjà {PLAN_MAX} releases planifiées")
            planned.append({"id": pid, "type": raw["type"], "title": title, **({"direction": direction} if direction else {}),
                            "createdAt": now.strftime("%Y-%m-%dT%H:%M:%SZ")})

        self._update_plan(mutate)
        return {"task": pid}

    def plan_order(self, raw: dict) -> dict:
        self.only(raw, ("ids",))
        ids = raw.get("ids")
        if not isinstance(ids, list) or len(ids) > PLAN_MAX or not all(isinstance(x, str) and _ID.match(x) for x in ids):
            raise _invalid("ids : une liste d'identifiants", "ids")
        if len(set(ids)) != len(ids):
            raise _invalid("ids : un identifiant deux fois", "ids")

        def mutate(plan: dict) -> None:
            if not isinstance(plan.get("planned") or [], list):
                raise ReleaseRefused("unavailable", "le plan (operating/release-plan.json) a un champ « planned » illisible : rien n'est écrit")
            if sorted(self._planned_ids(plan)) != sorted(ids):
                raise ReleaseRefused("conflict", "la file a changé : recharge la page, puis range de nouveau", "ids")
            plan["order"] = ids

        self._update_plan(mutate)
        return {"task": ids[0] if ids else "plan"}

    def new(self, raw: dict) -> dict:
        self.only(raw, ("version", "text", "issues", "note"))
        version = raw.get("version")
        if not isinstance(version, str) or not PROVISIONAL.fullmatch(version):
            raise _invalid("version invalide : <nature>-<mot> attendu (patch, mineure ou majeure, puis 2 à 24 caractères a-z, 0-9 ou -)", "version")
        text = raw.get("text", "")
        if not isinstance(text, str) or len(text.strip()) > TITLE_MAX or re.search(r"[\r\n]", text.strip()):
            raise _invalid(f"text : une ligne de {TITLE_MAX} caractères au plus", "text")
        note = raw.get("note", "")
        if not isinstance(note, str) or len(note.strip()) > NOTE_MAX:
            raise _invalid(f"note : texte de {NOTE_MAX} caractères au plus", "note")
        issues = raw.get("issues", [])
        if (not isinstance(issues, list) or len(issues) > ISSUES_MAX
                or not all(isinstance(n, int) and not isinstance(n, bool) and n > 0 for n in issues)):
            raise _invalid(f"issues : {ISSUES_MAX} numéros au plus", "issues")
        text, note, picks = text.strip(), note.strip(), sorted(set(issues))
        if not self._o._launch.acquire(blocking=False):
            raise _conflict("un lancement de release est déjà en cours : attends sa fin")
        try:
            sig = ("release-new", version, text, tuple(picks), note)
            with self._o._lock:
                self.guard(sig, f"le lancement de {version} vient d'être demandé : Product traite le cadrage")
            try:
                self._launch_release(version, text, note, picks)
            except OSError as e:
                raise ReleaseRefused("unavailable", f"écriture ou gh impossible : {e.strerror or e}")
            with self._o._lock:
                self.mark(sig)
            self._o._refresh()
            return {"task": version}
        finally:
            self._o._launch.release()

    def _launch_release(self, version: str, text: str, note: str, picks: list[int]) -> None:
        """Cut release/<version> from main, open its milestone, record the direction and open the cadrage with Product."""
        nat, branch, repo = (parse_name(version) or _NoName).nature, f"release/{version}", self._o._repo
        if (self._o._home / SHIP_BASE / f"{version}.release.json").exists():
            raise _conflict(f"{version} est déjà livrée (Archives)")
        gh = self._o._github
        try:
            if any(r["ref"] == f"refs/heads/{branch}" for r in gh.api(f"repos/{repo}/git/matching-refs/heads/{branch}") or []):
                raise _conflict(f"la branche {branch} existe déjà")
            ms = next((m for m in gh.api(f"repos/{repo}/milestones?state=all&per_page=100") or [] if m["title"].lstrip("v") == version), None)
            if ms and ms["state"] != "open":
                raise _conflict(f"le milestone {ms['title']} est fermé : rouvre-le sur GitHub ou prends un autre nom")
            planned = bool(ms)
            if not ms:
                gh.api(f"repos/{repo}/milestones", method="POST", fields={"title": version})
            sha = gh.api(f"repos/{repo}/git/ref/heads/main")["object"]["sha"]
            gh.api(f"repos/{repo}/git/refs", method="POST", fields={"ref": f"refs/heads/{branch}", "sha": sha})
        except GithubError as e:
            if "timed out" in str(e).lower() or "timeout" in str(e).lower():
                raise ReleaseRefused("unavailable", "GitHub n'a pas répondu à temps : vérifie la branche et le milestone avant de réessayer")
            raise ReleaseRefused("unavailable", f"GitHub : {e}")
        if text:
            self._save_direction(version, text)
        fr = NATURE_FR.get(nat, nat)
        body = [f"J'ouvre la release {version}, une {fr} : branche `{branch}` coupée de main ({sha[:8]}), "
                f"milestone {version}{' (celui qui était prévu)' if planned else ''}. Son numéro x.y.z lui est donné "
                "au départ, à la Livraison.",
                f"Direction : {text}" if text else "Pas encore de direction : aide-moi à la définir.",
                *([f"Pistes que je retiens pour commencer : {', '.join(f'#{n}' for n in picks)}."] if picks else []),
                *([f"\n{note}"] if note else []),
                f"\nMène le cadrage : propose-moi un périmètre dans cette direction qui tienne dans une {fr}."]
        self.post({"to": "product", "thread": f"scope-{version}", "release": version, "channel": "console"}, "\n".join(body))

    def _save_direction(self, version: str, text: str) -> None:
        path = "operating/release-priorities.json"
        with self._o._store.lock("runtime/release-priorities.lock"):
            doc = self._o._store.read(path)
            cur = doc.get("releases", {}) if isinstance(doc, dict) else {}
            cur[version] = {"text": text, "updated_at": self._o._clock().astimezone(PARIS).isoformat(timespec="seconds")}
            self._o._store.write(path, {"_doc": "General direction of each release, set by the Director from the console "
                                     "(short free text; not a ranking of issues, not priority:* labels). Read by "
                                     "Product for the cadrage (department.md, Cadrage) and the release summary prompt.",
                                     "releases": cur})

    def review_answer(self, raw: dict) -> dict:
        version, finding, verdict, note = raw.get("id"), raw.get("finding"), raw.get("verdict"), raw.get("note") or ""
        self.only(raw, ("id", "finding", "verdict", "note"))
        if not (isinstance(version, str) and _ID.match(version)):
            raise _invalid("identifiant de release invalide", "id")
        if not (isinstance(finding, str) and _REF.match(finding)):
            raise _invalid("identifiant de constat invalide", "finding")
        if verdict not in FINDING_ANSWERS:
            raise _invalid("verdict manquant ou inconnu", "verdict")
        if not isinstance(note, str) or len(note) > NOTE_MAX:
            raise _invalid(f"note : texte de {NOTE_MAX} caractères au plus", "note")
        choice = _REVIEW_ALIAS.get(verdict, verdict)
        sig = (version, finding, choice, note.strip())
        with self._o._lock:
            self.guard(sig, f"constat {finding} déjà tranché à l'instant ({choice}) : la réponse est partie")
            try:
                self._review_post(version, finding, choice, _clean(note, NOTE_MAX))
            except OSError as e:
                raise self.unavailable(e)
            self.mark(sig)
        return {"task": f"{version}/{finding}"}

    def _review_post(self, version: str, fid: str, choice: str, note: str) -> None:
        if not VERSION.fullmatch(version):
            raise _conflict("release inconnue")
        doc = self._o._store.read(f"bridge/release-reviews/{version}.json")
        findings = doc.get("findings") if isinstance(doc, dict) and isinstance(doc.get("findings"), list) else []
        f = next((x for x in findings if isinstance(x, dict) and x.get("id") == fid), None)
        if not f:
            raise _conflict("constat introuvable (la revue a changé ?)")
        lot = bool(AUTO_LOT.fullmatch(version))
        lines = {
            "fix": ("**À corriger dans ce lot.**",
                    f"Ouvre une issue `auto` (sans milestone) avec ce constat et la proposition, lance sa construction "
                    f"sur auto/{version[5:]}, puis dis-moi dans ce fil où elle en est.") if lot else
                   ("**À corriger dans cette release.**",
                    f"Ouvre une issue dans le milestone {version} avec ce constat et la proposition, lance sa construction "
                    f"sur release/{version}, puis dis-moi dans ce fil où elle en est."),
            "follow-up": ("**Issue de suivi.**",
                          "Ouvre une issue pour plus tard (hors de ce milestone) avec ce constat et la proposition, "
                          "et donne-moi son lien dans ce fil."),
            "accept": ("**Accepté tel quel.**", "Note-le au journal ; ne change rien."),
            "dig": ("**À creuser.**", "Explique-moi d'abord, depuis le code, dans ce fil. Ne lance rien tant que je n'ai pas tranché."),
        }
        if choice not in lines:
            raise _conflict("choix inconnu")
        line, tail = lines[choice]
        body = (f"Revue de la release {version} · constat {fid} ({_one_line(f.get('severity'), 20)}, "
                f"{_one_line(f.get('dimension'), 20)}) : « {_one_line(f.get('title'), 200)} »\n\n{_one_line(f.get('detail'), 1200)}\n")
        if f.get("evidence"):
            body += "Preuves : " + ", ".join(_one_line(e, 160) for e in f["evidence"][:8] if isinstance(e, str)) + "\n"
        if f.get("proposal"):
            body += f"Proposition : {_one_line(f['proposal'], 800)}\n"
        if f.get("recommendation"):
            body += f"Recommandation de la revue : {_one_line(f['recommendation'], 20)}\n"
        body += f"\n{line}" + (f"\n\nNote : {note}" if note else "") + f"\n\n{tail}"
        self.post({"review": version, "finding": fid, "answer": choice, "release": version,
                    "thread": self._o._dialogue.thread(version, "review"), "channel": "console"}, body)

    def _proof_line(self, text: str) -> str | None:
        """A `preuve: <id>[, <id>...] [· thèmes ...] [· langues ...] [· appareils ...]` line read against the catalogue (the types
        asked for an inklyne PR, the axes' values); None when an id or an axis value is not in it or the line is malformed."""
        m = _PROOF_LINE.search(text or "")
        if not m:
            return None
        line = f"preuve: {m[1].strip()}".strip()[:300]
        head, *segs = [x.strip() for x in m[1].split("·")]
        ids = [x.strip().lower() for x in head.split(",")]
        known = {p.id for p in self._o._policy.proofs_for("inklyne") if "inklyne" in p.for_}
        if not all(ids) or len(set(ids)) != len(ids) or not set(ids) <= known:
            return None
        doc = self._o._store.read("operating/proofs.json")
        axes = doc.get("axes") if isinstance(doc, dict) and isinstance(doc.get("axes"), dict) else _PROOF_AXES
        seen: set[str] = set()
        for seg in segs:
            word, _, rest = seg.partition(" ")
            word = word.lower()
            ax = word if word in axes else word[:-1] if word.endswith("s") and word[:-1] in axes else None
            vals = [v for v in re.split(r"[,\s]+", rest.lower()) if v]
            if not ax or ax in seen or not vals or len(set(vals)) != len(vals) or not set(vals) <= set(axes[ax]):
                return None
            seen.add(ax)
        return line

    def pr_verdict(self, raw: dict) -> dict:
        """`pr-verdict` {id, pr, verdict, note?, proof?}: his verdict on a PR of the release `id` (good for the release, changes, question, on
        hold) or a proof he asks for. ONE message in bridge/inbox; a question and a proof go to the card's conversation `pr-<n>`."""
        self.only(raw, ("id", "pr", "verdict", "note", "proof"))
        ident, pr = raw.get("id"), raw.get("pr")
        if not isinstance(ident, str) or not _ID.match(ident):
            raise _invalid("id invalide", "id")
        if not isinstance(pr, int) or isinstance(pr, bool) or not 1 <= pr <= 10**9:
            raise _invalid("pr : un numéro de PR", "pr")
        verdict = raw.get("verdict")
        if verdict not in VERDICTS:
            raise _invalid("verdict inconnu", "verdict")
        note, proof = raw.get("note", ""), raw.get("proof", "")
        if not isinstance(note, str) or len(note.strip()) > NOTE_MAX:
            raise _invalid(f"note : texte de {NOTE_MAX} caractères au plus", "note")
        if not isinstance(proof, str) or len(proof.strip()) > PROOF_MAX or re.search(r"[\r\n]", proof.strip()):
            raise _invalid(f"proof : une ligne de {PROOF_MAX} caractères au plus", "proof")
        note, proof = note.strip(), proof.strip()
        if verdict == "proof" and not proof:
            raise _invalid("proof : la ligne de preuve demandée", "proof")
        if verdict != "proof" and proof:
            raise _invalid("proof : seulement pour une preuve", "proof")
        if self._o.pull(ident, pr) is None:
            raise _invalid(f"la PR #{pr} n'appartient pas à la release {ident}", "pr")
        lines = {
            "approve": f"**PR #{pr} : bon pour la release.** Intègre-la dans sa branche release (rebase si besoin), ou dis-moi ce qui l'en empêche.",
            "changes": f"**PR #{pr} : changements demandés** avant intégration. Relance son builder avec la note ci-dessous.",
            "question": f"**Question sur la PR #{pr}.** Réponds-moi depuis le code et la PR, sans rien lancer.",
            "hold": f"**PR #{pr} : en attente.** Ne l'intègre pas et ne relance rien dessus tant que je ne reviens pas dessus.",
            "proof": f"**Preuve demandée sur la PR #{pr}.** Produis-la par la recette `pr {pr}` (governor.md § Sending demos) "
                     f"avec les types et les contextes de cette ligne, pas ceux de l'issue, mise en file comme toute démo ; "
                     f"réponds-moi ici avec ce que tu as lancé et l'état de la file. Intégrée ou fermée entre-temps : "
                     f"dis-le ici, sans rien lancer.",
        }
        if any(v.get("kind") == "deps" and any(p["number"] == pr for p in v.get("prs") or []) for v in self._o._open().views.values()):
            # a deps lot's PR goes to main: his merge, from its Livraison (L5 § « Mises à jour de dépendances » 5)
            lines["approve"] = (f"**PR #{pr} (lot deps) : bon pour main.** Je la merge moi-même depuis la Livraison "
                                f"du lot : ne la merge pas, dis-moi seulement si quelque chose l'en empêche.")
        if verdict in ("changes", "question") and not note:
            raise _invalid("une note est requise", "note")
        meta: dict = {"pr": pr, "verdict": verdict, "release": ident}
        body = lines[verdict]
        if verdict == "proof":
            line = self._proof_line(proof)
            if not line:
                raise _invalid("preuve hors du catalogue", "proof")
            meta["proof"] = line
            body += f"\n\n`{line}`"
        if verdict in ("question", "proof"):
            meta |= {"thread": f"pr-{pr}", "channel": "console"}
        sig = ("pr-verdict", ident, pr, verdict, note, proof)
        with self._o._lock:
            self.guard(sig, f"déjà envoyé à l'instant (PR #{pr}, {verdict}) : le maestro le traite")
            try:
                self.post(meta, body + (f"\n\nNote : {note}" if note else ""))
            except OSError as e:
                raise self.unavailable(e)
            self.mark(sig)
        return {"task": ident}

    def ship_merge(self, raw: dict) -> dict:
        """`ship-merge` {id, head}: the squash-merge of a release (or a lot) into main, from its Livraison. It reads GitHub again (`refresh`),
        refuses when GitHub is silent, the release is unknown or has no PR to main, the head moved since his screen, or a check of the
        Livraison is not green; then `gh pr merge --squash --match-head-commit <head>`, a trace to the governor, and one more read of GitHub."""
        self.only(raw, ("id", "head"))
        for name, rx in (("id", _VERSION_ARG), ("head", _HEAD)):
            if not isinstance(raw.get(name), str) or not rx.fullmatch(raw[name]):
                raise _invalid(f"{name} invalide", name)
        version, head = raw["id"], raw["head"]
        if not self._o._merging.acquire(blocking=False):
            raise _conflict("une fusion est déjà en cours : attends sa fin")
        try:
            sig = ("ship-merge", version, head)
            with self._o._lock:
                self.guard(sig, f"la fusion de {version} vient d'être demandée")
            if error := self._o._refresh():
                raise ReleaseRefused("unavailable", f"GitHub ne répond pas : {error}")
            d = self._o._store.read("runtime/console-gh.json")
            raw_rels = d["gh"] if isinstance(d, dict) and isinstance(d.get("gh"), list) else []
            rel = next((r for r in raw_rels if r.get("version") == version), None)
            if not rel or not rel.get("to_main"):
                raise _invalid("release inconnue ou sans PR vers main", "id")
            if rel["head"] != head:
                raise _conflict(f"la branche a bougé ({rel['head'][:8]}) depuis ton écran : relis la Livraison")
            sess = self._o._boards.sessions()
            ship = self._o._view(rel, self._o._boards.messages(), self._o._boards.stacks(), {s["role"] for s in sess if s["status"] == "running"}, sess, raw_rels)["ship"]
            if not ship["ready"]:
                raise _conflict("pas tout vert : " + " ; ".join(c["label"] for c in ship["checks"] if c["level"] != "ok"))
            tm = rel["to_main"]
            try:
                self._o._github.merge(tm["number"], sha=rel["head"])
            except GithubError as e:
                if "timed out" in str(e):
                    raise ReleaseRefused("unavailable", "GitHub n'a pas répondu à temps : vérifie l'état de la PR avant de réessayer")
                if "[Errno" in str(e):   # gh itself could not run
                    raise ReleaseRefused("unavailable", f"gh est inutilisable : {e}")
                raise _conflict(f"GitHub refuse le merge : {str(e)[:300]}")
            lot = rel.get("kind") in LOT_KINDS
            try:
                self.post({"release": version, "thread": f"release-{version}", "channel": "console"},
                           (f"Lot {rel['branch']} mergé dans main depuis la console (#{tm['number']}, squash, tête {rel['head'][:8]}). "
                            f"Il est archivé, sans post-mortem (onglet Releases › Archives).") if lot else
                           (f"Release {version} mergée dans main depuis la console (#{tm['number']}, squash, tête {rel['head'][:8]}). "
                            f"Elle est archivée et son post-mortem démarre (bin/postmortem, onglet Releases › Archives)."))
            except OSError as e:
                raise self.unavailable(e)
            with self._o._lock:
                self.mark(sig)
            threading.Thread(target=self._o._refresh, daemon=True).start()   # the merged release is archived by that read
            return {"task": version}
        finally:
            self._o._merging.release()
