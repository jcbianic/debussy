"""prompts: what the Board brick tells its agents first (the data of their birth, where to read it again and, for now, the grammars pushed to
the stewards that write a board's file; never what to do, which is their agent's instructions, written in the instance's agent from a
template: ADR 0017, A12), pure: the steward of a board (`brief`; when its board is initiated, `founding`; when its file no longer reads,
`unreadable` and `repair`; when it is asked a card type, `type_prompt`), the handler of a card (`handler`, which sends it to
`workflow` and `card_type`, the board's two reads), the stage steward of a state (`stage`) and a task
steward (`task_steward`). In French, as the Director reads them. The board is described in a few lines from its definition
(`definition.Definition`); the grammar given to a steward is `grammar`'s docstring."""

from __future__ import annotations

import shlex
from collections.abc import Mapping

from debussy.artifact import BACKGROUND_MAX, CONTEXT_MAX, FORMS, NODE_QUESTIONS_MAX, NODES_MAX, STEPS_MAX, WALKTHROUGH_MAX
from debussy.board import grammar
from debussy.board.definition import (
    Definition,
    Recipe,
)
from debussy.board.grammar import starter
from debussy.board.model import (
    COLORS,
    ICONS,
    IssueGroup,
    criteria,
)
from debussy.board.reliefs import Cause
from debussy.cycle import DIRECTOR_ONLY, SESSION_ONLY, CardType, Demanded, State
from debussy.kernel.caller import is_director

QUESTIONNAIRE = (
    "Un questionnaire se dépose comme un fichier TOML : des `[[questions]]`, chacune avec `id` (un mot), `text` (le titre, une ligne),"
    ' `context`, `options` (deux au moins, `{ id = "…", label = "…" }`) et, au choix, `background`, `recommend` (l\'option conseillée)'
    f" et `why`. `context` est la description, toujours affichée sous le titre, en Markdown ({CONTEXT_MAX} caractères au plus)."
    f" `background` est le contexte élargi : du Markdown, {BACKGROUND_MAX} caractères au plus, que la console replie sous la"
    " description. `text` ne commence pas par un numéro (« Q1. », « 2) ») : le dépôt le refuse. Le Directeur répond"
    " question par question ; chaque réponse est dite par un message, et ne déplace pas la carte. Un questionnaire est interactif : son"
    " dépôt suspend le verdict tant qu'une question n'a pas de réponse. Une question écrite dans une autre pièce (un cadrage, un"
    " plan) ne suspend rien : le verdict peut être pris sans sa réponse. Le skill `manage-card` dit comment l'écrire."
)

DAG = (
    f"Un DAG se dépose comme un fichier TOML, toujours entier : des `[[nodes]]`, les boîtes ({NODES_MAX} au plus), chacune avec `id` (un"
    " mot), `label` (son titre, une ligne), `needs` (les boîtes à traiter avant elle : trois au plus, la console n'en montre pas davantage)"
    " et, au choix, `context` (ce que la boîte décide, en Markdown), puis ses questions, des `[[nodes.questions]]` (de 1 à"
    f" {NODE_QUESTIONS_MAX}), chacune au format d'une question de questionnaire ; `after` n'y vise qu'une question de la même boîte, et un"
    " id de question est unique dans tout le fichier. Une boîte sans questions est en pointillé. Le Directeur envoie une boîte entière ;"
    " un message est dit par boîte, avec ses réponses et ce qu'elle débloque. Une boîte traitée garde ses réponses tant que ses questions"
    " ne changent pas (id, texte, options, `after`) ; leur ordre, son titre, ses besoins et les textes d'aide restent libres. Pour changer"
    ' ses questions, `reopen = true` sur la boîte ; pour la retirer, `dropped = ["<id>"]` en tête du fichier ; sans cela, le dépôt'
    " est refusé, et un `reopen` ou un `dropped` sans objet aussi. Seul l'agent de la carte dépose le DAG. Le verdict n'est demandé que"
    " lorsque chaque boîte est traitée et que les pièces ont été redéposées après le dernier envoi. Le skill `manage-card` dit comment le tenir."
)

SERVER = (
    "Un serveur n'est pas un fichier : on y dépose seulement « prêt à regarder, à ce commit » (le commit, et en option le chemin de la"
    " page où s'ouvre l'application, `/…`). Debussy n'installe rien. Le Directeur lance lui-même le serveur dans la console, sur le dossier"
    " de travail de la carte tel qu'il est, et l'arrête. Le skill `manage-card` dit comment le préparer."
)

WALKTHROUGH = (
    "Une visite se dépose comme un seul fichier Markdown, avec `--commit` : la dernière tête de la branche dont elle raconte la diff."
    " Ce qui précède son premier titre `##` est son préambule (un premier titre `#` est celui du fichier) : ce qui ne désigne aucune"
    " ligne, une vue d'ensemble ou des points ouverts, s'y écrit. Chaque titre `##` hors d'un bloc de code ouvre une étape ; un `###`"
    " reste dans son texte. Une étape porte son pourquoi (son texte, obligatoire) ; au moins une ancre, un bloc ```diff"
    " chemin:début-fin``` sans corps (suivi de `old` pour l'ancien côté, puis de ` : une phrase`, la légende, ce qui change dans ce"
    " fichier et pourquoi), qui désigne des lignes de la diff sans les recopier ; au"
    " choix, des contextes, un bloc ```langage chemin:début-fin``` avec le code qu'il cite ; au plus un point d'attention, une"
    f" citation ouverte par `> [!WARNING]`. {STEPS_MAX} étapes et {WALKTHROUGH_MAX // 1024} Ko au plus. Le dépôt est refusé au premier"
    " défaut, avec sa ligne ; une ancre qui tombe hors de la diff aussi. L'aide de `card artifact` dit le reste."
)

PROTOTYPE = (
    "Un prototype se dépose comme un seul fichier `.html`, en UTF-8, de 200 Ko au plus : une page autonome (son script et son style"
    " dedans, ses images en `data:`). La console la joue dans un cadre isolé : sans requête réseau (ni fetch, ni ressource, ni script"
    ' externes), sans accès à la console. Le Directeur l\'essaie, et la page lui propose une réponse par `parent.postMessage(message, "*")`'
    " (la cible est `*` : un cadre isolé n'a pas d'origine, et n'envoie que des données) : un choix, `{type: \"choice\", artifact: <la"
    ' ligne du questionnaire déposé avant>, question: "<id>", option: "<id>", note: "…"}` (la note est facultative), qui'
    ' répond à la question de ce questionnaire ; ou une note libre, `{type: "note", text: "…"}`, une ligne `prototype-answer` du journal'
    " (si le type de la carte la déclare). `question` et `option` font 200 caractères au plus, une note 4000 ; un autre message est ignoré."
    " Rien n'est écrit sur le seul message : la console montre au Directeur ce que le prototype propose, et le retour ne part qu'à son clic"
    " sur Envoyer. Un seul message attend à la fois, le dernier remplace le précédent. La page ne sait pas si son message a été accepté ou"
    " refusé (le refus du core n'est montré qu'au Directeur). Chaque retour envoyé est dit par un message ; le dernier compte ; il ne"
    " déplace pas la carte. Déposé avec l'indicateur « interactive » du dépôt (voir l'aide de `card artifact`), le verdict est suspendu"
    " jusqu'au choix ou à la note du Directeur. Le skill `manage-card` dit comment le tenir."
)

CAPTURES = (
    "Des captures se déposent par un fichier TOML, le manifeste, et les images qu'il décrit : un `[[shots]]` par image (`file`, `key` : un"
    " mot, la clé de l'écran ; `description` : une ligne, ce qu'elle montre ; `side` : before ou after ; facultatifs : `expect` : ce qu'on"
    " doit y voir, `ref` : le commit ou la branche dont elle est tirée). L'ordre des `[[shots]]` est l'ordre du flux : la console parcourt"
    " les clés dans cet ordre, l'avant et l'après de chacune côte à côte. Sans `config`, la capture est prise dans la config de référence"
    ' que le board déclare (`default` de l\'artefact) ; une `config` (`"axe=valeur,…"`, une valeur pour chaque axe déclaré dans `axes`)'
    " est celle d'une capture hors du flux. En tête du manifeste, `commit` dit le commit où les captures sont prises, tel qu'il est"
    " déclaré : deux dépôts au même commit sont une seule version, un commit nouveau en ouvre une autre ; sans `commit`, chaque dépôt est"
    " sa propre version. Une capture peut être un clip MP4 (H.264, pas de HEVC) ou WebM : le `file` finit par `.mp4` ou `.webm`, 50 Mo au plus,"
    " 60 s au plus (le domaine ne vérifie ni la durée ni le codec : c'est la règle) ; ni rideau ni zone sur un clip. Le Directeur commente une capture ; chaque commentaire est dit par un message. Le skill `manage-card` dit comment"
    " les tenir."
)


def _own(own: str, asked_from: str) -> list[str]:
    """Where the instance's own board is, when it has one (`own`, its id: ADR 0101), and the key a request for an evolution made from
    here carries; nothing without one. Data, not a rule, and no command: what to do with it is the agents' instructions (ADR 0017, A12)."""
    return [f"Le board de l'instance : `{own}`. Une demande d'évolution faite d'ici porte l'origine `{asked_from}`."] if own else []


def brief(id: str, d: Definition, groups: tuple[IssueGroup, ...] = (), requests: str = "", own: str = "") -> str:
    """What a board's steward is told first, its opening message (ADR 0032, D7 bis): the board in a few lines (and its issue groups, which
    the ledger keeps), where to read it again, the board that holds the requests made of its steward (`requests`: its id, which says
    nothing; empty when it has none yet) and the instance's own board (`own`, empty when it has none). What to do with it is its agent's instructions, never here (ADR 0017, A12)."""
    return "\n".join(
        [
            *_described(id, d),
            *_grouped(groups),
            *_team(d),
            "",
            f"Le board lui-même et son journal : `debussy board show --id {id}`.",
            *([f"Les requêtes qu'on t'adresse sont les cartes du board `{requests}`."] if requests and requests != own else []),
            *_own(own, f"board:{id}"),
        ]
    )


# What a handler is told of testing, when its board declares test steps (ADR 0052): where to read them. How to run them is its
# agent's instructions.
TESTING = ["", "Ce board déclare des étapes de test : `debussy test --list` les dit, sans rien lancer."]


def handler(id: str, d: Definition, t: CardType, own: str = "") -> str:
    """What the handler of a card of type `t` is told first, before its card: not the board, but where to read it, with two commands
    (`workflow` and `card_type` say what they print), where its test steps are, if the board declares some, and the instance's own board
    (`own`, empty when it has none)."""
    return "\n".join(
        [
            f"## Le board « {d.name} » (`{id}`)",
            "",
            "À lire pour t'orienter :",
            f"- `debussy board show --id {id} --workflow` : les états du board, d'où l'on entre dans chacun, ce qu'il faut pour y entrer, ses types de carte ;",
            f"- `debussy board show --id {id} --card-type {t.id}` : le type de ta carte (`{t.id}`), ce qu'elle porte et ce que prend son journal.",
            *_team(d),
            *(TESTING if d.tests else []),
            *(["", *_own(own, "card:<n>")] if own else []),
        ]
    )


def talk(id: str, d: Definition, clone: str) -> str:
    """What a recruit is told first when the Director talks to it about a board, after its own brief (card 42, ADR 0079): whom it speaks
    to, the board (its name, a line of its description), where its clone is when it is there (`clone` empty: it says nothing of one), and where to read the rest.
    Data and pointers: what the recruit may read and what it leaves alone is its agent's instructions (ADR 0017, A12); no card, no post's brief."""
    about = d.description.strip().splitlines()[0] if d.description.strip() else ""
    return "\n".join(
        [
            f"## Conversation sur le board « {d.name} » (`{id}`)",
            "",
            "Tu parles au Directeur, depuis ce board : ce n'est pas le travail d'une carte.",
            *([about] if about else []),
            "",
            *([f"Son dépôt est à `{clone}`."] if clone else []),
            f"Le board, son équipe et son journal : `debussy board show --id {id}`.",
        ]
    )


LOT_HEADING = "## Conversation sur le lot « "


def lot(id: str, board: str, lot: str) -> str:
    """What the steward of a lot is told first (card 598, ADR 0123 D7), after its post's own brief: whom it speaks to, the lot and its
    board, and where to read the rest. Data and pointers: what it does and leaves alone is its agent's instructions (ADR 0017, A12)."""
    return "\n".join(
        [
            f"{LOT_HEADING}{lot} » du board « {board} » (`{id}`)",
            "",
            "Tu parles au Directeur, depuis la page de ce lot : ce n'est pas le travail d'une carte.",
            "",
            f"Les cartes du lot : `debussy card list --board {id} --lot {shlex.quote(lot)}`.",
            f"Son objectif et son état, le board et son journal : `debussy board show --id {id}`.",
            f'Écrire son objectif : `debussy board lot --id {id} --name {shlex.quote(lot)} --goal "…"`.',
            f'Créer une carte : `debussy card create --board {id} --title "…" --brief "…"`, puis la rattacher : `debussy card lot --id <n> --to {shlex.quote(lot)}`.',
        ]
    )


def relotted(brief: str, id: str, board: str, name: str) -> str:
    """The brief of a lot's conversation once the lot takes `name` (card 663): the block `lot` wrote is written again, paragraph for paragraph
    (a brief born earlier has as many, of fewer lines);
    what precedes it (the post's own brief) and what follows it (what Agent adds at birth) are kept."""
    head, found, rest = brief.rpartition(LOT_HEADING)
    if not found:
        return brief
    block = lot(id, board, name)
    after = (found + rest).split("\n\n")[block.count("\n\n") + 1 :]
    return head + "\n\n".join([block, *after])


def lot_name(lot: str) -> str:
    """What opens a message to a lot's steward that may know its lot by a former name (card 663): a datum, true of a lot never renamed."""
    return f"Le lot de cette conversation s'appelle « {lot} » : c'est le nom à donner à tes commandes."


def lot_renamed(former: str, lot: str) -> str:
    """What a lot's steward is told when the Director renames its lot (card 665, ADR 0123 D7)."""
    return f"{former} devient {lot}. Aligne ce que ce board définit pour un lot, puis préviens les cartes ouvertes de ce lot."


def workflow(id: str, d: Definition, names: Mapping[str, str]) -> str:
    """The board's workflow for a session: its cards' states in order, whence each is entered and what it takes (the Director's verdicts
    and the demand said), what each produces and who is declared there, and its card types with their handlers. `names`: the agents'
    names by id (an id without a name is written as it is). The births' briefs say none of it (ADR 0079, D8 ter)."""
    return "\n".join(_described(id, d, names))


def card_type(t: CardType, recipes: tuple[Recipe, ...] = ()) -> str:
    """A card type for a session: what its cards carry (artifacts, decisions) and what their journal takes; `recipes`, the board's, say
    the command of each artifact that cites one."""
    return "\n".join(_typed(t, recipes))


def stage(id: str, d: Definition, state: str) -> str:
    """What the stage steward of a state is told first, before its first card (ADR 0040): the board in a few lines and the state it watches."""
    return "\n".join([*_described(id, d), "", f"Ton état : `{state}`."])


def task_steward(id: str, d: Definition, pool: int) -> str:
    """What a task steward is told first, before its first card (ADR 0046): the board in a few lines and how many cards it keeps at most.
    Its role is its agent's instructions."""
    return "\n".join([*_described(id, d), "", f"Tu gardes au plus {pool} cartes."])


def leave(cause: Cause) -> str:
    """What the one that leaves is asked for its last run: its handover to its successor, and nothing else (ADR 0042, D5 ter)."""
    n = cause.cards
    why = f"{n} carte est entrée" if n == 1 else f"{n} cartes sont entrées"
    because = f"{why} dans ton état depuis ta naissance" if n else "ton contexte est plein"
    return "\n".join(
        [
            f"Tu vas être relevé : {because}. Ceci est ton dernier run.",
            "",
            "Écris ta passation à ton successeur, 3 000 caractères au plus :",
            "- ce qui est en cours ;",
            "- où en est chaque carte que tu gardes ;",
            "- ce qu'il doit savoir pour continuer.",
            "",
            "N'agis pas : aucune commande, aucune carte déplacée, aucune délégation. Ta réponse entière est la passation, transmise telle "
            "quelle et écrite au journal du board. Les messages qui arrivent maintenant sont gardés pour lui.",
        ]
    )


def handover(name: str, said: str, cause: Cause | None, written: bool) -> str:
    """What a relief is told first, after its brief: whom it relieves and why (None: the cause is gone since the one that leaves was
    asked), and the handover it wrote, else what it said at the end of its last run, named as that (ADR 0042, D5)."""
    if cause is None:
        because = "."
    elif cause.reason:
        because = f", relevé par le Directeur. Son motif : « {cause.reason} »."
    elif cause.cards:
        because = f", relevé après {_cards(cause.cards)} dans `{cause.state}`."
    else:
        because = ", dont le contexte s'est rempli."
    if written:
        what = "Voici la passation qu'il t'a écrite :"
    elif cause and cause.reason:
        what = "Fin de son dernier run :"
    else:
        what = "Il n'a pas écrit de passation. Fin de son dernier run :"
    return "\n".join(
        [
            f"Tu prends la relève de {name}{because} {what}",
            "",
            said,
            "",
            "Tout ce que le board a vécu est dans son journal : `debussy board show`.",
        ]
    )


def handover_line(name: str, said: str, written: bool) -> str:
    """The line `handover` of the board's journal."""
    return f"{name} : {said}" if written else f"{name}, fin de son dernier run : {said}"


def archived_why(name: str, cause: Cause | None) -> str:
    """What the former session of a relieved steward is archived with: the Director's reason, else the cause the core saw."""
    if cause is None:
        at = ""
    elif cause.reason:
        return cause.reason
    else:
        at = f" après {cause.cards} carte{'s' if cause.cards > 1 else ''}" if cause.cards else " à son seuil de contexte"
    return f"relevée{at} : {name} passe la main à sa relève"


def _cards(n: int) -> str:
    return "1 carte entrée" if n == 1 else f"{n} cartes entrées"


def _agent(names: Mapping[str, str], agent: str, role: str = "") -> str:
    """An agent as a person reads it: its name and its id (`Nom (id)`, with its `role` after the id), the id alone when it has no name."""
    name = names.get(agent) or agent
    return f"{name} ({agent}{', ' + role if role else ''})" if name != agent else (f"{agent} ({role})" if role else agent)


def _entered(d: Definition, s: State) -> str:
    """What it takes to enter a state, in words; with `None` names the text of the births. The Director's verdicts are marked, and what
    the Director may demand comes apart from what is required."""
    needs = zip(s.when, d.cards.entry(s.id), strict=False)
    asked, demand = [], ""
    for c, n in needs:
        if isinstance(c, Demanded) and n.demandable:
            demand = " ; à la demande : " + ", ".join(f"« {x} »" for x in n.demandable)
            continue
        asked.append(d.cards.describe(c) + (" (verdict du Directeur)" if is_director(n.hand) else ""))
    return (f" ; il faut {' et '.join(asked)}" if asked else "") + demand


def _declared(d: Definition, s: State, names: Mapping[str, str]) -> list[str]:
    """The lines under a state that say what it produces and who is declared there (a board that declares neither says nothing)."""
    lines = []
    if d.produced:
        pieces = ", ".join(f"« {a.label} »" for a in d.produced.get(s.id, ()))
        lines.append(f"  on y produit : {pieces or 'aucune pièce déclarée'}")
    if d.placed or any(x.steward for x in d.cards.states):
        who = [
            *([_agent(names, s.steward.agent, "stage steward")] if s.steward else []),
            *(_agent(names, a) for a in d.placed.get(s.id, ())),
        ]
        lines.append(f"  y interviennent (déclarés) : {', '.join(who) or 'personne'}")
    return lines


def _described(id: str, d: Definition, names: Mapping[str, str] | None = None) -> list[str]:
    """The board for a session: its cards' states (whence, what it takes to enter), and its card types. `names`: given, the workflow's
    own words (what a state produces, who is declared, the verdicts, the handlers); `None`, the text of the births, as it always was."""
    lines = [f"## Le board « {d.name} » (`{id}`)"]
    if d.description:
        lines += [d.description]
    lines += ["", "Ses états, dans l'ordre :"]
    for s in d.cards.states:
        line = f"- `{s.id}` {s.label}" + (" (une carte y naît)" if s.id == d.cards.start else "")
        line += {"success": " (une carte y a fini, réussie)", "failure": " (une carte y a fini, échouée)"}.get(s.end, "")
        line += " (ses cartes s'affichent repliées)" if s.fold else ""
        if s.steward:
            line += f" (son stage steward, {s.steward.agent}, est prévenu de chaque carte qui y entre"
            line += f", une fois qu'elle y est restée {s.steward_after} min" if s.steward_after else ""
            if names is not None and s.steward_relieve_after:
                every = "à chaque carte entrée" if s.steward_relieve_after == 1 else f"toutes les {s.steward_relieve_after} cartes entrées"
                line += f" ; le board le relève {every}, au repos"
            line += ")"
        if s.sources is not None:
            line += f" ; depuis {', '.join(s.sources) or 'aucun état'}"
        if s.when:
            line += _entered(d, s) if names is not None else f" ; il faut {' et '.join(d.cards.describe(c) for c in s.when)}"
        lines.append(line)
        if names is not None:
            lines += _declared(d, s, names)
    if not d.cards.types:
        return [*lines, "", "Pas encore de type de carte : aucune carte ne s'y pose."]
    lines += ["", "Ses types de carte (le premier est celui d'une carte qui n'en nomme pas ; le cadrage peut en changer) :"]
    for x in d.cards.types:
        own = "".join(f" ; {st} depuis {', '.join(w) or 'aucun état'}" for st, w in x.sources)
        who = f", handler {_agent(names, x.handler.agent)}" if names is not None and x.handler else ""
        lines.append(f"- `{x.id}` {x.label}{who} : {' → '.join(x.states)}{own}")
    return lines


def _team(d: Definition) -> list[str]:
    """The board's team as data, its agents' ids (`Definition.team`; their names are `debussy board show`'s): nothing for a board
    that has none (card 42, D)."""
    return ["", "L'équipe du board : " + ", ".join(f"`{a}`" for a in d.team()) + "."] if d.team() else []


def _grouped(groups: tuple[IssueGroup, ...]) -> list[str]:
    """A board's issue groups and pull request groups for its steward: each with its filters in words."""
    lines: list[str] = []
    for kind, title in (("issues", "Ses groupes d'issues"), ("pulls", "Ses groupes de PR")):
        found = [g for g in groups if g.kind == kind]
        if found:
            lines += ["", f"{title} (une carte s'arme depuis l'une d'elles) :", *(f"- `{g.id}` {g.label} : {criteria(g)}" for g in found)]
    return lines


# What Board tells an agent of each form, in the order of its paragraphs: its mention after the artifact, and the paragraph said once
# when a type has one. It is about the card around the form, which Artefact may not say (`APART`), so it stays here.
_TOLD = {
    "questionnaire": (" (un questionnaire)", QUESTIONNAIRE),
    "dag": (" (un DAG)", DAG),
    "captures": (" (des captures)", CAPTURES),
    "prototype": (" (un prototype)", PROTOTYPE),
    "server": (" (un serveur)", SERVER),
}
_LINK = " (un lien)"


def _typed(t: CardType, recipes: tuple[Recipe, ...] = ()) -> list[str]:
    """A card type for a session: its artifacts (a questionnaire or a walkthrough said so, with its grammar), its decisions
    and their options, its journal's kinds and who writes them."""
    lines = [f"## Le type de carte « {t.label} » (`{t.id}`)"]
    if t.artifacts:
        lines += ["", "Ses artefacts (des fichiers, ou des liens, déposés sur une carte) :"]
        shown = {f: mention for f, (mention, _) in _TOLD.items()} | {"link": _LINK}
        suspends = {
            "optional": " (interactif si tu le déposes avec l'indicateur « interactive » du dépôt : le verdict attend le retour du Directeur)",
            "always": " (interactif : son dépôt suspend le verdict jusqu'à la réponse du Directeur)",
        }
        for a in t.artifacts:
            lines.append(
                f"- `{a.id}` {a.label}" + (" (une visite)" if a.walkthrough else shown.get(a.form, "")) + suspends.get(a.interactive, "")
            )
            if a.description:
                lines.append("  " + a.description.replace("\n", "\n  "))
            if r := next((r for r in recipes if r.id == a.recipe), None):
                where = f", dans `{r.cwd}`" if r.cwd else ""
                lines.append(f"  Recette `{r.id}` « {r.label} » : `{' '.join(r.argv)}`{where}")
            if r and FORMS[a.form].recipe == "produces":
                lines.append(
                    "  Produit par sa recette : Debussy la lance quand tu la demandes et dépose ce qu'elle écrit dans `{out}`, au commit qu'il lit ;"
                    " il ne se dépose pas à la main, et ton manifeste ne dit pas de commit."
                )
            if r and FORMS[a.form].recipe == "merges":
                lines.append("  Lancée par le Directeur depuis la carte, PR par PR ; le résultat t'est dit par un message.")
            if a.publish:
                lines.append("  Publiée par le Directeur depuis la carte, PR par PR.")
            if a.skill:
                lines.append(f"  Recette : charge le skill `{a.skill}` avant de le produire et de le déposer ; il sait comment.")
        forms = {a.form for a in t.artifacts}
        lines += [paragraph for form, (_, paragraph) in _TOLD.items() if form in forms]
        lines += [WALKTHROUGH] if any(a.walkthrough for a in t.artifacts) else []
    if t.decisions:
        lines += ["", "Ses décisions :"]
        for x in t.decisions:
            on = ", ".join(a.label + (" (s'il est déposé)" if a.optional else "") for a in t.artifacts if a.id in x.on)
            options = ", ".join(
                f"`{o.id}` {o.label}" + (" (verte)" if o.green else "") + (" (avec une note)" if o.note else "") for o in x.options
            )
            lines.append(f"- `{x.id}` {x.label}" + (f", sur {on}" if on else "") + f", prise par le Directeur : {options}")
    if t.journal:
        lines += ["", "Ce que son journal prend :"]
        for k in t.journal:
            who = {DIRECTOR_ONLY: "le Directeur seul", SESSION_ONLY: "une session seule"}.get(k.by, "le Directeur ou une session")
            line = f"- `{k.id}` {k.label}, écrit par {who}"
            if k.answers:
                line += f" : répond à `{k.answers}`"
            if answered := t.answering(k.id):
                line += (" : " if not k.answers else " ; ") + "attend une réponse (" + ", ".join(f"`{a.id}`" for a in answered) + ")"
            lines.append(line)
    return lines


def unreadable(id: str, problem: str) -> str:
    """Why a board's active definition no longer reads, and how to see and check it: what its steward is told before each message
    while it does not read."""
    path = f"boards/{id}.toml"
    return (
        f"Le board `{id}` ne se lit plus : sa définition active ne suit plus la grammaire de Debussy ({problem}). Ses cartes attendent"
        f" qu'il soit réparé. Sa définition : `debussy board show --id {id} --definition` ; son fichier, `{path}`, se vérifie par"
        f" `debussy board check --file {path}`, et Debussy l'adopte à sa prochaine passe dès qu'il se lit."
    )


def repair(id: str, problem: str) -> str:
    """What the steward of a board whose definition no longer reads is told first, in place of its brief: why, the grammar (this
    module's) and where its method is. Its file's instructions no longer read either: its role is the core's."""
    return "\n".join(
        [
            unreadable(id, problem),
            "",
            "## La grammaire d'un board (TOML)",
            _grammar(),
            "",
            "Le skill `manage-board` dit comment le réparer.",
        ]
    )


def type_prompt(id: str, type: str, label: str, wanted: str) -> str:
    """What a board's steward is told when the Director asks for a card type: the file, what the Director wants, the grammar, two facts
    (the first type is the home type, Debussy adopts the file at its next pass) and where its method is."""
    path = f"boards/{id}.toml"
    return "\n".join(
        [
            f"Le Directeur demande un type de carte pour ce board : `{type}` (« {label} »). Il s'écrit dans `{path}`.",
            "",
            "## Ce qu'il veut",
            wanted.strip() or f"Un type « {label} » : propose-lui son chemin parmi les états du board et ce qu'une carte de ce type porte.",
            "",
            "## La grammaire d'un board (TOML)",
            _grammar(),
            "",
            "Le premier type reste celui d'une carte qui n'en nomme pas. Debussy l'adopte à sa prochaine passe.",
            "Le skill `manage-board` dit comment l'écrire.",
        ]
    )


def _grammar() -> str:
    """The grammar of a board's file as `grammar`'s docstring writes it, for a session that writes one."""
    return "\n".join(
        line.removeprefix("    ") for line in (grammar.__doc__ or "").split("is this module's:", 1)[-1].strip("\n").splitlines()
    )


def founding(id: str, name: str, brief: str, instance: str, repository: str = "") -> str:
    """What the Board Steward of a board just initiated is told first (ADR 0065, D9): the file to write in the instance's repository, what
    the Director wants (its repository, when it is not the instance's Product), the looks to choose from, the grammar (`grammar`'s) with
    the starter as an example. How to write, check and keep the file is its agent's instructions (ADR 0017, A12)."""
    path = f"boards/{id}.toml"
    return "\n".join(
        [
            f"Le board `{id}` (« {name} ») de l'instance {instance} est à écrire : son fichier `{path}`, dans ce dépôt (ton dossier de travail).",
            "",
            "## Ce que le Directeur veut",
            brief.strip() or f"Un board « {name} », à partir de l'exemple ci-dessous.",
            "",
            f'Son dépôt : `{repository}`, un `[[repositories]]` à `default = true` : `id = "…"` (un mot), `repository = "{repository}"`.'
            if repository
            else "Son dépôt : le Product de l'instance, sans `[[repositories]]`.",
            "",
            f"Les icônes : {', '.join(ICONS)}.",
            f"Les couleurs : {', '.join(COLORS)}.",
            "",
            "## La grammaire d'un board (TOML)",
            _grammar(),
            "",
            "## Un exemple (la définition de départ)",
            starter(name).rstrip(),
        ]
    )
