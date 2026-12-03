# ADR 0076 — L'id est émis par le système, opaque et immuable ; seul le nom se renomme

**Statut** : proposé (2026-11-19), carte 58 de l'instance medicis, en attente de la confirmation du Directeur, qui vaut pour les
choix H1 à H12 ci-dessous. **Amende** l'ADR 0062 (une migration peut changer la clé du propriétaire d'une ligne), l'ADR 0017 (D1 : le
fichier d'un board porte l'id émis), l'ADR 0067 (D4 : `template` revient comme provenance), l'ADR 0051 (D5 : le board de poste dit `for`)
et les ADR 0039 et 0050 (une conversation se retrouve par son fil). Chacune le signale dans son statut. **Amendé par la carte 322 (D1, D6, D7)** : l'existence d'un board ou d'un agent tient à son fichier,
plus à une inscription du registre (voir D1, D6, D7 et l'amendement de la carte 322).

## Le contexte

Les ids des boards et des agents sont des mots que quelqu'un a choisis et qui ont un sens (`conservatorium`, `architect`) ; ce sens
vieillit. Un id sert à la fois de clé du registre, d'identifiant qu'on tape et de nom de fichier (`boards/<id>.toml`,
`agents/<id>.toml`), et le code relit des noms fabriqués avec lui (`steward-<id>.2`, `stage-<id>-<état>`, `talk-<id>`,
`poste-master-<id>`). Renommer coûte si cher qu'on recrée : c'est ce qui est arrivé à `meta`. Le Directeur veut changer le nom d'un
board ou d'un agent sans rien casser, créer un objet en ne donnant qu'un nom, et que l'existant passe aux nouveaux ids en une seule
mise à jour, historique compris, sans changer le contenu d'une ligne.

Le cadrage de la carte 58 posait la cible ; la construction, lue sur le code de `next` (91445c3), en contredit quatre points (H1, H2, H3,
H4) et en ajoute huit. Cet ADR les écrit tous, chacun avec sa raison.

## Les décisions

**D1. L'id est émis par le système, jamais choisi ni tapé comme valeur nouvelle.** Un board et un agent reçoivent leur id d'une
émission de Debussy, enregistrée au registre dès sa naissance. Le moteur n'adopte que les fichiers dont l'id a le format émis : le registre ne sert plus qu'à émettre et à ne jamais redonner un id.
*Amendement (carte 322) : un fichier au format émis est adopté à sa première lecture, d'où qu'il vienne ; un id en mot reste refusé, avec la raison. Pourquoi : un ledger restauré, neuf ou d'une autre machine (plusieurs ledgers par instance restent un but, ADR 0064) ne doit pas faire disparaître des objets commités, et la garde « format correct mais jamais émis » protégeait d'une erreur de main, pas d'un adversaire (ADR 0018).* `--board <id>` et `--id <id>` désignent toujours un objet qui existe, mais leur valeur sort toujours
d'une sortie de Debussy : aucune commande de création ne prend d'id, et un test le garantit.

**D2. L'id est opaque et immuable ; le nom est la seule chose qu'on renomme.** On ne déduit rien d'un nom, deux boards peuvent porter le
même, et le CLI ne résout jamais un nom. Toute liste du CLI montre l'id et le nom côte à côte ; la console choisit par le nom et copie
l'id ; un agent reçoit à sa naissance les ids dont il a besoin. Une relation est enregistrée, jamais lue dans un nom fabriqué.
*Amendement (carte 121) : un id émis n'est jamais libéré. Une fusion d'agents (`debussy agent merge`) laisse l'id source au registre et sa provenance dans l'agent conservé (`assignments.agent`) ; elle ne réécrit ni le journal, ni les noms, ni `jobs.owner_where`.*

**D3. Le vocabulaire reste en mots.** États, types, colonnes, décisions, routines, dépôts et modèles sont des mots du schéma, dont
seul le `label` se renomme. Les cartes gardent leur entier global, les sessions leur uuid, l'instance son mot (le dossier d'état) : ces
ids-là sont déjà bons. Une lane, si elle revient, reçoit un id émis (H2).

**D4. Le format (H4).** Six caractères en base32 Crockford minuscule (sans `i`, `l`, `o`, `u`), sans préfixe de type, **dont le premier
est une lettre** : l'une des 22 lettres Crockford, puis cinq symboles parmi les 32 (`k7m2qx`). Il y a 22·32⁵ ≈ 7,4·10⁸ combinaisons ;
1 000 ids tirés à l'aveugle ont environ une chance sur 1 500 de se croiser, et le tirage évite de toute façon les ids déjà présents
au registre ou en fichiers, ce qui rend la collision impossible dans une instance. Le risque qui reste est celui de deux générateurs qui
ne se voient pas (une copie du ledger dans un worktree, une sauvegarde restaurée) ; six caractères y suffisent. La lettre de tête ne coûte
qu'un quart de l'espace et rapporte deux choses : un id émis passe déjà les grammaires de mots existantes (`KIND`, `ROLE`, `WORD`, `ID`),
donc rien n'est à élargir ; et il n'est jamais lu comme un nombre, ni par TOML, ni par le shell, ni à côté d'un `--id 58`. Le tirage évite
aussi les mots de modèle (un mot de six lettres comme `agents` est une suite Crockford valide). Écartés : un entier (`--board 3` viserait un objet du mauvais type
sans erreur, alors que la carte 3 existe, et une sauvegarde restaurée redonnerait un numéro déjà porté par un fichier) ; un uuid
(36 caractères dans les noms de fichier, les URL et les prompts, et `stage-<uuid>-<état>` dépasse les 64 caractères d'un nom de session).

**D5. Le module `ids` (H3).** Le cadrage parlait d'une « fonction du kernel ». Or le kernel ne possède aucune table, et l'émission doit
tirer, vérifier et inscrire l'id dans une seule transaction. Un **module `ids`**, à côté de Session et de Journal (ADR 0062), donc un
module et non une brique, qui ne nomme personne : il possède la table `ids(id, kind, at)`. Son interface : `emit(kind, avoid)` (tire, vérifie
le registre et `avoid`, inscrit, retire au sort sur doublon), `known(id, kind)`, `adopt(ids, kind)`, et la lecture de la correspondance pour
la migration. Le tirage pur reste dans `ids/model.py`.

**D6. Ce qui inscrit un id au registre, et ce qui ne l'impose pas (H5).** Trois chemins seulement inscrivent un id : l'émission, l'adoption
d'un fichier présent (filtrée au format émis, `Ids.admits`, carte 322) et la migration ; chacun a son test. Le registre lui-même n'impose pas le format, pour que la
suite garde des fixtures lisibles (`self`, `ravel`) : elles inscrivent leurs ids par `adopt`, sans quoi une soixantaine de fichiers de test
seraient à réécrire. `checked_id` disparaît avec `--id` : la création ne lit plus aucun id tapé. Après la migration, `--board conservatorium`
répond NOT_FOUND, parce que ce board n'existe plus.

**D7. (Remplacée par la carte 322.) Une machine neuve adopte ce que son dépôt contient.** Une instance initialisée sur une autre machine part d'un registre vide, alors
que le moteur n'adopte que les ids émis. Sur un registre neuf, Board et Agent adoptent donc, au câblage, les fichiers au format émis déjà
présents dans `boards/` et `agents/`. Sur un registre existant, le même fichier est refusé.
*Amendement (carte 86, remplacé par la carte 322) : « registre neuf » se lit dans le registre, non dans l'ouverture du ledger : `Ids.seed(ids, kind)` adopte seulement tant que le registre n'a aucun id de ce genre (test et inscription en une transaction) ; si tous les boards ont été supprimés, un fichier au format d'id écrit à la main serait donc adopté au câblage suivant.*

**D8. Une affectation enregistre son fil (H6).** Le **fil** dit ce que son owner lui a donné à tenir : `steward`, `stage:<état>`, `task:<n>`,
`talk` ou `about:<agent>`. Il est enregistré à la naissance (`assignments.thread`) et opaque pour Agent, sauf pour ses propres mots (`talk`,
`about:`). Il remplace la lecture des noms : `steward-<id>.2`, `stage-<id>-<état>`, `talk-<id>`, `agent-<id>`. Le nom d'une affectation reste
son adresse (`tell(name=…)`) : le composer est permis, le relire ne l'est plus. Une garde de test, sans liste d'exceptions, refuse que le
domaine découpe un `.name` ou le compare à un nom composé.

**D9. Le board de poste dit à qui il est : `for`.** La grammaire du modèle `poste` accepte une clé `for` : `"instance"` ou
`"steward:<id du board>"`, écrite par le core seul, invalide sur un fichier d'un autre modèle. L'adresse d'une requête, la suppression d'un
board (qui emporte le board de requêtes qu'il désigne) et le « demandé » se lisent à `for`, jamais dans l'id. Le préfixe `poste-` n'est
plus réservé et l'id d'un board de poste n'est plus composé : c'est un id émis comme les autres. Tout board qui a un steward a son board de
requêtes, sans la limite de longueur d'id qu'imposait la composition. Transition : un fichier à l'ancien id composé, sans `for`, reçoit sa
ligne `for` sans que le reste du fichier bouge.

**D10. La provenance d'un agent : `template = "<mot>"` revient, `function` reste refusée (H1).** L'ADR 0067 (fusionnée le 2026-11-18) a
retiré `function` et `template` des fichiers d'agent ; le cadrage, validé un jour plus tard, les remettait. On tranche : `function` ne
revient pas, la D2 de 0067 tient (le type d'un poste se lit à la clé qui le déclare). `template = "<mot>"` revient seul, **sans version** :
il dit de quel modèle le fichier a été copié, l'agent ne le reçoit pas et il ne compte pas dans sa version. Ce que le cadrage attendait de
la fonction passe par lui : trouver l'agent par défaut d'un poste du core (`board-steward`, `instance-steward`, `instance`,
`card-handler`). Ces défauts sont des mots de modèle, donc du vocabulaire (D3). Une référence d'agent (un poste, `[instance] steward`,
`[archive] agent`, un défaut du core) se résout ainsi : l'id d'un agent qui a un fichier est cet agent ; un mot de modèle est l'agent dont le
`template` est ce mot, ou, à défaut, l'agent générique servi sous ce mot ; deux agents du même modèle, nommés par le mot, sont INVALID et
demandent d'en nommer un par son id. `pull` refuse donc de tirer un modèle déjà tiré. Seule la D4 de 0067 est amendée.

**D11. Les verbes autour des agents (H12).** `instance agents pull|diff --id` devient `--template` : on y nomme un modèle, pas un agent.
Un verbe naît, `debussy agent create --name N`, qui émet l'id et écrit `agents/<id>.toml` avec le seul nom. Sans lui, un agent écrit à la
main serait refusé (D1) et rien ne permettrait plus de créer un agent hors modèle.

**D12. Les lanes (H2).** Les lanes n'existent plus sur `next` : la migration 66 (`LANES_DROPPED`) a supprimé leurs tables, et rien n'est à
coder pour elles. La règle seule est posée : une lane, si elle revient, reçoit un id émis, et sa branche reste une colonne à part.

**D13. Une carte a une seule adresse, `/cards/<n>` (H11).** `/boards/<b>/cards/<n>` redirige vers `/cards/<n>` sans lire `<b>`. Ce n'est
pas l'alias d'un id de board : la clé est le numéro de la carte, entier global. Les liens d'avant la migration restent donc valables.

## La migration de l'existant

Une seule mise à jour, mais en trois temps empilés, chacun fusionnable seul.

1. **Le ledger (5a).** Une correspondance `id_rekey(kind, old, new)` donne, pour chaque board et chaque id d'agent que le registre cite, un
   id émis (tiré au format D4 et inscrit dans `ids`). Le ledger est ensuite traduit : `boards`, les tables `board_*`, `cards.board`, les
   propriétaires de sessions et d'affectations, `assignments.role`, `agent_proposals.agent`, les jobs en attente, les fils `about:<id>`. On
   vide `card_watch` : les task stewards renaissent à l'arrêt suivant. Une garde d'inventaire fait échouer toute colonne de texte qui n'est
   déclarée ni traduite, ni histoire, ni sans id. Une collision fait échouer la migration, qui se rejoue au démarrage suivant (ADR 0064).
2. **Les fichiers et le reste (5b).** Au premier démarrage après la migration, tant que la correspondance contient des lignes : les fichiers
   `boards/*.toml` et `agents/*.toml` sont renommés et les ids qu'ils citent réécrits, commentaires intacts octet pour octet ; `debussy.toml`
   l'est aussi (H9) ; les sessions qui gardent un ancien id sont archivées et renaissent au prochain besoin (les orchestrateurs de carte
   restent, ils désignent leur carte par son numéro) ; l'ancien chemin d'un clone devient son emplacement désigné, aucun dossier n'est
   déplacé ; une liste (`<runtime>/rekey.md`) donne la correspondance et les anciens ids trouvés dans le texte libre (`CLAUDE.md`, README,
   guides, instructions et briefs), qu'on corrige à la main. Les renommages entrent dans le commit du pin (ADR 0064, D4).
3. **La fin de la transition (5c).** L'adoption exige un id inscrit au registre ; les transitions des PR précédentes disparaissent (le
   fichier nommé du mot de modèle, l'adoption au format mot, la complétion de `for`, `poste.master_of`, `poste.INSTANCE`, `poste.PREFIX`).

Les points que la construction ajoute :

**H7. Le journal est traduit sur place, pas recopié.** La migration supprime les deux triggers du journal, fait un `UPDATE` du seul
propriétaire, puis recrée les triggers à l'identique. Le résultat est celui qu'attendait le cadrage (mêmes places, même contenu) ; en plus,
`sqlite_sequence` est intacte et la plus grosse table n'est pas recopiée. C'est l'amendement de 0062 (ci-dessous).

**H8. Les agents joués sans fichier deviennent des fantômes.** Le SQL ne voit pas les fichiers : la migration du ledger traduit tout id
d'agent que le ledger cite. Un agent joué seulement par l'agent générique (`hr` sur Medicis, une affectation) garde donc son historique
sous un id sans fichier. Seuls les agents qui ont un fichier sont réécrits ; un fichier que le ledger ne citait pas reçoit un id émis à ce
moment.

**H9. Il y a plus de fichiers à réécrire que ne le disait le cadrage.** En plus des postes, de `reports_to`, de `[watch]` et de
`[[groups]]`, `debussy.toml` cite des ids dans `[instance] steward`, `[priority] boards` et `[archive] agent`.

**H10. Contrainte de publication.** Le Directeur pose les tags : **aucune nightly entre la PR 4a et la PR 5c**. La migration doit sortir
avec la version qui apporte les ids émis ; une instance qui n'aurait que les ids émis sans la migration, ou l'inverse, serait cassée.
Chaque PR reste fusionnable seule sur `next`.

## Les amendements

**A1. ADR 0062 : une migration peut changer la clé du propriétaire d'une ligne du journal, jamais son contenu.** « Une ligne du journal
n'est jamais réécrite » se lit désormais ainsi : son texte, ses données, son auteur, sa date et sa place ne bougent pas ; son `owner`
(`<kind>:<ref>`) peut être traduit par une migration, et par elle seule, en une opération qui laisse les places et la séquence intactes (H7).
Les triggers qui refusent `UPDATE` et `DELETE` restent, et la migration les retire le temps de la traduction.

**A2. ADR 0017, D1 : le fichier porte l'id émis.** « Son id est le nom du fichier » reste vrai, mais l'id n'est plus un mot choisi : c'est
un id au format D4, émis par le système (D1). Le Directeur n'en donne plus à la création (`board create --name`). D1 bis (« le Directeur
donne un id… ») se lit sans id.

**A3. ADR 0067, D4 : `template = "<mot>"` revient comme provenance, sans version ; `function` reste refusée (H1, D10).** « Plus de champ
`template` » se lit : plus de champ `template` *résolu* ni versionné. Le fichier note le modèle d'où il a été copié, pour que le core trouve
l'agent par défaut d'un poste, et l'agent ne le connaît toujours pas. Le reste de D4 tient (`pull` copie et oublie ; `diff` montre l'écart
avec le modèle d'aujourd'hui), avec l'état « tiré » qui se lit désormais au `template` du fichier.

**A4. ADR 0051, D5 : le board de poste dit `for`.** Les ids `poste-instance` et `poste-master-<board>` ne sont plus ceux du core, et le préfixe
`poste-` n'est plus réservé : un board de poste a un id émis, et c'est `for` (D9) qui dit à qui il est.

**A5. ADR 0039 (D1) et 0050 (D1) : une conversation se retrouve par son fil, pas par son nom.** Les noms `steward-<id>.2` et `talk-<id>` restent
les adresses de ces affectations ; qu'une affectation soit une conversation du steward ou avec un agent se lit à son fil (`steward`, `talk`),
et on ne retrouve plus l'une en relisant le nom de l'autre (D8).

## Hors périmètre

- L'instance (son mot est le dossier d'état) ; le vocabulaire ; les cartes et les sessions, dont les ids sont déjà bons.
- La résolution par nom au CLI, la complétion du shell, `--board self`.
- Tout alias ou redirection d'un ancien id (sauf D13, qui n'en est pas un) : favoris, mémoire des agents, PR et issues qui citent un ancien id
  tombent une fois sur NOT_FOUND, c'est voulu.
- Les autres instances (guildery, mauricio), qui migrent à leur propre mise à jour.
- Le renommage du champ `Post.function` du code (ADR 0067, D5).

## Les conséquences

- Un `ls` de `boards/` ou d'`agents/` ne dit plus rien, et les postes citent des ids d'agents : on lit `board list`, `agent list` et
  `board show`, qui montrent l'id et le nom.
- Une migration de plus reconstruit des clés dans le ledger du Directeur : elle se répète d'abord sur la copie du ledger d'un worktree
  (le hook `ledger-sandbox`), avec la sauvegarde d'ADR 0064, D6, pour filet.
- Une instance de développement n'a pas de commit de pin : on y commite les renommages à la main.

## Options écartées

- **Garder par décret les mots actuels comme ids opaques** : le risque est nul, mais la règle d'émission n'aurait plus de garde-fou et
  `conservatorium` resterait à vie.
- **Une table d'alias et un verbe de renommage** : plus de pièces, et l'ancien id continuerait de circuler.
- **Résoudre un nom au CLI** : un nom tapé dans un brief ou un script casserait sans bruit au prochain renommage, c'est le défaut qu'on retire.
- **Un id entier ou uuid** : voir D4.
- **Rendre `function` à l'agent** : un mot que le fichier et le board pourraient contredire (ADR 0067, D2).

## Amendement (ADR 0096, carte 167, 2026-11-24)

Une persona (`personas/<mot>.toml`) a un mot, comme un template, pas un id émis : son identité est le nom de son fichier, que le Directeur
choisit, et `cast.toml` la cite par ce mot. Seul l'agent, qui change de mains, garde un id émis, et c'est lui que la ligne de `cast.toml` nomme.

Un agent né par son nom (`create`) reçoit une persona de ce nom : son fichier est vide, la persona est `personas/<mot>.toml`, et `cast.toml` les associe (carte 167, T3).

## Amendement (carte 249, T1)

`debussy start` refuse un ledger dont les fichiers n'ont jamais reçu leurs ids émis : un ledger d'avant la migration `ids.SCHEMA_V2`, ou qui garde
une ligne d'`id_rekey` (une étape de fichiers jamais faite ou interrompue). Le refus (`LEDGER_BEFORE_IDS`, code 3) vient avant toute ouverture,
migration ou écriture, par une lecture seule : le ledger reste tel quel. La montée passe par `v0.2.0-nightly.14` (`build.IDS_FROM`), qui donne
encore leurs ids aux fichiers : remettre ce pin dans le `pyproject.toml` de l'instance, démarrer une fois, puis monter. Le SQL (`SCHEMA_V2` et
`REKEYED`) reste.

## Amendement (carte 249, T2)

L'étape hors ledger est retirée : `Keeper.rekey` et tout ce qui ne servait qu'elle (`Assignments.rekey`, `Boards.rekey`, `Ids.rekeyed` et
`settle`, `instance/rekey.py`, `grammar.translated`, `poste.composed_for`, le traducteur d'ids de `kernel/`), avec leurs tests. Restent le SQL (`SCHEMA_V2`,
`REKEYED`, la table `id_rekey`) et le plancher de T1, qui renvoie une instance d'avant la carte 58 vers la version qui sait encore donner leurs ids.

## Amendement (une instance neuve, 2026-12-01)

Une instance neuve ne reçoit plus de board : `debussy instance init` écrivait `boards/meta.toml`, dont l'id (`meta`) n'a jamais été émis,
et que `board list` refusait donc à chaque lecture (D1). Adopter ce fichier au premier démarrage aurait fait renommer un fichier de
l'instance par le core, ce que la carte 249 a retiré. `init` n'écrit plus aucun board et dit la première étape (`debussy board create
--name`) ; l'accueil de la console, sans board de travail, mène à la page où l'on en définit un. Le board méta reste un exemple vérifié,
`docs/examples/meta.toml`.

## Amendement (carte 322, T1)

L'existence d'un board ou d'un agent tient à son fichier commité, non à son inscription au registre.

- **D1** : la création émet toujours l'id et aucune commande n'en prend. Mais un fichier au format émis est adopté à sa première lecture
  (`Ids.admits`), d'où qu'il vienne ; un id en mot reste refusé, avec la raison (`NOT_EMITTED`). La garde « format correct, jamais émis »
  est abandonnée : ledger restauré, seconde machine (plusieurs ledgers restent un but, ADR 0064), et elle ne protégeait que d'une erreur de
  main (ADR 0018).
- **D6** : « adoption sur machine neuve » devient « adoption d'un fichier présent » ; le chemin passe par la lecture, pas par le câblage.
- **D7** et son amendement de la carte 86 sont remplacés : plus de « registre neuf », plus de `Ids.seed`. L'adoption se fait à la lecture et
  non au câblage : un fichier apporté par un `git pull` pendant que Debussy tourne existe sans redémarrage, et on n'écrit qu'une fois par id.
  Elle ne se demande que d'un id qu'un fichier porte, jamais d'une valeur tapée qui ne nomme rien.
- **Conséquence** : un fichier écrit à la main au format émis est adopté ; s'il porte un `template`, il devient l'agent tiré de ce modèle
  (`pull` de ce modèle est alors refusé). Un id adopté n'est jamais réémis.
- **Risque résiduel** : un mot de template de six caractères Crockford, écrit à la main dans `agents/`, serait adopté comme id (c'était déjà
  le défaut de `seed`) ; aucun template du paquet n'est dans ce cas.
