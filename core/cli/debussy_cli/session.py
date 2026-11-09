"""session: the noun of the Session brick. Each verb parses its options, calls `Sessions`, prints the view.

    debussy session tell [--name N] [--create] [--cwd D] [--model M] [--effort E] [--role R] [--title T] [--thread T]
                         [--owner O]
                         (--prompt-file F | TEXT…)
        say TEXT to a session: it starts (a new name, with a start option or --create; no name: one is generated), resumes (at
        rest, archived or not), is queued behind a running run, or is held by a soft gate. Prints `<outcome> <name> <run n>`; held
        is exit 0, the pass delivers it. The owner defaults to the calling session, or the Director.
    debussy session show [--name N] [--steps N] [--wait S] [--runs] [--json]
        a session: its owner, requester, role, thread, runs, messages, latest steps; without --name, the declared one (like whoami)
    debussy session trace [--name N] [--json]
        what its runs did: where it works, the files changed, the skills, the connectors, the tools, how full the context is, and
        each run's tools; without --name, the declared session
    debussy session tree [--name N] [--links] [--json]
        the family of a session: its root and every sub-session below, one line each (status, role, title, runs, cost, ↓ messages
        from the owner ↑ messages to her); --links prints each link word for word (the brick makes them); without --name, the
        declared session
    debussy session annotate [--name N] --title T [--json]
        change a session's title (empty clears it), and nothing else: for the Director, its owner and the session itself;
        without --name, the declared session. Prints `annotée <name> « <title> »`
    debussy session list [-a] [--status S] [--owner O] [--role R] [--thread T] [--limit N] [--json]
        the sessions not archived, newest first (-a: the archived ones too), then the capacity
    debussy session stop --name N [--reason R]       interrupt the live run, the reason kept on it; the session stays
    debussy session archive --name N [--reason R]    out of the default lists, its name free; still wakeable by its uuid
    debussy session sweep                            the engine's pass

`--name` also answers to `--id`: a name, a uuid, or a unique prefix of four characters or more. An owner is `director`, `external`,
`session:<name>`, or `<kind>:<ref>` for something of another brick, which Session keeps as it is given."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from debussy.kernel.errors import invalid, not_found
from debussy.session import STATUSES, Detail, Listing, Start, Tell, Trace, Tree, TreeNode
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, declared, guarded, output

app = typer.Typer(
    help="Sessions : parler à une session (elle démarre, reprend ou attend son tour selon le cas), lire, lister, arrêter, archiver.",
    no_args_is_help=True,
)

Name = Annotated[str, typer.Option("--name", "--id", help="Une session : son nom, son uuid, ou un préfixe unique de 4 caractères ou plus.")]
Reason = Annotated[str, typer.Option("--reason", help="Pourquoi ; gardé au registre.")]
OWNER = "director, external, session:<nom>, ou <kind>:<ref> d'une autre brique"


@app.command()
@guarded
def tell(
    text: Annotated[list[str] | None, typer.Argument(help="Ce qu'il faut dire (mots joints) ; ou --prompt-file.")] = None,
    name: Name = "",
    prompt_file: Annotated[Path | None, typer.Option("--prompt-file", help="Lire ce qu'il faut dire dans ce fichier.")] = None,
    create: Annotated[
        bool, typer.Option("--create", help="DÉMARRAGE : créer la session si le nom est nouveau, avec les valeurs par défaut.")
    ] = False,
    cwd: Annotated[str, typer.Option(help="DÉMARRAGE : le dossier de travail.")] = "",
    model: Annotated[str, typer.Option(help="DÉMARRAGE : le modèle.")] = "",
    effort: Annotated[str, typer.Option(help="DÉMARRAGE : l'effort (low, medium, high, xhigh, max).")] = "",
    role: Annotated[str, typer.Option(help="DÉMARRAGE : le rôle.")] = "",
    title: Annotated[str, typer.Option(help="DÉMARRAGE : à quoi sert la session, en quelques mots.")] = "",
    thread: Annotated[str, typer.Option(help="DÉMARRAGE : le fil (thread) auquel la session appartient.")] = "",
    owner: Annotated[str, typer.Option(help=f"DÉMARRAGE : pour qui elle travaille, {OWNER} (par défaut : la session appelante).")] = "",
    as_json: Json = False,
) -> None:
    """Dire quelque chose à une session : elle démarre, reprend, attend son tour (un run tourne) ou est retenue (une porte)."""
    if prompt_file is not None:
        try:
            body = prompt_file.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            raise not_found("FILE", f"{prompt_file}: {e.strerror}") from None
    else:
        body = " ".join(text or [])
    fields = {"cwd": cwd, "model": model, "effort": effort, "role": role, "title": title, "thread": thread, "owner": owner}
    start = Start.model_validate(fields) if create or any(fields.values()) else None
    debussy = wiring.debussy()
    told = debussy.sessions.tell(Tell(name=name, text=body, start=start), caller_of(debussy))
    output(told, as_json, lambda t: f"{t.outcome} {t.name}" + (f" run {t.n}" if t.n else "") + (f" ({t.why})" if t.why else ""))


@app.command()
@guarded
def show(
    name: Name = "",
    steps: Annotated[int, typer.Option(min=0, help="Aussi les N dernières étapes du dernier run.")] = 0,
    wait: Annotated[float | None, typer.Option(min=0, help="Attendre d'abord au plus S secondes la fin du run en cours.")] = None,
    runs: Annotated[bool, typer.Option("--runs", help="Aussi chaque run, du plus ancien au plus récent.")] = False,
    as_json: Json = False,
) -> None:
    """Une session : son propriétaire, son demandeur, son rôle, son fil, ses runs, ses messages, ses dernières étapes."""
    target = name or declared()
    if not target:
        raise invalid("NO_SESSION", "pas de session : donnez --name, ou déclarez-en une (DEBUSSY_SESSION_ID)")

    def text(d: Detail) -> str:
        s = d.session
        lines = [
            f"{s.name}  {s.status}  {s.id}",
            f"propriétaire {s.owner_name}  demandeur {s.requester_name}  rôle {s.role or '-'}  fil {s.thread or '-'}",
            f"dossier {s.cwd or '-'}  modèle {s.model}  coût ${s.cost_usd:.4f}  en attente {s.pending}",
        ]
        if s.archived:
            lines.append(f"archivée {s.archived_reason}".rstrip())
        last = d.runs[-1] if d.runs else None
        lines.append(f"run {last.n} {last.status}" if last else "run -")
        if runs:
            lines += [f"run {r.n} {r.id} {r.status} {r.started_at} {r.ended_at or '-'} ${r.cost_usd or 0:g}" for r in d.runs]
        lines += [f"[{m.sender_name}] {m.body[:100]} ({m.state})" for m in d.messages]
        lines += [f"étape {x.kind} {x.text[:100]}" for x in d.steps]
        if last and last.stop_reason:
            lines.append(f"arrêtée : {last.stop_reason}")
        if last and last.result:
            lines += ["--- résultat", last.result.rstrip()]
        return "\n".join(lines)

    output(wiring.debussy().sessions.get(target, steps=steps, wait_s=wait), as_json, text)


@app.command()
@guarded
def trace(name: Name = "", as_json: Json = False) -> None:
    """Ce qu'ont fait les runs d'une session : où elle travaille, les fichiers changés, les skills, les connecteurs, les outils, le contexte,
    et les outils de chaque run."""
    target = name or declared()
    if not target:
        raise invalid("NO_SESSION", "pas de session : donnez --name, ou déclarez-en une (DEBUSSY_SESSION_ID)")

    def text(t: Trace) -> str:
        w = t.workspace
        lines = [f"espace {w.repo or '-'} {w.branch or '-'} {w.cwd or '-'}" + (" (worktree)" if w.linked else "")]
        lines += [f"run {r.n} " + (", ".join(c.name for c in r.tools) or "-") for r in t.runs]
        lines += [f"changement {c.path} +{c.added} -{c.removed} (run {c.run})" for c in t.changes]
        lines += [f"skill {k.name} x{k.count} (run {', '.join(map(str, k.runs))})" for k in t.skills]
        lines += [f"connecteur {k.name} {k.status} x{k.calls}" for k in t.connectors]
        if t.access:
            lines.append(f"accès {t.access.mode or '-'}  " + " ".join(f"{x.name}x{x.uses}" for x in t.access.tools))
        if t.context:
            lines.append(f"contexte {t.context.used}/{t.context.window} ({t.context.used * 100 // max(1, t.context.window)}%)")
        return "\n".join(lines)

    output(wiring.debussy().sessions.trace(target), as_json, text)


@app.command("list")
@guarded
def list_(
    every: Annotated[bool, typer.Option("-a", "--all", help="Les sessions archivées aussi.")] = False,
    status: Annotated[str, typer.Option(help="Seulement ce statut : " + "|".join(STATUSES) + ", ou un groupe : ongoing|ended.")] = "",
    owner: Annotated[str, typer.Option(help=f"Seulement ce propriétaire : {OWNER}.")] = "",
    role: Annotated[str, typer.Option(help="Seulement ce rôle.")] = "",
    thread: Annotated[str, typer.Option(help="Seulement ce fil.")] = "",
    query: Annotated[
        str,
        typer.Option(
            "--query",
            "-q",
            help="Seulement les sessions dont le nom, l'id, le dossier, le rôle, le fil ou le propriétaire contient ce texte.",
        ),
    ] = "",
    limit: Annotated[int, typer.Option(min=0, help="Au plus N sessions (0 : toutes).")] = 0,
    offset: Annotated[int, typer.Option(min=0, help="Sauter les N premières sessions.")] = 0,
    as_json: Json = False,
) -> None:
    """Les sessions non archivées, les plus récentes d'abord, avec la capacité."""

    def text(listing: Listing) -> str:
        c = listing.capacity
        rows = [
            f"{s.id[:8]}  {s.name:<24} {s.status:<9} {s.owner_name:<16} {s.role or '-':<12} {s.thread or '-':<14}"
            f" runs {s.runs:<3} pending {s.pending:<2} ${s.cost_usd:.4f}" + ("  archivée" if s.archived else "")
            for s in listing.sessions
        ]
        page = [f"-- {len(listing.sessions)} sur {listing.total}"] if len(listing.sessions) != listing.total else []
        return "\n".join(
            [*rows, *page, f"-- {c.running}/{c.cap} en cours, {c.waiting} message(s) en attente" + (", PAUSE" if c.paused else "")]
        )

    sessions = wiring.debussy().sessions
    output(
        sessions.list(
            status=status, owner=owner, role=role, thread=thread, archived=None if every else False, query=query, limit=limit, offset=offset
        ),
        as_json,
        text,
    )


@app.command()
@guarded
def tree(
    name: Name = "",
    links: Annotated[bool, typer.Option("--links", help="Aussi chaque lien en entier, mot pour mot, dans l'ordre.")] = False,
    as_json: Json = False,
) -> None:
    """La famille d'une session : sa racine et chaque sous-session en dessous, avec ce qu'elles se sont dit."""
    target = name or declared()
    if not target:
        raise invalid("NO_SESSION", "pas de session : donnez --name, ou déclarez-en une (DEBUSSY_SESSION_ID)")
    output(wiring.debussy().sessions.tree(target), as_json, lambda t: tree_text(t, links))


def tree_text(t: Tree, links: bool) -> str:
    """The tree as text: a line per session with guides, a summary; with `links`, every link then what was said outside them."""
    guides = _guides([s.depth for s in t.sessions])
    names = [g + s.name for g, s in zip(guides, t.sessions, strict=True)]
    width = max(len(n) for n in names)
    rows = []
    for label, s in zip(names, t.sessions, strict=True):
        n = len(s.runs)
        counts = f"  ↓{t.links[s.link].down} ↑{t.links[s.link].up}" if s.link is not None else ""
        title = f"« {s.title} »" if s.title else ""
        rows.append(
            f"{label:<{width}}  {s.status:<8} {s.role or '-':<12} {title:<32} {n} run{'s' if n > 1 else ''}  ${s.cost_usd:.2f}{counts}".rstrip()
        )
    runs = sum(len(s.runs) for s in t.sessions)
    live = sum(s.status in ("starting", "running") for s in t.sessions)
    rows.append(
        f"-- {len(t.sessions)} session{'s' if len(t.sessions) > 1 else ''}, {runs} run{'s' if runs > 1 else ''}, "
        f"${sum(s.cost_usd for s in t.sessions):.2f}, {live} en cours" + (", partiel (borne atteinte)" if t.partial else "")
    )
    if links:
        rows += _links(t)
    return "\n".join(rows)


def _guides(depths: list[int]) -> list[str]:
    """The tree guides (`├─ `, `└─ `, `│  `) before each name, from the depth-first list of depths."""
    out = []
    for i, d in enumerate(depths):
        if d == 0:
            out.append("")
            continue
        prefix = ""
        for level in range(1, d):  # does the ancestor at this level have a later sibling?
            later = next((x for x in depths[i + 1 :] if x <= level), None)
            prefix += "│  " if later == level else "   "
        last = next((x for x in depths[i + 1 :] if x <= d), None) != d
        out.append(prefix + ("└─ " if last else "├─ "))
    return out


def _links(t: Tree) -> list[str]:
    """Each link word for word, as the brick made them (its messages both ways and the sub-session's results, in order), then what
    was said outside any link (the Director, a sister, someone outside the tree), under « hors lien »."""
    by_id: dict[str, TreeNode] = {s.id: s for s in t.sessions}
    said = {m.id: m for m in t.messages}

    def message(m_id: int) -> str:
        m = said[m_id]
        who = m.sender_name + (f" (run {m.sender_run})" if m.sender_run else "")
        to = by_id[m.session].name + (f" (run {m.run})" if m.run else "")
        return f"[{m.at[11:16]}] {who} → {to}" + ("  en attente" if m.state == "pending" else "") + "\n" + _indent(m.body) + "\n"

    rows = []
    for link in t.links:
        sub = by_id[link.session]
        results = f", {link.results} résultat{'s' if link.results > 1 else ''}" if link.results else ""
        rows += ["", f"-- lien {by_id[link.owner].name} ⇄ {sub.name}  ↓{link.down} ↑{link.up}{results}"]
        for step in link.steps:
            if step.message is not None:
                rows.append(message(step.message))
            else:
                [run] = [r for r in sub.runs if r.n == step.run]
                rows.append(f"[{step.at[11:16]}] résultat {sub.name} (run {run.n})\n" + _indent(run.result) + "\n")
    outside = [message(m.id) for m in t.messages if m.link is None]
    if outside:
        rows += ["", "-- hors lien", *outside]
    return rows


def _indent(text: str) -> str:
    return "\n".join("    " + line for line in text.rstrip().splitlines())


@app.command()
@guarded
def annotate(
    name: Name = "",
    title: Annotated[str | None, typer.Option("--title", help="Le nouveau titre, quelques mots sur une ligne (vide l'efface).")] = None,
    as_json: Json = False,
) -> None:
    """Changer le titre d'une session : rien d'autre, et cela ne la réveille jamais."""
    target = name or declared()
    if not target:
        raise invalid("NO_SESSION", "pas de session : donnez --name, ou déclarez-en une (DEBUSSY_SESSION_ID)")
    if title is None:
        raise invalid("TITLE", "donnez --title (vide l'efface)")
    debussy = wiring.debussy()
    output(debussy.sessions.annotate(target, title, caller_of(debussy)), as_json, lambda s: f"annotée {s.name} « {s.title} »")


@app.command()
@guarded
def stop(name: Name = "", reason: Reason = "", as_json: Json = False) -> None:
    """Interrompre le run en cours d'une session ; elle reste, et un message la réveille."""
    if not name:
        raise invalid("NAME", "donnez --name")
    debussy = wiring.debussy()
    stopped = debussy.sessions.stop(name, caller_of(debussy), reason)
    output(stopped, as_json, lambda x: f"arrêtée {x.name}" + (f" (run {x.killed})" if x.killed else ""))


@app.command()
@guarded
def archive(name: Name = "", reason: Reason = "", as_json: Json = False) -> None:
    """Sortir une session des listes par défaut et libérer son nom ; un message à son uuid la réveille encore."""
    if not name:
        raise invalid("NAME", "donnez --name")
    debussy = wiring.debussy()
    output(debussy.sessions.archive(name, caller_of(debussy), reason), as_json, lambda x: f"archivée {x.name} ({x.session})")


@app.command()
@guarded
def sweep(as_json: Json = False) -> None:
    """La passe du moteur : régler les runs dont le processus a fini, livrer ce qui attend."""
    output(wiring.debussy().sessions.sweep(), as_json, lambda x: f"réglés {x.settled}, livrés {x.delivered}")
