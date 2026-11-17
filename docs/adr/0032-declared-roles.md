# ADR 0032 — Les rôles déclarés : par l'instance, complétés par un board, traduits pour Claude Code

**Statut** : accepté (2026-11-09) ; amendé par l'ADR 0067 : plus de complément de board, de fonction ni de template résolu, l'agent est le fichier de l'instance seul ; amendé par l'ADR 0042 : le rôle et le persona deviennent l'agent (`agents/<id>.toml`, `[agents.<id>]`). Tranché avec le Directeur, question par question (ses réponses : « roles/<id>.toml » ; un rôle
de board du même id « le complète champ à champ » ; l'ancienne forme « refusée, en disant où écrire » ; le visage, « une image du
dépôt » ; le rôle de l'agent, « l'id du rôle déclaré » ; un rôle changé vaut « à leur prochaine session » ; « chaque champ
remplace » ; le premier message garde « le contexte seul »). Tient la tranche 1 de « Ce qui suit » de l'ADR 0028 et en précise D5.

## Le contexte

L'ADR 0028 a fait de l'agent un rôle tenu pour un owner, mais le rôle n'y est qu'un mot : la brique du dessus donne à la naissance un
modèle, un effort et un brief, et le premier message porte les instructions. Elles s'écrivent en ligne dans le fichier d'un board
(`[master]`, `[types.orchestrator]` : `model`, `instructions`), ou dans le code (`board/model.py`, `instance/upkeep.py`). Le Directeur
veut des rôles qu'on déclare une fois et qu'on nomme, avec ce qu'un agent peut faire (ses skills, ses outils) et, s'il en a un, un
persona : « les orchestrateurs d'un board peuvent tous être Ravel ; ils partagent le persona, jamais la mémoire ».

Ce que Claude Code sait déjà faire (sa documentation, `code.claude.com/docs/en/sub-agents`, `permission-modes`) borne la traduction :
`--agents '{…}' --agent <rôle>` fait jouer à la session un agent défini en JSON (`prompt`, `tools`, `disallowedTools`, `skills`,
`model`, `effort`…), mais un `prompt` non vide **remplace** tout le prompt système de Claude Code ; les sessions de Debussy tournent en
`bypassPermissions`, où une règle `--allowed-tools` n'a aucun effet, quand une règle d'interdiction tient dans tous les modes ; la
définition doit être redonnée à chaque `--resume`.

## Les décisions

**D1. L'instance déclare un rôle par fichier, `roles/<id>.toml`, dans son dépôt ; un board déclare les siens dans son fichier,
`[roles.<id>]`.** L'id est le nom du fichier, un mot comme le rôle d'aujourd'hui. Un fichier par rôle, comme un board : de longues
instructions y tiennent à l'aise, chacune a son historique, et `debussy.toml` reste la définition de l'instance, qu'un redémarrage
applique ; un rôle se relit, lui, chaque fois qu'une session d'un de ses agents démarre (D5).

    instructions = """…"""                  # ce qu'est l'agent : ajouté au prompt système de Claude Code
    skills = ["tdd", "pr"]                   # les skills chargés à son démarrage
    allowed_tools = ["Bash(debussy *)", "Read", "Edit"]   # les seuls outils qu'il a (sans : tous)
    disallowed_tools = ["WebFetch"]          # les outils qu'il n'a jamais
    model = "opus"
    effort = "high"

    [persona]                                # facultatif
    name = "Ravel"
    face = "imagery/ravel.png"               # une image du dépôt de l'instance, par un chemin relatif
    personality = "…"

Dans le fichier d'un board, les mêmes clés sous `[roles.<id>]` et `[roles.<id>.persona]`. Toute clé est connue : une autre est une
erreur, refusée, comme dans le reste de la grammaire.

**D2. Trois couches, complétées champ à champ.** Le core fournit les rôles par défaut (D6) ; `roles/<id>.toml` complète celui du même
id ; le `[roles.<id>]` d'un board complète le résultat pour ce board. Chaque champ écrit remplace tout entier celui d'en dessous, une
liste comme un texte (un board peut retirer un skill de l'instance) ; le persona se complète lui aussi champ à champ. Ce qu'on lit est
ce qui s'applique, sans addition cachée. Un rôle nommé que ni le board, ni l'instance, ni le core ne déclarent est une erreur : le
fichier du board qui le nomme ne se lit pas. Un `roles/<id>.toml` qui ne se lit pas refuse la naissance des agents de ce rôle, en
disant pourquoi.

**D3. Le rôle d'un agent est l'id du rôle déclaré.** Un type de carte qui nomme `dev-lead` donne à ses cartes des orchestrateurs du
rôle `dev-lead`. La **fonction** d'un agent (orchestrateur, master, auteur) est ce que sait son owner : l'orchestrateur d'une carte est
l'agent qu'elle possède ; le master d'un board est son agent `master-<id>`, son auteur `author-<id>`. Les rôles par défaut gardent les
mots d'aujourd'hui (`card-orchestrator`, `board-master`, `board-author`, `instance-master`, `instance`) : un board qui ne nomme rien
voit ses agents naître comme avant. Le rôle d'un agent ne change jamais : un agent né garde le sien quand le board en nomme ensuite un
autre, ou quand le type de sa carte change (ADR 0030) ; les agents nés après prennent le nouveau.

**D4. Le board nomme ses rôles ; l'ancienne forme est refusée.** `[board] master = "<rôle>"` (sans : `board-master`) ; dans un type,
`orchestrator = "<rôle>"` (sans : ses cartes n'en ont pas ; `card-orchestrator` est celui du core). Les tables `[master]` et
`[types.orchestrator]` ne se lisent plus : le fichier qui les écrit est refusé avec ce qu'il faut écrire à la place (« nommez un rôle :
`orchestrator = "<id>"`, et déclarez-le dans `[roles.<id>]` ou `roles/<id>.toml` »), comme l'ADR 0022 l'a fait des clés déplacées.
Le board ne se lit plus jusqu'à ce qu'on le répare, et son master reçoit la consigne de réparation qui existe déjà. Une seule
grammaire, sans date de fin à tenir.

**D5. Au lancement, le rôle se traduit pour Claude Code, par une option de démarrage que Session ne lit pas.** Agent résout le rôle
(D2) quand une session d'un de ses agents démarre, et le donne à Session dans les mots de Claude Code : la définition d'un agent
(`--agents '{"<rôle>": {…}}' --agent <rôle>`) qui porte `tools` (les outils permis : la liste de ce que la session a, qui tient en
`bypassPermissions`, là où `--allowed-tools` ne tiendrait pas), `disallowedTools`, `skills`, `model` et `effort`, et un `prompt` vide ;
les instructions et le persona (« Tu t'appelles Ravel. » et sa personnalité) vont en `--append-system-prompt`, ajoutés au prompt
système de Claude Code au lieu de le remplacer. Session garde cette option avec la session et la redonne à chacun de ses runs, sans la
lire : elle ne nomme ni rôle déclaré ni brique au-dessus d'elle (ADR 0016). Une session garde donc le rôle tel qu'il était à son
démarrage ; un rôle changé vaut pour la session suivante de ses agents. Le modèle et l'effort du rôle restent aussi ceux de la session
(`--model`, `--effort`), qu'elle montre.

**D6. Les rôles par défaut du core.** Les textes qui existent déjà deviennent leurs instructions : `card-orchestrator` (l'orchestration,
`board/model.py`), `board-master` (veiller sur le board), `board-author` (écrire le fichier d'un board), `instance-master` (le master
de l'instance) et `instance` (un sujet de l'instance, `instance/upkeep.py`). Ils sont déclarés par la brique qui fait naître leurs
agents, dans son code, et complétés comme les autres (D2).

**D7. Le premier message garde le contexte seul.** Ce qu'est l'agent est son rôle (D5) ; ce sur quoi il travaille reste ce que la
brique du dessus lui dit en premier : le board décrit, le type de carte, les commandes de carte, la carte ; l'instance, ses fichiers,
comment la redémarrer. Le brief de l'agent (ADR 0028, D4) perd les instructions et garde ce contexte.

**D8. Le visage est une image du dépôt de l'instance.** `face` est le chemin relatif d'un fichier du dépôt, comme l'icône de
l'instance (ADR 0015) ; la grammaire refuse un chemin absolu ou qui sort du dépôt. La console le montrera avec la page d'un agent
(tranche 5 de l'ADR 0028), par la passerelle ; cette tranche le déclare et le vérifie.

## Options écartées

- **Une table `[roles.<id>]` dans `debussy.toml`** : de longs textes s'y entassent, et un rôle changé attendrait le redémarrage.
- **Un rôle de board qui remplace tout entier celui de l'instance**, ou un id réservé à l'instance : écartés par le Directeur, qui veut
  qu'un board puisse ne changer que le modèle, ou que le persona, d'un rôle de l'instance.
- **Des listes qui s'additionnent d'une couche à l'autre** : un board ne pourrait plus retirer un skill ou un outil de l'instance.
- **Lire encore `model` et `instructions` en ligne** : deux grammaires sans date de fin.
- **Un visage calculé** (initiales et couleur) : écarté par le Directeur, qui veut une image.
- **La fonction comme rôle de l'agent**, la déclaration retenue à part : deux mots pour un agent, quand le glossaire dit que le rôle est
  ce qu'est l'agent.
- **Un rôle relu à chaque run** : Session devrait demander la traduction à la brique du dessus à chaque run.
- **Les instructions dans le `prompt` de la définition d'agent** : elles remplaceraient tout le prompt système de Claude Code (ses
  outils, sa façon de travailler).
- **`--allowed-tools` pour les outils permis** : sans effet en `bypassPermissions`.

## Ce qui suit

La politique de l'ADR 0011 (D5-D9) trouvera sa place dans `allowed_tools` : la liste des commandes `debussy` qu'un rôle peut lancer,
engendrée de la même politique. Un rôle qui restreint ses outils doit aujourd'hui garder lui-même `Bash(debussy *)`, sans quoi ses
agents ne peuvent plus parler à Debussy.

## Amendement (2026-11-13, carte 74 « Agent du Core »)

*Proposé, à confirmer par le Directeur.*

**D6 bis. Le Core ne déclare plus de rôle ; il propose des templates.** D6 donnait au Core cinq rôles par défaut (puis l'ADR 0042, les
agents `hr`, `instance-master`, `instance`, `board-master`, `board-author`, `card-orchestrator`, `lane-orchestrator`, `stage-master`),
écrits dans le code des briques : une couche du Core sous celles de l'instance et du board. Il n'y en a plus. Le Core ne porte aucune
identité ni consigne ; le paquet Debussy porte des **templates d'agent**, un fichier d'agent complet (instructions, outils, brief) que
le Directeur **tire** dans `agents/<id>.toml` de l'instance (`debussy instance agents pull`), et d'où le fichier de l'instance fait
foi. Les couches de D2 sont donc deux : l'instance, que le board complète. Un poste dont l'agent n'a pas de fichier est servi par un
**agent générique**, sans instruction, tous les outils de Claude Code.

**D7 bis. Le premier message garde la donnée et les pointeurs, jamais la consigne.** D7 laissait au premier message « le contexte » :
le board, les commandes de carte, comment redémarrer l'instance. Il y avait là des consignes d'action. Le **message d'ouverture** d'une
naissance ne dit plus que ce qui change à chaque fois et qu'un fichier ne peut pas savoir (la carte, son titre, le brief du Directeur,
le board et ses états, la version qui tourne), les pointeurs de lecture (« relis-la : `card show` ») et, transitoirement, les grammaires
poussées. Ce qui est **consigne** (qui tu es, comment travailler, quelles commandes lancer) est dans le fichier de l'agent : D5 en fait
déjà son prompt système, D7 bis y ajoute le brief (`brief`, une clé de la grammaire de l'agent, ajoutée au premier message avant la
donnée). Le message d'ouverture n'est jamais vide, de sorte que le refus d'un texte blanc de la brique Session (`checked_text`) tient.
