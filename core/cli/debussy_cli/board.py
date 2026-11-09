"""board: the noun of the Board brick. Each verb parses its options, calls `Boards`, prints the view.

    debussy board create --id ID [--name N] [--brief B | --brief-file F] [--repository OWNER/NAME] [--clone PATH] [--json]
        a new board asked for, in an instance only: its author session starts in the instance's repository, writes
        `boards/<id>.toml` from the brief, checks it and commits it; the pass then registers the board. Its repository is the
        instance's Product unless --repository names another; --clone designates the path of its clone. Prints
        `création de <id> : <outcome> <session> run <n>`
    debussy board check --file F [--json]
        F read as a board: its name, its states and its card types, or its first mistake with its place (exit 2)
    debussy board show --id ID [--definition] [--json]
        a board: its states (where a card is born, whence each is entered, where a card finishes), its card types and their paths,
        its columns, its file beside its active definition, its master; --definition prints the active definition's text
    debussy board type --id ID --type T [--label L] [--brief B | --brief-file F] [--json]
        a card type asked of the board: its author session (`author-<id>`) is told to write it in the board's file, which the pass
        then adopts. Prints `type <t> : <outcome> <session> run <n>`
    debussy board list [-q TEXT] [--limit N] [--offset N] [--json]
        the boards, by id, then the files of the folder that are no board yet, and why
    debussy board edit --id ID --file F [--json]
        the board's definition becomes F's text: checked whole, written to its file and adopted; a mistake is refused (exit 2) with
        its place, and nothing changes
    debussy board tell --id ID (--prompt-file F | TEXT…)
        say TEXT to the board's master, the session the board owns (`board:<id>`, role board-master); the first message starts it
    debussy board designate --id ID [--path PATH] [--json]
        the path of the board's clone on this machine, absolute; without --path, none: Debussy's, in the instance's runtime
    debussy board clone --id ID [--json]
        the board's clone made where it belongs, if no git clone is there: `git clone` of its repository (exit 3 when git fails)
    debussy board sync
        the engine's pass over the boards' folder: a new valid file is registered, a valid edited one adopted

A card is put on a board at its creation (`debussy card create --board ID`) and moved with `debussy card state`: its board admits the
move or refuses it (exit 3; exit 2 for a state it does not declare)."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from debussy.board import BoardDetail, BoardListing, Boards, BoardView, CloneView, NewBoard, NewType, StateView, TypeView
from debussy.kernel.errors import invalid, not_found
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, guarded, output

app = typer.Typer(
    help="Boards : en demander un, vérifier une définition, lire, lister, modifier, parler à son master, son clone.", no_args_is_help=True
)

Id = Annotated[str, typer.Option("--id", help="Un board : son id, le nom de son fichier.")]
File = Annotated[Path | None, typer.Option("--file", help="La définition du board, un fichier TOML.")]


OUTCOME = {"success": "  (succès)", "failure": "  (échec)", "": ""}


def state_line(s: StateView) -> str:
    line = f"  {'*' if s.start else ' '} {s.id:<16} {s.label}"
    if s.sources is not None:
        line += f"  ← {', '.join(s.sources) or 'nulle part'}"
    return line + OUTCOME[s.outcome]


def type_line(t: TypeView) -> str:
    own = "".join(f" ; {s} ← {', '.join(w) or 'nulle part'}" for s, w in t.sources.items())
    return f"  {t.id:<16} « {t.label} » : {' → '.join(t.states)}{own}"


def board_text(b: BoardView) -> str:
    lines = [f"{b.id}  « {b.name} »  par {b.requester}  modifié {b.updated_at}"]
    if b.description:
        lines.append(b.description)
    if b.problem:
        lines.append(f"définition active illisible : {b.problem}")
    lines += ["états (* où naît une carte, ← d'où elle peut venir) :", *(state_line(s) for s in b.states)]
    if b.types:
        lines += ["types de carte (le premier : celui d'une carte qui n'en nomme pas) :", *(type_line(t) for t in b.types)]
    elif not b.problem:
        lines.append("pas encore de type de carte : aucune carte ne s'y pose (debussy board type)")
    if [c.states for c in b.columns] != [[s.id] for s in b.states]:
        lines += [f"colonne {c.id} « {c.label} » : {', '.join(c.states)}" for c in b.columns]
    if b.artifacts:
        lines.append("artefacts : " + ", ".join(a.id for a in b.artifacts))
    lines.append(f"dépôt {b.repository or 'aucun'}" + (" (le Product de l'instance)" if b.product else ""))
    return "\n".join(lines)


def clone_text(c: CloneView) -> str:
    if not c.path:
        return "clone : nulle part (pas d'instance, pas de chemin désigné)"
    return f"clone {c.path} ({'désigné' if c.designated else 'celui de Debussy'}) : {'cloné' if c.present else 'pas encore cloné'}"


@app.command()
@guarded
def create(
    id: Id = "",
    name: Annotated[str, typer.Option(help="Son nom (par défaut : l'id).")] = "",
    brief: Annotated[str, typer.Option(help="À quoi sert le board : ses états, ce qu'il faut pour y entrer…")] = "",
    brief_file: Annotated[Path | None, typer.Option("--brief-file", help="Lire le brief dans ce fichier.")] = None,
    repository: Annotated[str, typer.Option(help="Le dépôt que ses cartes font avancer, owner/name (par défaut : le Product).")] = "",
    clone: Annotated[str, typer.Option(help="Le chemin de son clone, absolu (par défaut : celui de Debussy, dans le runtime).")] = "",
    as_json: Json = False,
) -> None:
    """Demander un board : une session écrit son fichier dans le dépôt de l'instance."""
    brief = _read(brief_file) if brief_file else brief
    req = NewBoard.model_validate({"id": id, "name": name, "brief": brief, "repository": repository, "clone": clone})
    debussy = wiring.debussy()
    told = debussy.boards.create(req, caller_of(debussy))
    output(told, as_json, lambda t: f"création de {req.id.strip()} : {t.outcome} {t.name}" + (f" run {t.n}" if t.n else ""))


@app.command()
@guarded
def check(file: File = None, as_json: Json = False) -> None:
    """Lire un fichier comme un board : son nom et ses états, ou sa première erreur (exit 2)."""
    if file is None:
        raise invalid("FILE", "donnez --file")
    output(
        Boards.check(_read(file)),
        as_json,
        lambda c: f"ok « {c.name} » : {' → '.join(c.states)} ; " + (f"types {', '.join(c.types)}" if c.types else "pas de type de carte"),
    )


@app.command("type")
@guarded
def type_(
    id: Id = "",
    type: Annotated[str, typer.Option("--type", help="Le type de carte : son id, un mot.")] = "",
    label: Annotated[str, typer.Option(help="Son libellé (par défaut : l'id).")] = "",
    brief: Annotated[str, typer.Option(help="À quoi sert le type : son chemin, quand le choisir…")] = "",
    brief_file: Annotated[Path | None, typer.Option("--brief-file", help="Lire le brief dans ce fichier.")] = None,
    as_json: Json = False,
) -> None:
    """Demander un type de carte : la session d'auteur du board l'écrit dans son fichier."""
    brief = _read(brief_file) if brief_file else brief
    req = NewType.model_validate({"id": type, "label": label, "brief": brief})
    debussy = wiring.debussy()
    told = debussy.boards.ask_type(_needed(id), req, caller_of(debussy))
    output(told, as_json, lambda t: f"type {req.id.strip()} : {t.outcome} {t.name}" + (f" run {t.n}" if t.n else ""))


@app.command()
@guarded
def show(
    id: Id = "",
    definition: Annotated[bool, typer.Option("--definition", help="Afficher le texte de la définition active.")] = False,
    as_json: Json = False,
) -> None:
    """Un board : ses états, ses colonnes, son fichier et son master."""

    def text(d: BoardDetail) -> str:
        if definition:
            return d.definition.rstrip()
        lines = [board_text(d.board), clone_text(d.clone)]
        lines.append(f"fichier {d.file.path} : {d.file.status}" + (f" ({d.file.problem})" if d.file.problem else ""))
        lines.append(f"master {d.master.name} {d.master.status}" if d.master else "master : pas encore (debussy board tell)")
        return "\n".join(lines)

    output(wiring.debussy().boards.get(_needed(id)), as_json, text)


@app.command("list")
@guarded
def list_(
    query: Annotated[str, typer.Option("--query", "-q", help="Seulement les boards dont l'id ou le nom contient ce texte.")] = "",
    limit: Annotated[int, typer.Option(min=0, help="Au plus N boards (0 : tous).")] = 0,
    offset: Annotated[int, typer.Option(min=0, help="Sauter les N premiers boards.")] = 0,
    as_json: Json = False,
) -> None:
    """Les boards, par id, et les fichiers qui ne sont pas encore des boards."""

    def text(listing: BoardListing) -> str:
        rows = [f"{b.id:<20} {len(b.states):>2} état(s)  {b.name}" for b in listing.boards]
        rows += [f"-- {len(listing.boards)} sur {listing.total} board(s)"]
        rows += [f"pas un board : {u.path} : {u.problem}" for u in listing.unloaded]
        return "\n".join(rows)

    output(wiring.debussy().boards.list(query=query, limit=limit, offset=offset), as_json, text)


@app.command()
@guarded
def edit(id: Id = "", file: File = None, as_json: Json = False) -> None:
    """Remplacer la définition d'un board par le texte d'un fichier, vérifié en entier ; une erreur ne change rien."""
    if file is None:
        raise invalid("FILE", "donnez --file")
    debussy = wiring.debussy()
    output(debussy.boards.edit(_needed(id), _read(file), caller_of(debussy)), as_json, lambda b: f"modifié {b.id} « {b.name} »")


@app.command()
@guarded
def tell(
    text: Annotated[list[str] | None, typer.Argument(help="Ce qu'il faut dire (mots joints) ; ou --prompt-file.")] = None,
    id: Id = "",
    prompt_file: Annotated[Path | None, typer.Option("--prompt-file", help="Lire ce qu'il faut dire dans ce fichier.")] = None,
    as_json: Json = False,
) -> None:
    """Dire quelque chose au master du board ; le premier message le démarre."""
    body = _read(prompt_file) if prompt_file else " ".join(text or [])
    if not body.strip():
        raise invalid("TEXT", "dites quelque chose : TEXT… ou --prompt-file")
    debussy = wiring.debussy()
    told = debussy.boards.tell(_needed(id), body, caller_of(debussy))
    output(told, as_json, lambda t: f"{t.outcome} {t.name}" + (f" run {t.n}" if t.n else "") + (f" ({t.why})" if t.why else ""))


@app.command()
@guarded
def designate(
    id: Id = "",
    path: Annotated[str, typer.Option(help="Le chemin de son clone, absolu (sans : celui de Debussy, dans le runtime).")] = "",
    as_json: Json = False,
) -> None:
    """Désigner le chemin du clone d'un board sur cette machine."""
    debussy = wiring.debussy()
    output(debussy.boards.designate(_needed(id), path, caller_of(debussy)), as_json, clone_text)


@app.command("clone")
@guarded
def clone_(id: Id = "", as_json: Json = False) -> None:
    """Faire le clone d'un board là où il doit être, s'il n'y est pas."""
    debussy = wiring.debussy()
    output(debussy.boards.clone(_needed(id), caller_of(debussy)), as_json, clone_text)


@app.command()
@guarded
def sync(as_json: Json = False) -> None:
    """La passe du moteur sur le dossier des boards."""
    out = wiring.debussy().boards.sync()
    output(out, as_json, lambda s: f"enregistrés {', '.join(s.registered) or '-'} ; adoptés {', '.join(s.adopted) or '-'}")


def _read(file: Path) -> str:
    try:
        return file.read_text(encoding="utf-8")
    except OSError as e:
        raise not_found("FILE", f"{file}: {e.strerror}") from None


def _needed(id: str) -> str:
    if not id:
        raise invalid("ID", "donnez --id")
    return id
