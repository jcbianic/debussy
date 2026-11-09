# ADR 0019 — Le type de carte : un chemin parmi les états du board, que le cadrage choisit

**Statut** : accepté (2026-11-09, le Directeur : « oui va sy », avec les quatre changements venus des relectures). Conçu avec lui, une question à la fois (Q1 à Q11) ; les points
marqués *(délégué)* ont été tranchés sur les recommandations de la session (« va au bout […] en suivant tes recommandations »), puis
relus par un utilisateur simulé et par une revue d'architecture. Amende l'ADR 0017 (D2, D4, A3) ; ne change rien d'autre.

Le Directeur : « le board doit définir sa typologie de carte », et « le type de carte est bien plus complexe » qu'une étiquette.
L'ancien moteur avait quatre axes qui en tenaient lieu, chacun câblé ailleurs : `kind = process | ux` (posé au cadrage, il exigeait
des captures et un verdict), le contexte (fixé à l'armement, seul à changer les états et la destination), la source, la carte mère ;
le genre de ligne `release | feature` n'a existé que dans le glossaire ; #32 proposait des typologies (évolution, correctif,
analyse…) comme « une suite ordonnée d'étapes du catalogue ». #133 et #136 ont jugé qu'une règle comme la garde `ux` doit devenir
une déclaration du board, jamais un champ que le core interprète. Le type de carte est cette déclaration.

## Les décisions

**T1. Un type est un chemin parmi les états du board** (Q1). Le board déclare tous les états, leur ordre et ses colonnes ; chaque
type en choisit un sous-ensemble, son **chemin**, dans l'ordre du board. Les colonnes restent une seule vue partagée : une carte n'y
occupe que les états de son type, et sa tuile dit son type. Écarté : un type sans effet sur les états (le `ux` d'autrefois sous un
autre nom), ou une machine d'états par type (le board ne serait plus qu'un sac de flux, aux colonnes impossibles à partager).

**T2. Le `from` du board est le défaut, le type le remplace état par état** (Q2). Sans `from` propre, un état du chemin garde celui
du board, réduit aux états du chemin ; avec, celui du type vaut pour ses cartes seules (`[]` : on n'y entre de nulle part, comme au
board). Sans cela, faire sauter `review` à une `analyse` obligerait à l'ouvrir aussi à une `evolution`. Une carte naît au premier
état de son chemin : `start = true` quitte `[[states]]` *(délégué)*, la naissance est celle du type. La grammaire refuse un état du
chemin inatteignable depuis la naissance, en disant pourquoi (« le `from` du board, réduit au chemin, est vide : donnez un `from` au
type »).

**T3. Un board sans type n'a pas de carte, et demande qu'on en crée un** (Q3, Q4 ; le Directeur : « un board doit avoir un type de
carte, s'il n'en a pas, il demande à en créer un » ; « on ne gère pas le legacy »). Un fichier sans `[[types]]` reste valide (le
board existe, son master répond) ; poser une carte dessus est refusé (`refused`, 409, sortie 3 : « le board X n'a pas encore de type
de carte »), et sa page offre « Créer un type de carte » à la place de « Nouvelle carte ». Pas de type implicite, pas de reprise
des cartes d'avant : elles sont hors de leur type (T10).

**T4. Créer un type, c'est le dire à la session d'auteur du board** (Q5, comme D1 bis). Le Directeur donne un id, un libellé et, en
mots, ce qu'est le type (console, `debussy board type`) ; Debussy le dit à `author-<id>` (owner `board:<id>`, rôle `board-author`),
réveillée même archivée, démarrée si le board a été écrit à la main. Elle écrit l'entrée `[[types]]` (à la fin : l'ordre décide du
type d'accueil, T5), vérifie le fichier, le commite seul ; la passe adopte la définition. L'éditeur reste ouvert pour l'écrire
soi-même. Un nouveau board naît avec un type : la définition de départ en a un, et la session qui écrit un board en écrit au moins un.

**T5. Une carte naît avec un type, et le cadrage peut le changer** (Q6, Q7 ; le Directeur : « un des premiers rôles du cadrage ça
peut être de choisir le type de la carte […] carte rapide, avec effort de conception, d'analyse ou purement de livrable externe »).
À la création, le type nommé, sinon le **premier type du board**, son **type d'accueil** ; un type que le board ne déclare pas, ou
un type sans board, est `invalid` (422, sortie 2). Un board qui veut voir ce qui n'est pas encore cadré en fait son type d'accueil
(`a-cadrer`, chemin `todo`, `abandoned`). Changer le type est un acte de la carte (`debussy card type --id N --to X`), signé au
journal ; le même type ne change rien ; refusé sur une carte archivée. **Règle : l'état actuel de la carte est dans le chemin du
nouveau type**, sinon refusé (409, sortie 3) avec les types possibles depuis là. La fenêtre du choix vient des chemins eux-mêmes :
les états du cadrage sont dans le chemin de tous les types entre lesquels on choisit ; une carte entrée dans `conception` ne passe
plus à un type qui n'y passe pas. Aucun droit propre dans le core : qui peut changer un type relève des rôles (#76, #201) et reste
déclaré, jamais prouvé (ADR 0018).

**T6. Un type se décrit, pour qui le choisit** (Q8). `label` et `description` (texte libre, facultatif) vont là où l'on choisit :
`debussy board show`, le résumé du master, le refus d'un changement de type, le formulaire « Nouvelle carte », l'exploration de
`/cards`.

**T7. Le board tient le catalogue des artefacts, chaque type y choisit les siens** (Q9). `artifacts = [...]` dans un type nommera des
`[[artifacts]]` du board (sans : aucun) ; une carte refusera un artefact que son type ne porte pas. Les artefacts posés survivent à un
changement de type (jamais réécrits, #136) : le nouveau type ne dit que ce qui peut s'ajouter. *Livré avec les artefacts de la
carte* (délégué, après la revue) : sans lecteur, la clé serait la déclaration qui ne garde rien qu'A1 a retirée pour `when`.

**T8. L'issue d'une carte : ses états de fin, déclarés par le board, que le chemin du type reprend** (Q10, *amendé après la revue*).
Un état du board peut porter `outcome = "success"` ou `"failure"` ; le chemin d'un type contient au moins un état de succès (refusé
sinon). Ainsi chaque type dit ce que « fini » veut dire pour lui (`done` pour `rapide`, `answered` pour `analyse`, `sent` pour un
livrable), sans répéter `abandoned` dans chaque type, sans défaut qui ferait d'un abandon un succès, et l'issue d'une carte survit à
un type retiré. Une carte à un tel état a une **issue** (`success`, `failure`) ; sinon elle est en cours. C'est le board qui la juge
(une règle de sa définition, ADR 0016) ; la carte la porte dans ses vues et la compte. L'issue sert l'exploration de `/cards`, le
résumé du master et, plus tard, la mère « finie » (la condition `children` de #136 lira l'issue, pas un mot d'état). Fini n'est pas
figé : le `from` dit si l'on en ressort (rouvrir) ; l'archivage reste un acte à part.

**T9. Le journal gagne un genre, `type`** (Q11). Le core l'écrit à la création (de quel type la carte est née) et à chaque
changement. Les genres que le board déclarera (verdicts, jalons) restent à #165 ; s'il les déclare, ce sera sans doute sous la même
forme qu'états et artefacts, un catalogue au board que chaque type reprend.

**T10. Une carte hors de son type** *(délégué, amendé après la revue)*. Une carte d'un board dont le type n'est plus déclaré (type
retiré ou renommé), ou au type vide (née avant cette décision), est **hors de son type** : elle se déplace selon les états et le
`from` du board seuls, comme avant les types, et peut recevoir n'importe quel type déclaré (la règle de T5 ne s'applique pas à elle).
Si son état n'est pas dans le chemin de ce type, elle est **égarée** : une carte à un état hors du chemin de son type peut toujours
entrer à la naissance de son type (A3, étendu du board au type). Un board édité jusqu'à n'avoir plus de type garde donc ses cartes
mobiles ; il n'en accepte plus de nouvelle. Sur le board, une carte hors de son type ou égarée est parmi les `strays`. Une carte sans
board n'a pas de type et prend toujours n'importe quel mot. Archiver ne dépend pas du type.

**T11. Une définition active que la grammaire ne lit plus** *(délégué, après la revue)*. Retirer `start` rend illisibles les
définitions actives qui l'écrivent ; la règle vaut pour tout changement de grammaire à venir. Un tel board reste listé et sa page
s'ouvre, avec la raison (« définition active illisible : … ») ; ses cartes se lisent, aucune ne se crée ni ne bouge, jusqu'à ce que
son fichier passe et soit adopté. On ne réécrit pas les fichiers des instances.

**T12. Ce qui ne passe pas encore par le type** *(délégué)* — chacun arrive avec son ticket, sous la même forme (une liste du type
qui reprend une déclaration du board) : les **conditions d'entrée** (A1 ; `when` sur un état du board, que le type pourra remplacer
comme `from`) ; les **rôles** qui travaillent un type (Agent, #201) ; les **enfants** qu'un type admet (deux niveaux, #136) ; la
**destination** (pour l'heure celle du board pour tous ses types, A6 ; un livrable externe est un type sans artefact de dépôt) ; un
**modèle de brief** par type.

**T13. `/cards` devient l'exploration des types** *(délégué ; A5)*. Pour chaque board, ses types : libellé, description, chemin,
issues, et combien de ses cartes non archivées sont en cours, réussies, échouées ; un type ouvre la liste de ses cartes. Les cartes
sans board y restent. Les définitions sont lues dans le registre seul (pas de fichier, de clone ni de session : la console la lit
souvent), les comptes en une requête groupée ; la console dessine sans calculer (ADR 0016).

## La grammaire

    [[states]]     id, label, from = [états],       start disparaît (T2) ; from reste le défaut de tous les types
                   outcome = "success" | "failure"  facultatif (T8)
    [[types]]      id (un mot), label, description,
                   states = [états]                 requis : son chemin, dans l'ordre du board
                   from = { état = [états] }        facultatif : remplace le from du board pour ces états, pris dans le chemin

Refusés avec leur place : un type déclaré deux fois ; un chemin hors de l'ordre du board ; un état ou un `from` hors du board ou du
chemin ; un état du chemin inatteignable depuis la naissance ; un chemin sans état de succès ; quand le board a des types, un état
qui n'est dans le chemin d'aucun (un état mort est une faute de frappe : retirer un type oblige à retirer ses états propres).

## Options écartées

- **Type fixé à la création** (comme le board et le parent) : proposé, écarté par le Directeur : choisir le type est un geste du
  cadrage, qui vient après la création.
- **Type implicite pour un board sans types, mot vide résolu au type par défaut** : le Directeur ne veut ni de l'un ni de l'autre ;
  le second ferait changer de type, dans le dos de tous, les cartes d'un board dont on change le défaut.
- **`success` et `failure` déclarés par type, `success` par défaut au dernier état** (Q10 d'abord) : `failure = ["abandoned"]` à
  répéter dans chaque type, et un type qui l'oublie compte ses abandons comme des succès ; l'issue disparaissait avec le type.
- **Une carte hors de son type immobile** jusqu'à ce qu'on lui en donne un : chaque carte d'aujourd'hui gelée au premier jour.
- **Refuser une édition du board qui retire un type que des cartes portent** : le board ne connaît pas ses cartes (D4).
- **Artefacts déclarés dans chaque type, sans catalogue** : un artefact partagé (`diff`) dupliqué, et ses copies qui divergent.
- **Le genre de carte comme champ que le core interprète** (`kind == "ux"`) : l'erreur que #133 relève.
