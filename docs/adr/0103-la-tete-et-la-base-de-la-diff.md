# ADR 0103 — La tête et la base de la diff d'une carte, par dépôt

**Statut** : accepté (2026-11-26), le Directeur : Go du cadrage de la carte 189 ; livré en trois tranches (T1 repli lisible, T2
déclaration, T3 PR). Cet ADR est écrit avant elles et dit déjà ce que les trois tiendront. Amende l'ADR 0053 (D1), l'ADR 0056 (D8),
l'ADR 0063 (D3) et l'ADR 0083 ; amendé le 2026-12-03 (carte 319) : l'ADR 0053 (D1) encore. Il a porté le numéro 0099 jusqu'au 2026-11-28 : « la recette » (carte 187) avait pris le même le lendemain, et deux ADR ne
portent pas un numéro ; celui-ci, le moins cité, a pris le premier libre, 0102. Le même jour, « les Directeurs nommés » (carte 222)
prenait 0102 sur `next` : celui-ci a donc pris 0103, le premier libre alors. Les ADR 0053, 0056, 0063 et 0083 le citent sous ce numéro. Amendé par la carte 348 (ce que le glossaire ne dit plus).

## Le contexte

La diff d'une carte lit `card-<n>` (ou `card-<n>-…`) contre `origin/HEAD`, dans chaque clone, à tous les coups. Deux cas la mettent en
défaut. Un dépôt qui a sa propre convention de nommage (`fix/4575-…`) n'a pas de `card-<n>` : la diff est vide. Une carte empilée sur
une autre branche (un correctif sur une branche d'épique, non sur la branche par défaut) montre le travail de l'épique avec le sien.

Et quand rien ne se lit, la diff est muette : un `branch` vide, qui ne dit ni quelle référence manque, ni dans quel clone, ni d'où
venait le nom cherché. Le Directeur ne sait pas s'il faut pousser, redéclarer ou cloner.

## Les décisions

**D1. La résolution se fait par dépôt, champ par champ, dans l'ordre déclaration > PR déposée > défaut.** *(Amendé par l'ADR 0109 : déclaration > PR > mère > défaut.)* La tête et la base sont deux
champs ; chacun prend la source la plus forte qui le donne. Une déclaration qui ne donne que la tête laisse la base à la PR, puis au
défaut. La règle est la fonction pure `wanted` de `card/branches.py`, et nulle part ailleurs : le service ne compare aucun nom. Le défaut
est `card-<n>` (par préfixe) contre la branche par défaut du dépôt distant.

**D2. La carte déclare sa tête et sa base par une ligne de journal `branch`, et le verbe `card branch`.** Une ligne par déclaration,
sans colonne ni migration (ADR 0062) ; elle porte `repository`, `head` et `base`. La dernière ligne d'un dépôt l'emporte, en entier :
un `--base` omis veut dire « base non déclarée », pas « base gardée ». C'est le handler qui déclare, par la CLI ; ADR 0047 : une session
n'écrit que sur sa carte. Il n'y a pas de route de gateway pour déclarer : ce n'est pas au Directeur d'écrire la ligne (ADR 0065). Le
genre `branch` devient un genre du core, que le journal d'une carte connaît d'avance.

**D3. La PR déposée donne la tête et la base si la déclaration ne les donne pas.** Une PR est rattachée à un dépôt par le
`owner/name` de son adresse ; la dernière déposée l'emporte. Elle n'est lue que si la déclaration ne donne pas à la fois la tête et la
base. `gh pr view` lit `headRefName` et `baseRefName` dans le même appel que l'état, donc dans le même cache : 60 s, verrou relâché
(ADR 0095). Une PR que GitHub ne sait pas lire ne fournit aucun champ, mais son adresse et son numéro restent dits.

**D4. La recherche d'une ref est exacte pour un nom déclaré ou lu dans une PR, par préfixe pour le défaut seul.** Un nom déclaré se
cherche à `refs/heads/<h>`, puis à `refs/remotes/origin/<h>`, par égalité stricte : `fix/1` ne trouve pas `fix/1-x`. Le défaut d'une tête
est la branche locale la plus récente nommée `card-<n>` ou `card-<n>-…`. Git liste `refs/heads` et `refs/remotes/origin` en un seul
appel par clone, et la résolution se fait en Python, dans le module Git. Le nom court se calcule en retirant le préfixe, jamais par
`%(refname:short)`. La diff part sur des refs complètes (`<base>...<tête>`) et aucun nom reçu n'est passé à git comme argument : on le
compare à la liste, et seule une ref trouvée dans la liste part dans un appel.

**D5. Le repli dit ce qui manque, sans base de secours.** La vue d'un dépôt (`DiffSource`) porte `missing` (`clone`, `base` ou `head`),
`missing_from` (d'où venait la référence manquante : `declared`, `pull`, `default`, vide pour un clone) et `looked` (où elle a été
cherchée, dans l'ordre). Quand plusieurs manquent, `missing` en nomme une seule : le clone, puis la base, puis la tête ; la base est
cherchée même si la tête est absente, parce qu'une base fausse se voit avant le push. Il n'y a pas de base de secours : sans l'une des
deux refs, aucun fichier. Une base absente et un clone injoignable s'affichent en `warn` et comptent dans la pastille de la carte ; une
tête absente est neutre (« carte sans branche », tant que rien n'est poussé). « Aucun changement » ne s'affiche que si les deux refs ont
été trouvées. La revue (ADR 0053) est validée contre la diff résolue, et son refus dit ce qui manque.

**D6. Le core ne fait aucun `fetch` ; la fraîcheur est dite, pas corrigée.** `stale` vaut vrai quand une base déclarée ou lue dans la
PR n'a été trouvée que sur `refs/remotes/origin/<b>` ; le défaut `origin/HEAD` ne la déclenche jamais, sinon toutes les cartes l'auraient,
et il n'y a pas de seuil d'âge. `fetched_at` donne le dernier fetch du clone (la date de `FETCH_HEAD`), s'il est connu. Un fetch est à
l'agent (ADR 0063).

**D7. Le contrat de la console grandit par champs, jamais de forme.** `CardDiff.sources` : un `DiffSource` par dépôt lu, dans l'ordre des
clones ; chaque `CardChange` dit son `repository`, son `path` restant préfixé (c'est le nom de la revue) ; `branch` est gardé tel quel.
Le vocabulaire de `source` (`declared`, `pull`, `default` ; `parent` depuis l'ADR 0109) est fixé en entier dès la première tranche : le contrat gagne seulement
des champs aux tranches suivantes (la PR : numéro, adresse, état ; la fraîcheur). Les compteurs de l'en-tête (`files`, `added`,
`removed`) sont calculés par la brique, la console ne déduit rien. La diff est lue une fois à l'ouverture de la page de la carte, quel que
soit l'onglet, pour que la pastille existe ; elle n'est relue après un mouvement de la carte que si l'onglet Diff est ouvert. Elle n'est
pas dans `TOUCHING` : une lecture de plus par carte ouverte, jamais en boucle.

**D8. ~~La carte mère n'est pas une source de base.~~** *Renversé par l'ADR 0109 (D2).* Une sous-carte sans déclaration ni PR compare sa
branche à la tête que sa mère a déclarée, lue dans le journal de la mère ; sans cette déclaration, la branche par défaut, comme avant.

## Les amendements

- **ADR 0109** : D8 est renversé ; D1 prend l'ordre déclaration > PR > mère > défaut ; D7 gagne la source `parent` (et `missing_from = parent`).
- **ADR 0053, D1** : la diff vient de la tête et de la base que la carte résout dans chaque dépôt, plus de `card-<n>` contre `origin/HEAD` à
  tous les coups. Sans tête, sans base ou sans clone lisible, la diff dit laquelle manque, au lieu d'un `branch` vide et muet.
- **ADR 0056, D8** : une carte touche les dépôts où sa tête existe (déclarée, lue dans la PR, ou `card-<n>`). Le brief le dit. Le
  `repositories_brief` d'un board à un dépôt reste vide, octet pour octet.
- **ADR 0063, D3** : le module ne connaît que les refs qu'on lui nomme (`Ref`). Card garde les noms : le défaut `model.branch`, ce qu'elle a
  déclaré, ce que dit la PR. Le module Git ne gagne aucune commande qu'un agent pourrait lancer : la lecture reste celle de la console.
- **ADR 0083** (« ce que ses branches ont changé ») : la tête et la base qu'on lui nomme, clone par clone, avec ce qui manque.

- **D4, amendé le 2026-11-28 (carte 226, T6a)** : le défaut `card-<n>` se cherche par préfixe dans `refs/heads/`, puis dans
  `refs/remotes/origin/` ; la branche locale l'emporte. `looked` nomme les deux endroits, dans cet ordre. Une tête poussée dont
  la branche n'existe que sur `origin` se trouve donc, au siège comme ailleurs.
- **D4, amendé le 2026-11-30 (carte 250, T1)** : une **base** au nom exact (déclarée, lue dans la PR ou venue de la carte mère) se
  cherche d'abord à `refs/remotes/origin/<nom>`, puis à `refs/heads/<nom>` : personne ne tient à jour la branche locale d'un clone,
  alors que GitHub compare à la branche distante (templates#14 : 62 fichiers au lieu de 2). La tête garde l'ordre local, puis `origin/`.
  `looked` d'une base liste donc `origin/` en premier. Une base jamais poussée retombe sur la branche locale.
- **D6, amendé le 2026-11-28 (carte 226, T6a)** : le core ne fetch toujours jamais dans le clone d'un agent. Il fetch dans sa
  **copie** (`<runtime>/copies/<owner>/<name>`, voir le glossaire), au plus une fois par minute, sans tenir le verrou de la brique.
  `stale` vaut faux sur une copie, et `fetched_at` s'y montre toujours. Une copie ne garde **aucune branche locale** (le clone
  crée celle de la branche par défaut, que nul fetch ne bouge : elle est supprimée, HEAD détaché) : un nom de base se lit donc sur
  `origin/*`, jamais sur une branche figée. Le verbe `refresh` du module Git (`fetch --prune origin`, sans erreur levée) porte le
  fetch ; le pin INTERFACE de `git` passe de 29 à 30 par cette décision.
- **D6, amendé le 2026-11-30 (carte 250, T2)** : le core fetch aussi le **clone** qu'il lit (`Worksites.changes`), au plus une fois
  par minute et par clone, avec le même code que les copies (`Copies.fresh`) et **sans `--prune`** : les `origin/card-*` des branches
  fusionnées puis supprimées restent, et la diff d'une carte fusionnée garde sa tête. Les marques (`.fetched`, `.failed`, `.lock`) sont
  rangées sous `<copies>/.clones/`, jamais dans le `.git` du Directeur. `stale` change de sens : une base lue sur `origin/` alors que
  le fetch de cette lecture a échoué (hors ligne, distant injoignable) ; la lecture continue sur ce qu'il y a. Une copie du siège n'est
  toujours jamais `stale`. `fetched_at` reste la date de `FETCH_HEAD`, et la console la montre aussi pour un clone (« Lue il y a X »).
- **D4 et D5, amendés le 2026-11-30** : la branche par défaut du dépôt distant se cherche à `refs/remotes/origin/HEAD`, puis à
  `refs/remotes/origin/main` (`DEFAULT_BRANCHES`, dans le module Git ; un dépôt dont la branche porte un autre nom déclare sa base).
  Un dépôt créé sur place
  puis poussé (`init`, `remote add`, `push`) n'a pas de `origin/HEAD` : sa diff était vide et sa mesure sans base, alors que rien n'y
  manquait. Ce n'est pas une base de secours au sens de D5 : c'est la même question, « quelle est la branche par défaut », posée sous
  les noms qu'elle porte, et la ref trouvée est celle que la vue nomme (`origin/main`), jamais `origin/HEAD` à sa place. `looked` dit
  les deux endroits. Une base déclarée ou lue dans une PR reste cherchée par son nom exact, sans repli. La mesure (`git/tree.py`) lit
  la même liste : ce point quitte « Ce qui reste ouvert ».
- **D1, amendé le 2026-12-03 (carte 319, T1)** : la PR que le Directeur choisit pour un dépôt (`Cards.diff(pull=n)`, `?pull=n` dans la console) passe avant tout, déclaration comprise. L'ordre devient PR choisie > déclaration > PR déposée > mère > défaut, champ par champ, toujours dans `wanted` seule. Une seule PR est choisie par lecture ; les autres dépôts gardent l'ordre d'avant. Choisir la dernière PR déposée d'un dépôt, c'est ne rien choisir : la lecture est celle par défaut.
- **D3, amendé le 2026-12-03 (carte 319, T1)** : la dernière PR déposée d'un dépôt est le défaut, et non plus la seule lisible. `pulls_of` rend toutes les PR de chaque dépôt, dans l'ordre de dépôt, une par adresse (à la place de son dernier dépôt). Une PR se désigne par le numéro de son artefact sur la carte, unique sur elle (deux dépôts peuvent avoir chacun leur #418) ; un dépôt plus ancien de la même adresse désigne la même PR. Un numéro qui ne désigne pas une PR d'un dépôt lu de la carte est refusé (`PULL`, introuvable) avant tout appel à `gh` ou à git. GitHub est lu pour chaque PR d'un dépôt qui en a deux ou plus (l'état de chaque option, dans le cache de 60 s des liens), que la déclaration soit complète ou non ; un dépôt qui n'a qu'une PR est lu comme avant.
- **D7, amendé le 2026-12-03 (carte 319, T1)** : le contrat gagne des champs, pas de forme. `DiffSource.pulls` liste les PR du dépôt quand il en a deux ou plus (`DiffPull` : artefact, numéro, adresse, état, titre, `read`) ; `DiffSource.chosen` dit une lecture sur la PR choisie, que la pastille ne compte pas : elle reste celle de la lecture par défaut ; `CardChange.pull` est l'artefact de la PR choisie de son dépôt (0 en lecture par défaut) ; `pull`, `pull_url` et `pull_state` disent la PR lue (la choisie, sinon la dernière). `ReviewComment.pull` dit la lecture sur laquelle un commentaire a été écrit : il est validé contre elle, et sa ligne garde la PR lue de son dépôt (`on_pull`), qui l'y rattache à la relecture ; une ligne d'avant ne la porte pas et s'affiche comme avant. La console garde le choix dans l'adresse (`?pull=n`), qu'un retour arrière rend.
- **ADR 0053, D1** : un commentaire de revue est validé contre la lecture de la PR sur laquelle il a été écrit, plus seulement contre la lecture par défaut.

## Ce qui reste ouvert

- **La référence « avant » des captures** (`artifact/service.py`) suppose toujours `origin/HEAD` ; elle relèvera d'une carte à part.
- **Une PR venue d'un fork** (une tête dans un autre dépôt) n'est pas traitée : sa tête est introuvable, en neutre.
- **Une PR fusionnée ou fermée** compte comme une autre ; sa tête a pu disparaître, et l'avis neutre le dit.
- **La vue cumulée et la vue pile de PR empilées** : il faut d'abord dire ce qu'est une pile (carte 319).
- **Une carte qui déclare tête et base *et* dépose plusieurs PR** rattache ses commentaires à la dernière PR, même si la lecture vient de la déclaration (carte 319).
- **Une PR fusionnée dont la tête a disparu** (`--prune` sur une copie) **ou dont `base...tête` est vide** après un commit de merge s'affiche avec l'avis existant (carte 319).

## Options écartées

- **Une colonne au ledger** pour la tête et la base : une ligne de journal suffit (ADR 0062), sans migration.
- **La carte mère comme base** (D8).
- **Le préfixe pour un nom déclaré** : `fix/1` trouverait `fix/1-x`, une autre branche.
- **Une base de secours** (la branche par défaut quand la base manque) : elle montrerait une diff fausse en la disant juste.
- **Un bouton qui lance git**, un `fetch` du core, une route de gateway pour déclarer (D2, D6).

## Les gardes

- `test_the_core_runs_git_only_in_its_module`, `test_the_core_tells_no_agent_a_git_command`,
  `test_the_core_composes_no_argument_of_a_verb_the_module_git_has`, sans aucune exception ajoutée.
- `test_every_file_of_a_brick_is_an_adapter_or_pure` (`card/branches.py` est pur), `test_every_file_is_named_on_its_line_of_the_map`,
  `test_an_interface_grows_only_by_decision` (les pins `git` et `card`).
- Les tests de `test_git.py` sur de vrais dépôts (D4, D5, D6), ceux de `test_card_activity.py` et de la gateway (D5, D7), de
  `test_card_branch.py` (D1 à D3, D8), `test_card_ownership.py` (D2), `test_every_template_cites_commands_this_cli_has`, et les tests de
  la console (`cards.test.ts`, `ChangeRepo.test.ts`, `useCardDiff.test.ts`).

## Amendement du 2026-12-04 (carte 348) : ce que le glossaire ne dit plus

Le glossaire garde ce que le mot est ; le détail qu'il portait vit ici.

- **La copie du siège (carte 226).** Une **copie** est un dépôt que le core tient sur sa machine pour le lire, jamais pour y travailler : un
  dossier par `<owner>/<name>` sous `<runtime>/copies/`, en minuscules. Le glossaire n'en garde que le mot : il le dit des **sources** de la
  Bibliothèque (ADR 0093) comme de la copie de lecture des dépôts d'un board, qui sert le diff d'une carte (D6). Ce n'est ni un clone ni un
  worktree. (Le glossaire citait l'ADR 0105, « L'agent, une coquille », qui n'en dit rien : la citation est corrigée.)
- Carte 319 (T1) : aucun test de code ; les tests de T2 à T4 portent D1, D3 et D7 amendés (choix de la PR, `PULL` refusé avant `gh`, pastille, commentaire validé sur sa lecture).
