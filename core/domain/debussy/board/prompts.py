"""prompts: what the Board brick tells its agents first, pure: the master of a board (`brief`, and when its file no longer reads,
`unreadable` and `repair`), the author of a board (`author_prompt`) and of a card type (`type_prompt`), the orchestrator of a card
(`orchestration`, which sends it to `workflow` and `card_type`, the board's two reads) and of a lane (`lane_orchestration`), and the stage master of a state (`stage`); each after the instructions of its role
(`INSTRUCTIONS`, `AUTHORING`, `ORCHESTRATION`, `LANE_ORCHESTRATION`). In French, as the Director reads them. The board is described
in a few lines from its definition (`definition.Definition`); the grammar given to an author is `grammar`'s docstring."""

from __future__ import annotations

from debussy.board import grammar
from debussy.board.definition import Cycle, Definition
from debussy.board.grammar import starter
from debussy.board.model import (
    COLORS,
    DIRECTOR_ONLY,
    ICONS,
    SESSION_ONLY,
    CardType,
    IssueGroup,
    criteria,
)

INSTRUCTIONS = "Tu es le master de ce board : tu veilles sur lui tout entier, où en sont ses cartes et ce qui les retient, et tu en rends compte au Directeur."


AUTHORING = (
    "Tu es l'auteur d'un board de Debussy : tu écris son fichier dans le dépôt de l'instance, selon la grammaire d'un board, tu le"
    " vérifies et tu le commites, sans toucher à rien d'autre."
)


ORCHESTRATION = (
    "Tu es l'orchestrateur de cette carte : tu fais le travail qu'elle demande, en le déléguant à des sessions s'il le faut, tu déposes"
    " ses artefacts, tu demandes les décisions qu'il lui faut et tu la fais avancer d'état en état."
)


LANE_ORCHESTRATION = (
    "Tu es l'orchestrateur de cette lane : tu la fais avancer d'état en état, tu tiens ses cartes en mouvement par leurs orchestrateurs,"
    " tu déposes ses artefacts, tu poses ses questions au Directeur et tu demandes les décisions qu'il lui faut, sans jamais décider à sa place."
)


QUESTIONNAIRE = (
    "Un questionnaire se dépose comme un fichier TOML : des `[[questions]]`, chacune avec `id` (un mot), `text`, `options` (deux au moins,"
    ' `{ id = "…", label = "…" }`) et, au choix, `context`, `recommend` (l\'option que tu conseilles) et `why`. Le Directeur répond'
    " question par question ; chaque réponse t'est dite par un message, et ne déplace pas la carte. Un questionnaire est interactif : son"
    " dépôt suspend le verdict tant qu'une question n'a pas de réponse ; après la réponse, redépose les pièces du verdict."
)

PROTOTYPE = (
    "Un prototype se dépose comme un seul fichier `.html`, en UTF-8, de 200 Ko au plus : une page autonome (son script et son style"
    " dedans, ses images en `data:`). La console la joue dans un cadre isolé : sans requête réseau (ni fetch, ni ressource, ni script"
    ' externes), sans accès à la console. Le Directeur l\'essaie, et la page lui propose une réponse par `parent.postMessage(message, "*")`'
    " (la cible est `*` : un cadre isolé n'a pas d'origine, et n'envoie que des données) : un choix, `{type: \"choice\", artifact: <la"
    ' ligne du questionnaire que tu as déposé avant>, question: "<id>", option: "<id>", note: "…"}` (la note est facultative), qui'
    ' répond à la question de ce questionnaire ; ou une note libre, `{type: "note", text: "…"}`, une ligne `prototype-answer` du journal'
    " (si le type de ta carte la déclare). `question` et `option` font 200 caractères au plus, une note 4000 ; un autre message est ignoré."
    " Rien n'est écrit sur le seul message : la console montre au Directeur ce que le prototype propose, et le retour ne part qu'à son clic"
    " sur Envoyer. Un seul message attend à la fois, le dernier remplace le précédent : n'en envoie pas deux d'affilée. La page ne sait"
    " pas si son message a été accepté ou refusé (le refus du core n'est montré qu'au Directeur) : ne bâtis pas sur un accusé. Chaque retour"
    " envoyé t'est dit par un message ; le dernier compte ; il ne déplace pas la carte. Dépose-le avec l'indicateur « interactive » du dépôt (voir l'aide de `card artifact`) quand tu attends le"
    " retour du Directeur : le verdict est suspendu jusqu'à son choix ou sa note, puis redépose les pièces du verdict."
)

CAPTURES = (
    "Des captures se déposent par un fichier TOML, le manifeste, et les images qu'il décrit : un `[[shots]]` par image (`file`, `key` : un"
    " mot, la clé de l'écran ; `description` : une ligne, ce qu'elle montre ; `side` : before ou after ; facultatifs : `config`, `\"axe=valeur,…\"`, une valeur"
    " pour chaque axe que le board déclare sur l'artefact (`axes`), refusée sans axe déclaré ou hors des valeurs permises,"
    " `expect` : ce qu'on doit y voir, `ref` : le commit ou la branche dont elle est tirée). Debussy lie le dépôt au commit où est la"
    " branche de la carte (`card-<n>`, dans le clone du board), qu'il faut donc avoir commité avant : deux dépôts au même commit sont une"
    " seule version, un commit nouveau en ouvre une autre ; sans branche, le dépôt est refusé. Le Directeur commente une capture ; chaque"
    " commentaire t'est dit par un message."
)


def brief(id: str, d: Definition, cards: str = "", groups: tuple[IssueGroup, ...] = ()) -> str:
    """What a board's master is told first, its role saying what it is (ADR 0032): the board in a few lines (and its issue groups, which
    the ledger keeps), how it reads and moves the cards (`cards`, in the Card brick's words: the board names no card command), and how it
    reads the board."""
    return "\n".join(
        [
            *_described(id, d),
            *_grouped(groups),
            "",
            *([cards] if cards else []),
            f"Le board lui-même et son journal : `debussy board show --id {id}` ; ce que tu constates ou décides pour le board, "
            f'note-le à son journal : `debussy board note --id {id} "…"`.',
            "",
            "Après ta première réponse, donne un titre à cette conversation, en quelques mots sur une ligne : "
            '`debussy session annotate --title "…"`. Retitre-la quand le sujet change.',
        ]
    )


# What an orchestrator is told of testing, when its board declares test steps (ADR 0052): through `debussy test`, which runs them and queues
# the heavy ones, and `debussy run` for any other heavy command (Queue is below Board: its commands may be named here). The steps themselves are
# not copied: `--list` says them as the file says them now. A guard against forgetting, not a boundary (ADR 0018).
TESTING = [
    "",
    "## Tester",
    "Pour lancer les tests de ce board, utilise `debussy test` : il lance les étapes que le board déclare, dans l'ordre, et s'arrête à la première qui échoue ; les étapes lourdes passent par la file de la machine. `debussy test --list` dit ce qu'il lance, sans rien lancer.",
    "Pour toute autre commande lourde (suite e2e, build, tests complets), lance-la par `debussy run -- <commande>`, jamais directement.",
    "Si l'appel risque de durer plus de deux minutes, ajoute `--detach` (`debussy test --detach`, `debussy run --detach -- <commande>`) puis suis le job avec `debussy run wait --id N` et `debussy run output --id N`.",
    "Avant de lancer la suite, lance d'abord le test le plus étroit qui couvre ton changement.",
]


def orchestration(id: str, d: Definition, t: CardType) -> str:
    """What the orchestrator of a card of type `t` is told first, before its card, its role saying what it is (ADR 0032): not the board,
    but how to find its bearings at the start of its assignment, with two commands (`workflow` and `card_type` say what they print)."""
    return "\n".join(
        [
            f"## Le board « {d.name} » (`{id}`)",
            "",
            "Au début de ton assignation, oriente-toi avec deux commandes :",
            f"- `debussy board show --id {id} --workflow` : les états du board, d'où l'on entre dans chacun, ce qu'il faut pour y entrer, ses types de carte ;",
            f"- `debussy board show --id {id} --card-type {t.id}` : le type de ta carte (`{t.id}`), ce qu'elle porte et ce que prend son journal.",
            *(TESTING if d.tests else []),
        ]
    )


def workflow(id: str, d: Definition) -> str:
    """The board's workflow for a session: its cards' states in order, whence each is entered and what it takes, and its card types."""
    return "\n".join(_described(id, d))


def card_type(t: CardType) -> str:
    """A card type for a session: what its cards carry (artifacts, decisions) and what their journal takes."""
    return "\n".join(_typed(t))


def stage(id: str, d: Definition, state: str) -> str:
    """What the stage master of a state is told first, before its first card, its role saying what it is (ADR 0040): the board in a few
    lines and the state it watches, which it hears of each card that enters."""
    return "\n".join(
        [
            *_described(id, d),
            "",
            f"Tu es le stage master de l'état `{state}` : tu es prévenu de chaque carte qui y entre, et des cartes qui y sont déjà.",
        ]
    )


def archivist(id: str, d: Definition) -> str:
    """What the instance's archivist is told first, before its first card (ADR 0055): the board in a few lines and what it is for. The
    commands it needs are in each message, written by the Card brick: this brief names none."""
    return "\n".join(
        [
            *_described(id, d),
            "",
            "Tu es l'archiviste de l'instance : tu es prévenu de chaque carte restée un temps à un état de fin, sur n'importe quel board.",
            "Chaque message te dit la carte et les commandes pour la relire, en garder un récap et l'archiver. Tu ne déplaces aucune carte"
            " et tu n'inventes aucun chiffre : ceux du récap sont ajoutés par Debussy.",
        ]
    )


def task_master(id: str, d: Definition, pool: int) -> str:
    """What a task master is told first, before its first card, its role saying what it is (ADR 0046): the board in a few lines and
    what it does: it keeps up to `pool` cards, is told of each that stopped without a word, and asks its orchestrator to say why. The
    commands it needs are in each message, written by the Card brick: this brief names none."""
    return "\n".join(
        [
            *_described(id, d),
            "",
            f"Tu es un task master de ce board : tu gardes jusqu'à {pool} cartes et tu es prévenu de chacune qui s'est arrêtée sans un mot.",
            "Chaque message te dit la carte, depuis quand elle est arrêtée et les commandes pour la relire et la relancer : relis-la, puis"
            " demande à son orchestrateur de dire pourquoi. Tu ne déplaces aucune carte et tu ne décides de rien à la place du Directeur.",
        ]
    )


def handover(name: str, said: str) -> str:
    """What a relief is told first, after its brief: whom it relieves, and the handover the one that leaves wrote in the board's
    journal (ADR 0042, D5)."""
    return "\n".join(
        [
            f"Tu prends la relève de {name}, dont le contexte s'est rempli. Sa passation, au journal du board :",
            "",
            said,
            "",
            "Tout ce que le board a vécu est dans son journal : `debussy board show`.",
        ]
    )


def lane_orchestration(id: str, d: Definition, t: CardType) -> str:
    """What the orchestrator of a lane of type `t` is told first, before its lane, its role saying what it is: the board in a few
    lines (its cards' states, which its lane's cards go through), the cycle of its lanes, and its type: where its branch is named, what
    wakes it, what its lane carries and what its journal takes."""
    wakes = ", ".join(t.wake) or "tous"
    return "\n".join(
        [
            *_described(id, d),
            "",
            *_cycled(d.lanes),
            "",
            *_typed(t, "lane"),
            "",
            f"Sa branche est `{t.branch}/<id de la lane>` ; tu es réveillé par les cartes qui entrent dans l'un de ces états : {wakes}.",
        ]
    )


def _cycled(c: Cycle) -> list[str]:
    """The cycle of the lanes for a session: its states (whence, what it takes to enter), and its types of lane."""
    lines = ["Les états d'une lane, dans l'ordre :"]
    for s in c.states:
        line = f"- `{s.id}` {s.label}" + (" (une lane y naît)" if s.id == c.start else "")
        line += {"success": " (une lane y a fini, réussie)", "failure": " (une lane y a fini, échouée)"}.get(s.end, "")
        if s.sources is not None:
            line += f" ; depuis {', '.join(s.sources) or 'aucun état'}"
        if s.when:
            line += f" ; il faut {' et '.join(c.describe(x) for x in s.when)}"
        lines.append(line)
    lines += ["", "Ses types de lane :"]
    for x in c.types:
        own = "".join(f" ; {st} depuis {', '.join(w) or 'aucun état'}" for st, w in x.sources)
        lines.append(f"- `{x.id}` {x.label} : {' → '.join(x.states)}{own}")
    return lines


def _described(id: str, d: Definition) -> list[str]:
    """The board for a session: its cards' states (whence, what it takes to enter), and its card types."""
    lines = [f"## Le board « {d.name} » (`{id}`)"]
    if d.description:
        lines += [d.description]
    if d.migration:
        lines += [
            "",
            f"Son fichier `boards/{id}.toml` dit encore `repository` dans `[board]` : il est à migrer. Retire cette clé et écris à la place :",
            "",
            d.migration.rstrip(),
            "",
            f"Puis `debussy board check --file boards/{id}.toml`, et commite.",
        ]
    lines += ["", "Ses états, dans l'ordre :"]
    for s in d.cards.states:
        line = f"- `{s.id}` {s.label}" + (" (une carte y naît)" if s.id == d.cards.start else "")
        line += {"success": " (une carte y a fini, réussie)", "failure": " (une carte y a fini, échouée)"}.get(s.end, "")
        line += " (ses cartes s'affichent repliées)" if s.fold else ""
        if s.master:
            held = ", ".join(a for a, _ in s.master.agents)
            line += f" (son stage master, {held}, est prévenu de chaque carte qui y entre"
            line += f", une fois qu'elle y est restée {s.master_after} min)" if s.master_after else ")"
        if s.sources is not None:
            line += f" ; depuis {', '.join(s.sources) or 'aucun état'}"
        if s.when:
            line += f" ; il faut {' et '.join(d.cards.describe(c) for c in s.when)}"
        lines.append(line)
    if not d.cards.types:
        return [*lines, "", "Pas encore de type de carte : aucune carte ne s'y pose (`debussy board type` en demande un)."]
    lines += ["", "Ses types de carte (le premier est celui d'une carte qui n'en nomme pas ; le cadrage peut en changer) :"]
    for x in d.cards.types:
        own = "".join(f" ; {st} depuis {', '.join(w) or 'aucun état'}" for st, w in x.sources)
        lines.append(f"- `{x.id}` {x.label} : {' → '.join(x.states)}{own}")
    return lines


def _grouped(groups: tuple[IssueGroup, ...]) -> list[str]:
    """A board's issue groups for its master: each with its filters in words."""
    if not groups:
        return []
    return [
        "",
        "Ses groupes d'issues (une carte s'arme depuis l'une d'elles) :",
        *(f"- `{g.id}` {g.label} : {criteria(g)}" for g in groups),
    ]


_FORM_NOTE = {"questionnaire": " (un questionnaire)", "captures": " (des captures)"}


def _typed(t: CardType, noun: str = "carte") -> list[str]:
    """A card type (a lane type, `noun` "lane") for a session: its artifacts (a questionnaire said so, with its grammar), its decisions
    and their options, its journal's kinds and who writes them."""
    lines = [f"## Le type de {noun} « {t.label} » (`{t.id}`)"]
    if t.artifacts:
        lines += ["", f"Ses artefacts (des fichiers, ou des liens, déposés sur une {noun}) :"]
        shown = {
            "questionnaire": " (un questionnaire)",
            "link": " (un lien : `--url`, pas `--file`)",
            "captures": " (des captures)",
            "prototype": " (un prototype)",
        }
        suspends = {
            "optional": " (interactif si tu le déposes avec l'indicateur « interactive » du dépôt : le verdict attend le retour du Directeur)",
            "always": " (interactif : son dépôt suspend le verdict jusqu'à la réponse du Directeur)",
        }
        for a in t.artifacts:
            lines.append(f"- `{a.id}` {a.label}" + shown.get(a.form, "") + suspends.get(a.interactive, ""))
            if a.description:
                lines.append("  " + a.description.replace("\n", "\n  "))
        if any(a.form == "questionnaire" for a in t.artifacts):
            lines += [QUESTIONNAIRE]
        if any(a.form == "captures" for a in t.artifacts):
            lines += [CAPTURES]
        if any(a.form == "prototype" for a in t.artifacts):
            lines += [PROTOTYPE]
    if t.decisions:
        lines += ["", "Ses décisions :"]
        for x in t.decisions:
            on = ", ".join(a.label for a in t.artifacts if a.id in x.on)
            who = "le Directeur seul" if x.by == DIRECTOR_ONLY else "le Directeur ou une session"
            options = ", ".join(
                f"`{o.id}` {o.label}" + (" (verte)" if o.green else "") + (" (avec une note)" if o.note else "") for o in x.options
            )
            lines.append(f"- `{x.id}` {x.label}" + (f", sur {on}" if on else "") + f", prise par {who} : {options}")
    if t.journal:
        lines += ["", "Ce que son journal prend :"]
        for k in t.journal:
            who = {DIRECTOR_ONLY: "le Directeur seul", SESSION_ONLY: "une session seule"}.get(k.by, "le Directeur ou une session")
            line = f"- `{k.id}` {k.label}, écrit par {who}"
            if k.answers:
                line += f" : répond à `{k.answers}` (`--to` : la place de la ligne)"
            if answered := t.answering(k.id):
                line += (" : " if not k.answers else " ; ") + "attend une réponse (" + ", ".join(f"`{a.id}`" for a in answered) + ")"
            lines.append(line)
    return lines


def unreadable(id: str, problem: str) -> str:
    """Why a board's active definition no longer reads, and how to see and check it: what its master is told before each message
    while it does not read."""
    path = f"boards/{id}.toml"
    return (
        f"Le board `{id}` ne se lit plus : sa définition active ne suit plus la grammaire de Debussy ({problem}). Ses cartes attendent"
        f" qu'il soit réparé. Sa définition : `debussy board show --id {id} --definition` ; son fichier, `{path}`, se vérifie par"
        f" `debussy board check --file {path}`, et Debussy l'adopte à sa prochaine passe dès qu'il se lit."
    )


def repair(id: str, problem: str) -> str:
    """What the master of a board whose definition no longer reads is told first, in place of its brief: why, the grammar (this
    module's), and how to repair the file with the Director, check it and commit it. Its file's instructions no longer read either:
    its role is the core's."""
    path = f"boards/{id}.toml"
    return "\n".join(
        [
            unreadable(id, problem),
            "",
            "## La grammaire d'un board (TOML)",
            _grammar(),
            "",
            "## Comment le réparer",
            f"1. Lis `{path}` et dis au Directeur, en quelques lignes, ce qui ne se lit plus et ce que tu proposes d'y changer.",
            f"2. Une fois d'accord, corrige `{path}` et vérifie-le : `debussy board check --file {path}` ; jusqu'à ce qu'il passe.",
            f'3. Commite-le seul sur la branche courante : `git add {path} && git commit -m "board {id} : sa définition réparée"`.',
            "Ne touche à aucun autre fichier.",
        ]
    )


def type_prompt(id: str, type: str, label: str, wanted: str) -> str:
    """What a board's master is told when the Director asks for a card type: the entry to write in the board's file (the first type is
    the home type, and stays so), what the Director wants, the grammar, how to check the file and to commit it."""
    path = f"boards/{id}.toml"
    return "\n".join(
        [
            f"Le Directeur demande un type de carte pour ce board : `{type}` (« {label} »). Écris-le dans `{path}`, avec lui si besoin.",
            "",
            "## Ce qu'il veut",
            wanted.strip() or f"Un type « {label} » : propose-lui son chemin parmi les états du board et ce qu'une carte de ce type porte.",
            "",
            "## La grammaire d'un board (TOML)",
            _grammar(),
            "",
            "## Comment faire",
            f"1. Ajoute une entrée `[[types]]` à la fin de `{path}`, `id = \"{type}\"` : le premier type reste celui d'une carte qui n'en"
            " nomme pas. Si son chemin demande un état que le board n'a pas, dis-le au Directeur avant de l'ajouter.",
            f"2. Vérifie-le : `debussy board check --file {path}` ; corrige jusqu'à ce qu'il passe (une erreur dit sa place).",
            f'3. Commite-le seul sur la branche courante : `git add {path} && git commit -m "board {id} : le type {type}"`.',
            "4. Debussy l'adopte à sa prochaine passe. Réponds en quelques lignes : son chemin, et ce qu'une carte de ce type porte.",
            "Ne touche à aucun autre fichier.",
        ]
    )


def _grammar() -> str:
    """The grammar of a board's file as `grammar`'s docstring writes it, for a session that writes one."""
    return "\n".join(
        line.removeprefix("    ") for line in (grammar.__doc__ or "").split("is this module's:", 1)[-1].strip("\n").splitlines()
    )


def author_prompt(id: str, name: str, brief: str, instance: str, repository: str = "") -> str:
    """What the session that creates a board is told: the file to write in the instance's repository, what the Director wants (its
    repository, when it is not the instance's Product), its look to choose, the grammar (`grammar`'s) with the starter as an example,
    how to check the file, and to commit it."""
    path = f"boards/{id}.toml"
    return "\n".join(
        [
            f"Tu crées le board `{id}` (« {name} ») de l'instance {instance} : son fichier `{path}`, dans ce dépôt (ton dossier de travail).",
            "",
            "## Ce que le Directeur veut",
            brief.strip() or f"Un board « {name} » : pars de l'exemple ci-dessous et ajuste-le à son nom.",
            "",
            f'Son dépôt : `{repository}` ; écris un `[[repositories]]` à `default = true` : `id = "…"` (un mot), `repository = "{repository}"`.'
            if repository
            else "Son dépôt est le Product de l'instance : n'écris aucun `[[repositories]]`.",
            "",
            "Donne-lui une allure dans `[board]`, une icône (`icon`) et une couleur (`color`) qui disent ce qu'il fait et le distinguent des"
            " autres boards de l'instance (les fichiers de `boards/`) : le Directeur le repère d'un coup d'œil dans la console.",
            f"Les icônes : {', '.join(ICONS)}.",
            f"Les couleurs : {', '.join(COLORS)}.",
            "",
            "## La grammaire d'un board (TOML)",
            _grammar(),
            "",
            "## Un exemple (la définition de départ)",
            starter(name).rstrip(),
            "",
            "## Comment faire",
            f"1. Écris `{path}` : son id est le nom du fichier, ne le change pas. Il a au moins un type de carte (`[[types]]`).",
            f"2. Vérifie-le : `debussy board check --file {path}` ; corrige jusqu'à ce qu'il passe (une erreur dit sa place).",
            f'3. Commite-le seul sur la branche courante : `git add {path} && git commit -m "board {id} : sa définition"`.',
            "4. Debussy l'enregistre de lui-même à sa prochaine passe. Réponds en quelques lignes : les états, d'où l'on entre dans chacun.",
            "Ne touche à aucun autre fichier.",
        ]
    )
