# ADR 0044 — La demande : le Directeur demande des artefacts pour une étape, au fil de la carte

**Statut** : proposé (2026-11-10), en attente de la relecture du Directeur. Vient de la carte 54 « Demander une Liste d'artefact ».
Amende l'ADR 0021 (une troisième forme de condition) et l'ADR 0025 (le verdict peut porter la demande).

## Le problème

Les artefacts qu'une carte doit porter sont ceux du board : `when = { artifact = "<type>" }` (ADR 0021) les exige de **toutes** les
cartes, figés à l'écriture du fichier. Le Directeur veut choisir, **carte par carte et au fil de la carte**, ce qu'il attend ensuite :
un prototype interactif à l'idée, des captures avant/après en validant le cadrage, et ainsi de suite, certains obligatoires, d'autres
seulement souhaités.

## Les décisions

**D1. Une demande est une ligne du journal, du genre du core `demand`.** Elle vise une **étape** (un état du chemin du type de la
carte, en avant de celui où elle est ; par défaut le suivant) et nomme des types d'artefact de ce type de carte, chacun **obligatoire**
ou **facultatif**. Elle n'est jamais réécrite : pour une étape, la dernière demande remplace la précédente ; des étapes différentes
coexistent, c'est ce qui rend la demande progressive. Aucune migration : une ligne de journal, pas une colonne.

**D2. Le Directeur seul demande** (droit déclaré, ADR 0018 : une erreur évitée, pas une frontière de sécurité). Une session qui
tente de demander est refusée (`DIRECTOR_ONLY`, exit 3).

**D3. Deux voies, un seul verbe `Cards.demand`.** À la naissance de la carte (`NewCard.ask`, la ligne suit `created`) ; à un gate
(`Decide.ask`) : la décision et la demande s'écrivent dans **une seule transaction**, donc « Go » + « des captures avant/après pour
la validation » est un seul geste, et une demande invalide n'écrit pas la décision, une décision refusée n'écrit pas la demande.
Seule (`card demand`, `POST /cards/{id}/demand`), elle sert aussi à demander après un « Réviser ». La brique Board juge la demande
(étape à venir sur le chemin, types déclarés, au moins un, jamais obligatoire et facultatif à la fois) ; la carte l'écrit.

**D4. Le board gagne une forme de condition : `{ demanded = true }`.** Elle tient quand chaque type **obligatoire** demandé
**pour l'état qu'on entre** a un dépôt **postérieur à la demande** (un vieux dépôt ne répond pas à une nouvelle demande), et quand
rien n'a été demandé pour cet état. Le **facultatif ne bloque jamais**. La condition vaut pour l'état qu'on entre : `holds` reçoit
l'état visé. Forme de carte seulement. Une demande ne vise qu'un état qui porte cette condition : sinon elle ne
serait jamais appliquée, et elle est refusée (`invalid`).

**D5. Elle s'ajoute, elle ne remplace pas.** Toutes les conditions d'un état tiennent. La règle statique du board (« le cadrage est
toujours là » : `{ artifact = "framing" }`) reste ; la demande ne peut qu'ajouter des exigences, jamais en lever. Une demande d'un
type que le board exige déjà ajoute pourtant une exigence : il faut aussi un dépôt **postérieur à la demande** (un vieux dépôt ne
suffit plus) ; la vue le dit (`always`).

**D6. La brique Board lit, ne nomme pas la carte.** Le genre `demand` rejoint les genres que le core écrit (`CORE_KINDS`,
`EntryKind`) ; `fold` plie le journal en une troisième valeur, les demandes par état (`Facts.demands`), comme il plie les dépôts et
les décisions. Board reste sous Card (ADR 0016). La vue de la carte (`CardDetail.demands`) dit, par type demandé, s'il est
obligatoire, déposé, manquant, exigé de toute façon : calculé une fois, dans Board ; la console l'affiche seulement.

## Ce que la demande ne fait pas (questions du cadrage, tranchées en suivant ses recommandations)

- Une demande part toujours de zéro : un type d'artefact ne déclare pas de valeur par défaut (`ask`) dans le board.
- Le facultatif est une préférence affichée : la carte ne l'« attend » pas.
- Le gate n'est pas refusé tant qu'un obligatoire manque : « Réviser » avec une demande renvoie à l'orchestrateur, la carte rentre de
  nouveau et la condition vérifie.
- L'orchestrateur ne propose pas de demande : il lit celles du Directeur (`card show`), elles lui sont dites avec la décision.

## Conséquences

La brique Board valide `{ demanded = true }` et expose `Cycle.demand` / `Cycle.demands` ; Card écrit la ligne et la plie ; la CLI
(`card demand`, `--ask TYPE[:optional] [--for ÉTAPE]` sur `card create` et `card decide`) et la gateway (`POST /cards/{id}/demand`,
`ask` dans la création et la décision) la portent. Le board `self` ajoute la condition aux états qu'on n'entre qu'après un gate. La
console (tranche suivante) offre le sélecteur à la création, dans le formulaire du verdict, et marque les onglets d'artefacts.

## Amendement (2026-11-11, carte 17) : ce qu'un état laisse demander

**D4 amendée.** Un état déclare les types d'artefact qu'on peut y demander : `demandable = ["demo", …]` (`[[states]]`, une carte seulement). Sans `demandable`, on n'y demande **rien** : plus de repli sur « tous les types du type de carte ». Déclarer `demandable`
fait appliquer les demandes : la grammaire ajoute `{ demanded = true }` aux `when` de l'état s'il n'y est pas (écrit à la main, il reste
accepté, sans doublon). Chaque id est un type d'artefact que le board déclare, une fois. `Cycle.demand` refuse (`invalid`, `DEMAND`) un type
hors `demandable` de l'étape visée, et `ask_steps` ne garde que les étapes qui en déclarent. Les vues le disent (`StateView.demandable`,
`StepView.demandable`) : la console ne propose que ces types pour l'étape visée et ne porte aucune règle.

**Amendement (2026-11-24, carte 143).** À la création, l'étape visée est implicite : la console ne vise que la première étape demandable après la naissance, sans sélecteur (D3 : les suivantes se demandent au verdict ou par une demande seule) ; le sélecteur d'étape reste au verdict et à la demande seule.

## Amendement (2026-12-14, carte 536) : D1 bis, le souhait

**D1 bis. Un souhait est une demande sans étape.** C'est la même ligne `demand`, avec `for = ""` : pas de nouveau genre de ligne, ni de
nouveau verbe (`Cards.demand`, `Ask` gagne `anytime` et `note`), ni de nouvelle route. Le Directeur le pose depuis la CLI
(`card demand --anytime --ask TYPE --note "…"`) ou la passerelle (`POST /cards/{id}/demand`). Il suit D2 (le Directeur seul) et D3
(dit au handler, avec sa note).

- **Sans étape, toujours facultatif.** `anytime` avec `to` ou un type obligatoire est refusé (`invalid`, `DEMAND`). `--for` est refusé avec
  `--anytime` côté CLI.
- **Tout type que le type de carte déclare, à tout état**, y compris en Atterrissage : `demandable` ne régit que ce qui **bloque** (D4,
  amendement de la carte 17). Le souhait ne le lit pas, et le repli de la carte 17 (« tous les types ») reste supprimé : un souhait ne bloque rien.
- **Cumulatif.** Pour chaque type, le dernier souhait qui le nomme compte (`Facts.wishes`, la place de la ligne) ; aucun souhait n'en remplace
  un autre, et aucun ne remplace une demande par état. D1 (« la dernière demande d'une étape remplace la précédente ») ne vaut que pour les étapes.
- **Aucun gate.** `fold` range le souhait dans `Facts.wishes`, jamais dans `Facts.demands`. `Demanded` ne lit que les demandes par état : aucun
  gate ne voit un souhait, par construction. Le board décide de ce qui bloque, le Directeur de ce qu'il demande.
- **Une note d'une ligne**, facultative (280 signes au plus), écrite dans le texte de la ligne (`Note : …`, réduite à une ligne) : le handler la
  reçoit avec la demande. Elle vaut pour toute demande, avec ou sans étape ; elle n'est pas stockée à part.
- **L'étagère et le parcours.** Un type facultatif que la ligne d'une demande nomme, avec ou sans étape, prend son étagère (`shelves(…, named)`),
  donc sa place dans le parcours, sans attendre son premier dépôt. Un dépôt postérieur au souhait le marque déposé ; `pending` compte le souhait non
  servi, et `spare` garde la pièce à répondre qu'il nomme.
- **Hors de ce périmètre** : retirer un souhait (pas de verbe), rendre un souhait obligatoire (le cadenas reste dans la demande par étape),
  redemander une version déposée.
