# ADR 0042 — L'agent est une identité ; il tient des postes, qui lui donnent des affectations

**Statut** : accepté (2026-11-10) ; amendé par l'ADR 0101 (D8 : un apprentissage est une demande d'évolution, demandée depuis son agent) ; amendé le 2026-11-26, carte 197 (D3, D4, D9 : un poste n'a qu'un agent ; plus de poids, de tirage ni de comparaison des agents d'un poste) ; amendé le 2026-11-24, carte 168 (D8 : un apprentissage est une carte du board self) ; amendé par l'ADR 0071 (D7, D10 : plus de `reports_to`, plus d'arbre ni de constellation) ; amendé par l'ADR 0096 (D2 : l'affectation ne garde plus la persona) ; amendé par l'ADR 0091 (D10 : une page Agents à une seule vue ; D1 : la clé `[persona] title`) ; amendé par l'ADR 0067 (D1 : plus de complément `[agents.<id>]` ; D4 : plus de fonction de l'agent, le type d'un poste se lit à la clé qui le déclare) ; amendé le 2026-11-10 (D2 : ce qui fait une version ; ce qui n'est pas décidé : la priorité
par fonction, le seuil lu au lancement d'un run ; ce qui suit, 8 : la piste d'un agent RH), avec le Directeur. Tranché avec le Directeur, question par question, dans l'exploration
`docs/research/agents-identites-et-organisation.md` (ses mots : « une identité, ce serait un nom et un visage […], un set de
permissions, des instructions, et puis un type d'affectation » ; « ce qu'on a défini préalablement comme agent serait une affectation
de l'agent » ; « la notion de poste […] si un agent est sur un poste seul, il prend toutes ses affectations ; s'il partage le poste,
les affectations tournent » ; « une rotation […] pour éviter d'avoir un contexte trop rempli » ; « le poste d'orchestrateur de carte
doit être assigné à un agent de type orchestrateur » ; « un poste par type de carte » ; « le Directeur seul, depuis la fiche de
l'agent » ; « l'agent vit dans les fichiers de l'instance »). Amende l'ADR 0028 (son agent devient l'affectation) et l'ADR 0032 (son rôle
et son persona deviennent l'agent ; un board met des agents à ses postes au lieu de nommer des rôles). Lit les conversations du master (ADR 0039) comme ses relèves, et le stage master (ADR 0040) comme
un poste.

## Le contexte

L'ADR 0032 a construit presque tout ce que le Directeur appelle une identité, sous le nom de **rôle** et de **persona** : un nom, un
visage, une personnalité, des instructions, des skills, des outils permis et interdits, un modèle, un effort, déclarés par le core,
l'instance et un board, et traduits pour Claude Code. Ce que l'ADR 0028 appelle **agent**, un rôle tenu pour un owner et joué par des
sessions, est ce que le Directeur appelle une affectation : Ravel affecté à la carte 12. Claude Code donne au mot le même sens que le
Directeur : un agent y est une définition nommée, un prompt, des outils, un modèle (`--agents`), et l'ADR 0032 y traduit déjà le rôle.
Le Directeur veut aussi voir ses agents comme une organisation (des départements, une hiérarchie), suivre ce que chacun a fait et coûté,
et mettre plusieurs agents sur le même travail pour les comparer.

## Les décisions

**D1. L'agent est une identité, déclarée dans les fichiers de l'instance.** Un fichier chacun dans son dépôt, `agents/<id>.toml` : son
nom, son visage (une image du dépôt), sa personnalité, ses instructions, ses permissions (ses skills, les outils qu'il a, ceux qu'il
n'a jamais), son modèle, son effort, sa **fonction** (D4), son **département** et l'agent à qui il **rend compte** (D6). Le rôle et le
persona de l'ADR 0032 s'y fondent : la même grammaire, les mêmes trois couches (le core, l'instance, un board qui le complète par
`[agents.<id>]`, chaque champ écrit remplaçant celui d'en dessous), la même traduction pour Claude Code. `roles/<id>.toml` et
`[roles.<id>]` sont refusés, en disant où écrire, comme l'ADR 0032 D4 l'a fait de l'ancienne forme. Une nouvelle version d'un agent
est un changement de son fichier.

**D2. L'affectation est l'agent de l'ADR 0028.** Un agent donné à un owner, jouée par des sessions : tout ce que l'ADR 0028 disait de
l'agent vaut pour elle (son owner fixé à sa naissance, sa session courante, son coût, son archivage quand toutes ses sessions le sont,
aucune mémoire d'un owner à l'autre). Toute session est celle d'une affectation. Une affectation dont l'owner est une affectation est une
**délégation** (le sous-agent de l'ADR 0028) : les sujets que le Directeur ouvre sous l'Instance Master, la relecture qu'un
orchestrateur demande. Chaque affectation garde l'agent tel qu'il était à sa naissance (ADR 0032 D5) : son empreinte est sa **version**.

*Amendé le 2026-11-10.* Ce qui fait une nouvelle **version** d'un agent, ce sont ses **instructions** et ses **permissions** (ses
skills, les outils qu'il a, ceux qu'il n'a jamais) : son persona (son nom, sa personnalité, son visage), son modèle, son effort et la
façon d'écrire son fichier n'en font pas. Un board qui complète ses instructions ou ses permissions en fait une. Le modèle et l'effort
restent ceux de chaque affectation, qu'elle montre à côté de sa version : un agent essayé sur un autre modèle reste la même version, et
la comparaison (D9) les distingue au besoin. L'affectation garde à sa naissance l'agent résolu entier (son identité, en JSON), d'où se
lit sa version et que la tranche 8 relira ; une affectation née avant le lit au mieux de ses mots pour Claude Code (ses permissions
exactes, ses instructions telles qu'ajoutées à son prompt système, précédées de son persona s'il en avait un : une marche, sa version à
part de celles nées après d'un agent à persona).

**D3. Un poste : une fonction tenue pour un périmètre par un ou plusieurs agents, chacun avec un poids.** Chaque affectation qu'il donne
tire son agent parmi eux **au hasard pondéré** (à poids égaux, le hasard simple) ; un agent seul les prend toutes. Un board met des
agents à ses postes là où il nommait un rôle (ADR 0032 D4), une liste ou des poids :

    [board]
    master = { ravel = 2, messiaen = 1 }      # le poste Board Master du board

    [[types]]
    id = "feature"
    orchestrator = { satie = 1, poulenc = 1 } # le poste Orchestrateur des cartes feature
    [[types]]
    id = "bug"
    orchestrator = ["satie"]

L'instance déclare de même son poste d'Instance Master, dans la table `[instance]` de son `debussy.toml` (tranché avec le Directeur
après la tranche 3 : « l'instance master doit avoir un rôle/agent ») ; sans la clé, le poste est l'agent du core, `instance-master`.
Le kernel garde la valeur telle qu'écrite, le module de l'instance la lit dans la grammaire d'un poste de board et la vérifie : une
définition dont le poste prend un agent d'une autre fonction ne se lit pas, et dit pourquoi.

    [instance]
    master = { ravel = 2, satie = 1 }         # le poste Instance Master de l'instance

| Poste | Son périmètre | Ce qu'une affectation y est |
|---|---|---|
| Instance Master | l'instance | une relève (D5) |
| Board Master | un board | une relève |
| Stage Master | un état d'un board (ADR 0040) | une relève |
| Orchestrateur | un type de carte d'un board | une carte, de sa naissance à son état de fin |

Le poste d'orchestrateur est **un par type de carte**, pas un par board : ses agents font le même travail, et s'y comparent (D8). Un type
sans poste donne des cartes à la main, comme un type sans orchestrateur aujourd'hui.

**D4. La fonction d'un agent est le poste qu'il peut tenir.** Une au plus : Instance Master, Board Master, Stage Master ou
Orchestrateur. Un poste ne prend que des agents de sa fonction : un board qui met Satie, un orchestrateur, au poste de Board Master ne
se lit pas, et dit pourquoi. Un agent sans fonction ne tient aucun poste et ne reçoit que des délégations. Le mot est **fonction**, pas
« type » : la carte en a déjà un.

**D5. Un master se relaie ; un orchestrateur change de session.** L'affectation d'un poste de master est une **relève** : quand le
contexte de sa session atteint le **seuil**, le poste passe la main. La relève qui part écrit sa **passation** dans le journal de son
owner (le board), qui fait la mémoire d'une relève à l'autre (ADR 0028 D1), puis s'archive ; une autre naît, son agent tiré à
nouveau (le même s'il est seul). Les conversations du master (ADR 0039) sont les affectations de son poste : le Directeur en ouvre une à
sa demande, le seuil en ouvre une à la place de celle qui se remplit (l'archivage que l'ADR 0039 laissait ouvert). Un orchestrateur ne
se relaie pas : à son seuil, le même agent démarre une nouvelle session de la même affectation, et la carte reste celle d'un agent.

**D6. Le seuil se dit en part de la fenêtre de contexte du modèle de la session.** L'instance donne le sien (`[relief]` de son
`debussy.toml`), un modèle peut avoir le sien, un poste aussi ; vaut celui du poste, sinon celui du modèle, sinon celui de l'instance.
Une fenêtre d'un million de jetons ne se remplit pas comme une de deux cent mille, et la qualité baisse avant qu'elle soit pleine.
Sans fenêtre connue (ni dite par le flux, ni celle d'un modèle de la table, ni gardée d'un run précédent du même modèle), il n'y a pas de part, donc pas de relève : même ligne que D5.

    [relief]
    threshold = 70                            # % de la fenêtre de contexte
    models = { opus = 60 }

**D7. Deux hiérarchies, une organisation en matrice.** Celle des **postes** est l'organisation du travail, et se déduit de l'endroit
où ils se déclarent : l'Instance Master en haut, le Board Master de chaque board sous lui, les autres postes d'un board sous son Board
Master. Celle des **agents** est la ligne de leurs départements : `reports_to` dans le fichier de l'agent ; elle dit à qui un agent
peut **déléguer** (aux agents sous lui), et rien d'autre pour l'instant. Un agent qui tient des postes sur deux boards a un chef par
poste, et un seul dans sa ligne. Le **département** est une étiquette sur l'agent, qui groupe l'organisation pour le Directeur.

**D8 (amendée le 2026-11-24, carte 168). L'agent n'apprend que si le Directeur le lui demande, et sa leçon est une carte du board de
l'instance.** Il n'a aucune mémoire d'une affectation à l'autre (ADR 0028 D1). Le Directeur seul, depuis la page de l'agent ou
`debussy agent learn`, choisit les affectations à relire (depuis sa version, les dernières, toutes) ; sa demande ouvre une carte du board
self, à son nom, au type d'accueil du board, son brief ces affectations et leurs versions, des données (`Cards.learn`, `cards.learns`).
Le handler propose au cadrage le diff de `agents/<id>.toml` ; la leçon entre par la PR que le Directeur fusionne. Une seule carte
d'apprentissage ouverte par agent ; sans board self, refus. Ni l'agent au-dessus, ni un rythme ne la lancent.

**D9. Les agents d'un poste se comparent sur les affectations de ce poste**, à travail égal : leur issue, leur coût (celui de l'arbre de
leurs sessions, délégations comprises : un orchestrateur qui délègue beaucoup ne doit pas paraître bon marché), leur durée, les
interventions du Directeur, par agent et par version, et toujours avec leur nombre. Chaque brique calcule ce qu'elle sait (ADR 0016) :
Agent le coût, les sessions, les durées ; Card, au-dessus, l'issue d'une carte et ce qu'elle a attendu du Directeur.

**D10. La console : une page Organisation, une page par agent.** L'Organisation a quatre vues, choisies dans son en-tête et gardées
dans l'URL et pour la visite suivante, chacune avec sa commande (ADR 0031) : **Postes** (les boîtes sont les postes, les visages leurs
agents avec leur part, celui de garde), **Départements** (l'organigramme de la ligne des agents), **Arbre** (la même ligne, avec les
chiffres de chacun et un aperçu), **Constellation** (en anneaux, un secteur par département). La page d'un agent montre son persona,
ses instructions, ses permissions, sa fonction et ses postes, ses affectations (ses relèves pour un master), ses versions et ce qu'elles
ont donné, la comparaison avec ceux qui partagent ses postes, et le bouton « Apprendre de ses affectations ». Un prototype jetable les
a dessinées sur des données fictives, dans l'histoire de la branche de cet ADR (commit `aef3bec`).

## Options écartées

- **Garder « agent » pour l'affectation**, et appeler l'identité rôle et persona : le mot courant, et celui de Claude Code, disent
  l'inverse ; et l'identité restait coupée en deux.
- **Une mémoire propre à l'agent** : écartée par l'ADR 0028, maintenue ; ce qui s'apprend devient une version, que le Directeur accepte.
- **Une seule hiérarchie entre agents** (`reports_to`) : un agent qui tient des postes sur deux boards n'aurait qu'un chef.
- **Le département comme couche de réglages partagés**, ou comme board : une couche sans usage aujourd'hui ; un board est un flux de
  travail, un département un groupe d'agents.
- **Le tour de rôle, ou « le moins occupé »** pour tirer l'agent d'une affectation : le premier se prévoit et donne des comptes égaux,
  mais le hasard pondéré suffit et laisse essayer un nouvel agent sur une part ; le second fausse la comparaison (le plus rapide reçoit
  plus de cartes).
- **Un poste d'orchestrateur par board** : ses agents travailleraient sur des types de carte différents, et ne se compareraient plus.
- **La relève d'un orchestrateur par un autre agent** : la carte ne serait plus celle d'un agent.
- **L'agent dans le registre**, éditable sans commit : il vit avec l'instance, versionné et relu comme ses boards.
- **« Type »** pour la fonction : le mot de la carte.

## Ce qui n'est pas décidé

- Le seuil par défaut.

*Tranché le 2026-11-10* : **la priorité** (ADR 0038), qui se disait par rôle, se dit surtout par **fonction** ; **le seuil** (D5, D6)
se lit au lancement d'un nouveau run, jamais pendant un run : un master qui l'atteint au milieu d'un run le finit, et la relève se fait
avant le suivant.
- Ce que la hiérarchie des agents ferait d'autre que borner la délégation.
- Éditer un agent depuis la console (écrire son fichier, comme les raccourcis de l'ADR 0031).

## Ce qui suit

Chacune une pull request, dans l'ordre :

1. **Le renommage dans le code**, sans changement de comportement : la table et la clé d'owner de l'affectation, `agents/<id>.toml` et
   `[agents.<id>]`, la CLI, la passerelle, l'onglet de l'Observabilité.
2. **Les agents comme lecture**, et la page d'un agent : son identité résolue, ses affectations, ses versions ; le visage servi par la
   passerelle (ADR 0032 D8).
3. **Le poste** : les agents et leurs poids là où un board nommait un rôle, la fonction vérifiée, le tirage au hasard pondéré.
4. **La relève et le seuil**, quand le remplissage du contexte se lit à la fin de chaque run (ADR 0028, « Ce qui suit », 4).
5. **L'organisation** : le département, `reports_to`, la page Organisation et ses vues.
6. **La comparaison** des agents d'un poste.
7. **La délégation par la ligne des agents** (ADR 0028, « Ce qui suit », 2).
8. **Apprendre de ses affectations.** Une piste du Directeur (2026-11-10) : un agent de type RH relit les affectations d'un agent et
   propose une amélioration, une nouvelle version de l'agent, que le Directeur valide.

## Amendement (2026-11-13, carte 74 « Agent du Core »)

*Proposé, à confirmer par le Directeur.*

**D1 bis. Le Core n'a plus d'agent : le fichier de l'instance est la seule source de l'identité.** D1 disait « l'agent vit dans les
fichiers de l'instance » et gardait pourtant une première couche écrite dans `core/` (`HR_AGENT`, `CORE_AGENTS`). Elle est retirée :
une version dépend désormais du fichier seul, et non du code (le fingerprint se calcule sur l'agent de l'instance, complété par son
board ; mettre à jour Debussy ne change plus la version d'un agent que l'instance n'a pas touché). Le Core propose des **templates**
(ADR 0032, D6 bis) dont l'id est le rôle d'aujourd'hui : un fichier tiré sous ce nom est lu comme n'importe quel agent. Sans fichier,
l'agent est **générique**, qui tourne alors sans restriction d'outils (risque accepté par le Directeur ; l'instance le réduit en tirant
le template de l'agent). *Amendé le 2026-11-25 (carte 168) : la clause sur `hr` est retirée, le core n'a plus cet agent.* Un poste dont l'agent n'a pas de fichier est dit « non pourvu » par l'attention de l'instance, qui
nomme le template à tirer. Dans la grammaire d'un agent, `brief` (la consigne d'ouverture) s'ajoute aux instructions comme ce qui fait
une version ; `template` (`<id>@<n>`, le template et sa version tirés) n'en fait pas.

## Amendement (2026-11-19, carte 41 « Outils manquants »)

**D9 bis. L'affectation garde la source, la traduction se calcule à chaque lancement.** L'affectation garde à sa naissance l'agent
entier (`Agent.kept`), pas ses arguments pour Claude Code : à chaque lancement d'un run, Agent relit l'agent gardé, jamais le fichier de
l'instance, et le traduit (`--agents`, `--disallowedTools=`, `--plugin-dir`…) avec les outils que l'instance interdit à ce moment-là
(`LaunchTerms.args`, lu par Session verrou relâché, comme le seuil). Une affectation née avant une version du traducteur, ou avant un
changement de `denied`, reprend donc avec la traduction d'aujourd'hui, sans changer son empreinte (celle qui fut gardée) ni ses
versions. Les `args` gardés ne servent plus que de repli à une affectation sans agent gardé ; une session sans propriétaire garde les
siens. Un fichier d'agent devenu invalide n'arrête que les naissances. Mesuré sur Claude Code 2.1.328 : au `--resume`, `--agents`,
`--disallowedTools` et `--plugin-dir` changés sont appliqués ; `--append-system-prompt` (et `-file`) est **ignoré**, le prompt système
ajouté reste celui de la naissance de la session. Les instructions d'un agent ne changent donc que pour une session nouvelle
(renouvellement, relève), comme avant.

## Amendement (2026-11-24, carte 145 « Relève au compte »)

**D5 bis. Un stage steward peut aussi être relevé au bout de N cartes.** À côté du seuil de contexte, un état qui nomme un stage steward
peut dire `steward_relieve_after = N` (un entier d'au moins 1 ; absent : pas de relève au compte, comme avant ; refusé sans `steward`).
La session d'un stage steward est alors comptée en **cartes entrées dans l'état depuis la naissance de son affectation** (une carte qui
revient compte à chaque entrée) : à la N-ième ou au-delà, la même passe de relève que celle du seuil la relève, au repos (jamais
pendant un run), avec la même passation écrite au journal du board ; la relève née repart de zéro. Le premier critère atteint relève :
le seuil de contexte continue de jouer. Deux différences avec le seuil : la relève au compte n'attend pas un message en attente (la
session n'est pas « pleine », la carte suivante irait sinon à l'ancienne), et son périmètre est le stage steward seul (ni la garde, ni
les conversations du Board Steward). Les cartes entrées avant la naissance de l'affectation, la première de la toute première
affectation comprise, ne sont pas comptées.

## Amendement (2026-12-23, carte 661 « La passation d'un steward »)

**D5 ter. Le partant écrit sa passation dans un dernier run.**

- Au seuil de contexte comme au compte de cartes, la passe demande au steward sa passation, et un dernier run a lieu **après** le seuil :
  exception à « la relève se fait avant le suivant ».
- Ce run ne lit que la demande. Les messages arrivés avant ou pendant attendent la relève, qui les donne au successeur après la passation.
  On ne le demande qu'une fois ; une demande que son propriétaire refuse de lancer (un hook absent, ADR 0118) est abandonnée, une demande ratée ou un run coupé n'est pas rejoué, et un run vivant depuis plus de 10 minutes est arrêté.
- La relève attend la fin de ce run, et la reprise d'une pause ou d'un quota fermé.
- À la main, ou pour un message à un steward plein, quelqu'un attend : la relève est immédiate. La passation est alors la fin du dernier
  run qui a dit quelque chose, annoncée comme telle, comme lorsque le dernier run échoue ou se tait.
- La demande est une consigne que le core donne à un agent : exception assumée à l'ADR 0017 A12.

## Amendement de D2 (ADR 0096, carte 167, 2026-11-24)

L'affectation ne garde plus la persona : `Agent.kept()` ne l'écrit plus, et `from_kept` la jette des lignes anciennes. Chaque lancement compose
le rôle gardé avec la persona du jour (`cast.toml`), comme D9 bis le fait déjà pour les outils et le brief. L'empreinte ne bouge pas.

## Amendement (2026-11-26, carte 197 « Un poste = un seul agent »)

**D3 et D4 : un poste n'a qu'un agent.** Qu'un même poste puisse en avoir plusieurs était une complication sans usage : le tirage au hasard
pondéré, les poids (1 à 99), la part de chaque agent et la forme en liste ou en table de poids sont retirés. Un poste se dit par un agent
(`steward = "ravel"`) ou par sa forme longue (`{ agents = "ravel", threshold = 60, brief = "…" }`, dont la clé `agents` garde son nom pour que
les boards à un agent par poste se lisent à l'identique). Un fichier qui déclare une liste ou une table de poids est refusé, en disant qu'un
poste n'a qu'un agent. Chaque affectation d'un poste est celle de son agent ; `debussy board recruit` n'a plus de `--post` (ajouter un agent à un
poste n'a plus de sens : on ne recrute plus que dans l'équipe, `[board] recruits`).

**D9 : la comparaison des agents d'un poste n'existe plus**, faute d'agents à comparer : plus de `AgentComparisons`, de `PostComparison`, de
`debussy agent compare`, de `GET /agents/{id}/comparisons`, ni d'onglet. Le travail d'un poste (`PostWork` : ses cartes, leur issue, les
interventions du Directeur) reste, il sert aux issues d'une page d'agent. Le coût, la durée et les versions d'un agent se lisent toujours par
agent, sur sa page.

## Amendement de D9 bis (2026-11-27, carte 199)

Remesuré sur Claude Code 2.1.332 : une reprise garde le prompt système de sa naissance, persona comprise (`--append-system-prompt` et
`-file` ignorés au `--resume` ; un `--resume` d'un id jamais lancé échoue, code 1) ; Vibe : non mesuré (pas de clé dans `<vibe_dir>/.env`),
tenu comme Claude Code. Session garde par run l'empreinte du texte donné, le texte une fois par empreinte, et dit en vigueur celui de la
naissance de la session du harnais ; elle ne le relit jamais pour lancer : seul Agent compose ce qui est donné.

## Amendement de D2 (2026-12-08, carte 428, ADR 0118)

La version d'un agent compte les noms de ses hooks (`hooks`), pas leurs définitions.
