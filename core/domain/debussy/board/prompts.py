"""prompts: what the Board brick tells its agents first (the data of their birth, where to read it again and, for now, the grammars pushed to
the stewards that write a board's file; never what to do, which is their agent's instructions, written in the instance's agent from a
template: ADR 0017, A12), pure: the steward of a board (`brief`; when its board is initiated, `founding`; when its file no longer reads,
`unreadable` and `repair`; when it is asked a card type, `type_prompt`), the handler of a card (`handler`, which sends it to
`workflow` and `card_type`, the board's two reads), the stage steward of a state (`stage`) and a task
steward (`task_steward`). In French, as the Director reads them. The board is described in a few lines from its definition
(`definition.Definition`); the grammar given to a steward is `grammar`'s docstring."""

from __future__ import annotations

from debussy.artifact import BACKGROUND_MAX, CONTEXT_MAX, NODE_QUESTIONS_MAX, NODES_MAX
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
from debussy.cycle import DIRECTOR_ONLY, SESSION_ONLY, CardType

QUESTIONNAIRE = (
    "Un questionnaire se dépose comme un fichier TOML : des `[[questions]]`, chacune avec `id` (un mot), `text` (le titre, une ligne),"
    ' `context`, `options` (deux au moins, `{ id = "…", label = "…" }`) et, au choix, `background`, `recommend` (l\'option que tu'
    " conseilles) et `why`. `context` est la description, toujours affichée sous le titre, en Markdown : 2 à 3 lignes, environ 250"
    f" caractères ({CONTEXT_MAX} au plus), qui disent ce qui est demandé et ce qu'engage chaque option. `background` est le contexte"
    f" élargi : du Markdown, {BACKGROUND_MAX} caractères au plus, que la console replie sous la description et que le Directeur ouvre"
    " s'il en a besoin ; une question simple n'en a pas. Le titre et `context` se suffisent, le contexte élargi replié : le Directeur"
    " répond souvent plus tard, sans ta session ni le cadrage sous les yeux. `context` ne renvoie pas à `background` (pas de « voir plus"
    " bas ») : le contexte élargi ajoute, il ne remplace pas. `text` ne commence pas par un numéro (« Q1. », « 2) ») : le dépôt le"
    " refuse. Aucun renvoi (« Q1 », « S1 ») sans dire ce qu'il désigne, ni dans `text` ni dans `context` : le dépôt ne le voit pas, ta"
    " relecture le tient. Le Directeur répond"
    " question par question ; chaque réponse t'est dite par un message, et ne déplace pas la carte. Un questionnaire est interactif : son"
    " dépôt suspend le verdict tant qu'une question n'a pas de réponse ; après la réponse, redépose les pièces du verdict."
)

DAG = (
    f"Un DAG se dépose comme un fichier TOML, toujours entier : des `[[nodes]]`, les boîtes ({NODES_MAX} au plus), chacune avec `id` (un"
    " mot), `label` (son titre, une ligne), `needs` (les boîtes à traiter avant elle : trois au plus, la console n'en montre pas davantage)"
    " et, au choix, `context` (ce que la boîte décide, en Markdown, court), puis ses questions, des `[[nodes.questions]]` (de 1 à"
    f" {NODE_QUESTIONS_MAX}), chacune au format d'une question de questionnaire ; `after` n'y vise qu'une question de la même boîte, et un"
    " id de question est unique dans tout le fichier. Une boîte sans questions est en pointillé : tu la précises quand les boîtes dont elle"
    " a besoin sont traitées. Le Directeur répond souvent plus tard, sans ta session ni le cadrage sous les yeux : un `label`, un `context`"
    " et un texte de question se suffisent. Aucun renvoi (« S1 », « T3 », « la tranche 2 ») sans dire ce qu'il désigne : le dépôt ne le"
    " voit pas, ta relecture le tient. Le Directeur envoie une boîte entière ; tu reçois un message par boîte, avec ses réponses et ce"
    " qu'elle débloque. Relis alors l'état de la carte et le fichier courant, puis redépose le fichier entier, une fois par run : précise"
    " les pointillés débloqués, ne touche pas sans raison aux autres boîtes. Une boîte traitée garde ses réponses tant que ses questions"
    " ne changent pas (id, texte, options, `after`) ; leur ordre, son titre, ses besoins et les textes d'aide restent libres. Pour changer"
    ' ses questions, écris `reopen = true` sur la boîte ; pour la retirer, `dropped = ["<id>"]` en tête du fichier ; sans cela, le dépôt'
    " est refusé, et un `reopen` ou un `dropped` sans objet aussi. Une note seule est une réponse : si tu y lis un refus, rouvre la boîte."
    " Renvoyer une boîte ne rouvre rien d'autre : rouvre toi-même ce qui ne tient plus. Toi seul déposes le DAG : un délégué t'en rend le"
    " contenu. Le verdict n'est demandé que lorsque chaque boîte est traitée et que tes pièces ont été redéposées après le dernier envoi."
)

SERVER = (
    "Un serveur n'est pas un fichier : tu y dépose seulement « prêt à regarder, à ce commit » (le commit, et en option le chemin de la page"
    " où s'ouvre l'application, `/…`). Pousse ce commit, et installe ce que le serveur demande : Debussy ne le fait pas. Le Directeur lance"
    " lui-même le serveur dans la console, sur le dossier de travail de la carte tel qu'il est, et l'arrête ; tu ne le lances ni ne l'arrêtes."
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
    " mot, la clé de l'écran ; `description` : une ligne, ce qu'elle montre ; `side` : before ou after ; facultatifs : `expect` : ce qu'on"
    " doit y voir, `ref` : le commit ou la branche dont elle est tirée). L'ordre des `[[shots]]` est l'ordre du flux : la console parcourt"
    " les clés dans cet ordre, l'avant et l'après de chacune côte à côte. N'écris pas de `config` : sans elle, la capture est prise dans la"
    " config de référence que le board déclare (`default` de l'artefact) ; n'en donne une (`\"axe=valeur,…\"`, une valeur pour chaque axe"
    " déclaré dans `axes`) que pour une capture hors du flux que le Directeur a demandée. En tête du manifeste, `commit` dit le commit où"
    " les captures sont prises, tel que tu le déclares : deux dépôts au même commit sont une seule version, un commit nouveau en ouvre"
    " une autre ; sans `commit`, chaque dépôt est sa propre version. Le Directeur commente une capture ; chaque"
    " commentaire t'est dit par un message. Corriger des écrans, c'est redéposer tout le flux des captures au nouveau commit : un commit nouveau"
    " ouvre une nouvelle version, et un dépôt partiel laisserait manquer les écrans conformes."
)


def _own(own: str, asked_from: str) -> list[str]:
    """Where the instance's own board is, when it has one (`own`, its id: ADR 0101), and the key a request for an evolution made from
    here carries; nothing without one. Data, not a rule: what to do with it is the agents' instructions (ADR 0017, A12)."""
    return (
        [f"Le board de l'instance : `{own}` ; une demande d'évolution y est une carte : `debussy card request --from {asked_from}`."]
        if own
        else []
    )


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
            *([f"Les requêtes qu'on t'adresse sont les cartes du board `{requests}`."] if requests else []),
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


def talk(id: str, d: Definition, workdir: str) -> str:
    """What a recruit is told first when the Director talks to it about a board, after its own brief (card 42, ADR 0079): whom it speaks
    to, the board (its name, a line of its description), where its clone is, and where to read the rest.
    Data and pointers: what the recruit may read and what it leaves alone is its agent's instructions (ADR 0017, A12); no card, no post's brief."""
    about = d.description.strip().splitlines()[0] if d.description.strip() else ""
    return "\n".join(
        [
            f"## Conversation sur le board « {d.name} » (`{id}`)",
            "",
            "Tu parles au Directeur, depuis ce board : ce n'est pas le travail d'une carte.",
            *([about] if about else []),
            "",
            f"Son dépôt est à `{workdir}`.",
            f"Le board, son équipe et son journal : `debussy board show --id {id}`.",
        ]
    )


def workflow(id: str, d: Definition) -> str:
    """The board's workflow for a session: its cards' states in order, whence each is entered and what it takes, and its card types."""
    return "\n".join(_described(id, d))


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
    if d.former:
        lines += [
            "",
            f"Son fichier `boards/{id}.toml` dit encore une ancienne forme, lue encore une version : il est à réécrire, place par place.",
        ]
        lines += [
            f"- `{f.place}` : écris `{f.now}` à la place."
            if f.now
            else f"- `{f.place}` : retire-la (une décision est toujours prise par le Directeur)."
            for f in d.former
        ]
    lines += ["", "Ses états, dans l'ordre :"]
    for s in d.cards.states:
        line = f"- `{s.id}` {s.label}" + (" (une carte y naît)" if s.id == d.cards.start else "")
        line += {"success": " (une carte y a fini, réussie)", "failure": " (une carte y a fini, échouée)"}.get(s.end, "")
        line += " (ses cartes s'affichent repliées)" if s.fold else ""
        if s.steward:
            line += f" (son stage steward, {s.steward.agent}, est prévenu de chaque carte qui y entre"
            line += f", une fois qu'elle y est restée {s.steward_after} min)" if s.steward_after else ")"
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


def _team(d: Definition) -> list[str]:
    """The board's team as data, its agents' ids (`Definition.team`; their names are `debussy board show`'s): nothing for a board
    that has none (card 42, D)."""
    return ["", "L'équipe du board : " + ", ".join(f"`{a}`" for a in d.team()) + "."] if d.team() else []


def _grouped(groups: tuple[IssueGroup, ...]) -> list[str]:
    """A board's issue groups for its steward: each with its filters in words."""
    if not groups:
        return []
    return [
        "",
        "Ses groupes d'issues (une carte s'arme depuis l'une d'elles) :",
        *(f"- `{g.id}` {g.label} : {criteria(g)}" for g in groups),
    ]


_FORM_NOTE = {"questionnaire": " (un questionnaire)", "captures": " (des captures)", "dag": " (un DAG)"}


def _typed(t: CardType, recipes: tuple[Recipe, ...] = ()) -> list[str]:
    """A card type for a session: its artifacts (a questionnaire said so, with its grammar), its decisions
    and their options, its journal's kinds and who writes them."""
    lines = [f"## Le type de carte « {t.label} » (`{t.id}`)"]
    if t.artifacts:
        lines += ["", "Ses artefacts (des fichiers, ou des liens, déposés sur une carte) :"]
        shown = {
            "questionnaire": " (un questionnaire)",
            "link": " (un lien)",
            "captures": " (des captures)",
            "prototype": " (un prototype)",
            "dag": " (un DAG)",
            "server": " (un serveur)",
        }
        suspends = {
            "optional": " (interactif si tu le déposes avec l'indicateur « interactive » du dépôt : le verdict attend le retour du Directeur)",
            "always": " (interactif : son dépôt suspend le verdict jusqu'à la réponse du Directeur)",
        }
        for a in t.artifacts:
            lines.append(f"- `{a.id}` {a.label}" + shown.get(a.form, "") + suspends.get(a.interactive, ""))
            if a.description:
                lines.append("  " + a.description.replace("\n", "\n  "))
            if r := next((r for r in recipes if r.id == a.recipe), None):
                where = f", dans `{r.cwd}`" if r.cwd else ""
                lines.append(f"  Recette `{r.id}` « {r.label} » : `{' '.join(r.argv)}`{where}")
            if r and a.form in ("captures", "file"):
                lines.append(
                    "  Produit par sa recette : Debussy la lance quand tu la demandes et dépose ce qu'elle écrit dans `{out}`, au commit qu'il lit ;"
                    " il ne se dépose pas à la main, et ton manifeste ne dit pas de commit."
                )
            if a.skill:
                lines.append(f"  Recette : charge le skill `{a.skill}` avant de le produire et de le déposer ; il sait comment.")
        if any(a.form == "questionnaire" for a in t.artifacts):
            lines += [QUESTIONNAIRE]
        if any(a.form == "dag" for a in t.artifacts):
            lines += [DAG]
        if any(a.form == "captures" for a in t.artifacts):
            lines += [CAPTURES]
        if any(a.form == "prototype" for a in t.artifacts):
            lines += [PROTOTYPE]
        if any(a.form == "server" for a in t.artifacts):
            lines += [SERVER]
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
            f"3. Commite `{path}` seul, sur la branche courante.",
            "Ne touche à aucun autre fichier.",
        ]
    )


def type_prompt(id: str, type: str, label: str, wanted: str) -> str:
    """What a board's steward is told when the Director asks for a card type: the entry to write in the board's file (the first type is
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
            f"3. Commite `{path}` seul, sur la branche courante.",
            "4. Debussy l'adopte à sa prochaine passe. Réponds en quelques lignes : son chemin, et ce qu'une carte de ce type porte.",
            "Ne touche à aucun autre fichier.",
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
