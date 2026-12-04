# ADR 0115 — Le réglage d'une carte : harnais, modèle et effort, choisis à la création, appliqués où naît l'affectation

**Statut** : proposé (2026-12-04), carte 353 de l'instance medicis. Construit en deux temps : le core, la CLI et l'API, puis la console
(le repli du formulaire, le volet en lecture seule). Un type de carte l'expose en déclarant `tunable = true` à son handler : cette
déclaration appartient à l'instance, pas au dépôt. Amende **ADR 0067 D1** et **ADR 0090 D5**.

## Le problème

Sur un board dont le type de carte confie le travail à un agent, le Directeur subit le harnais, le modèle et l'effort du fichier de cet
agent. Pour une carte légère ou pointue, il doit éditer l'agent (ce qui touche toutes ses cartes) ou s'en passer.

## Les décisions

**D1. Un réglage facultatif, choisi à la création, fixé ensuite.** Le *réglage* (`Tuning` : `harness`, `model`, `effort`, chacun
facultatif, vide = celui du fichier de l'agent) se dit à la création de la carte (`NewCard.tuning`) et se garde sur elle
(`cards.tuning`, `card.SCHEMA_V26` : le JSON des seules valeurs choisies, vide pour les cartes d'avant). Aucun verbe ne le change : une
session ne change pas de harnais (ADR 0090 D5), donc le réglage est fixé avant la naissance de la session.

**D2. Le type de carte qui l'offre le déclare.** `handler = { agents = "…", tunable = true }`, dans la forme longue du handler d'un type
(`Post.tunable`), nulle part ailleurs : le poste du board et ceux des stewards le refusent, en disant où la clé va. Le core ne nomme
aucune instance (`test_the_core_names_no_instance`) ; un autre type pourra ouvrir le réglage sans code. Un réglage demandé à un type qui ne
l'offre pas est refusé (`INVALID` `NOT_TUNABLE`, exit 2) avant toute écriture.

**D3. Le réglage se pose dans Agent, à la naissance de l'affectation, jamais sur `Start`.** C'est le piège de la carte. Un réglage posé
sur `Start.model` et `Start.effort` serait écrasé dès le premier lancement, sans erreur : le `Kit` est recalculé à chaque lancement
(`Assignments._terms`) depuis l'agent que l'affectation a gardé (`entry.agent`), et Claude Code reçoit le modèle et l'effort dans la
définition d'agent, qui passe avant `--model` et `--effort`. La prise est `Assignments._declared(birth)` : le réglage (`Birth.tuning`) est
superposé à l'`Agent` déclaré, par une fonction pure (`identity.tuned`), avant que l'affectation ne le garde. `entry.agent`, `entry.model`,
`entry.effort`, le harnais de `_address` et chaque `_terms` suivant le portent. `Start`, `Session` et `LaunchTerms` ne changent pas. Un
fichier d'agent modifié après la création ne change donc ni la naissance ni le lancement suivant de la carte. Cette superposition ne crée
aucune version : modèle, effort et harnais n'entrent pas dans `model.fingerprint`.

**D4. Précédence : demandé, puis le fichier de l'agent, puis le défaut de l'instance.** Un effort seul choisi laisse le modèle du fichier ;
un agent sans fichier prend le défaut de l'instance. L'agent ne dit jamais « carte » : pour lui, c'est « demandé à la naissance ».

**D5. Rien n'hérite.** Un seul endroit s'en sert pour lancer : `pass_.address`, qui en fait `Birth.tuning` (la vue de la carte, `CardView.tuning`, le relit
pour l'afficher). Les délégations (`delegate`
construit sa `Birth`), les sous-cartes d'un split, `Arm`, les routines, les demandes d'évolution et les conversations n'ont pas de
réglage : chacun prend celui de son propre agent. Un handler qui renaît pour la même carte retrouve son réglage.

**D6. La règle d'un harnais sans liste de modèles est écrite une fois.** Un harnais qui n'a pas de `models` ne prend ni modèle ni effort
(`identity.untaken`). L'édition du fichier de l'agent la sert pour refuser ; la superposition d'un réglage la sert pour effacer.

**D7. Le non-lançable est refusé, le non-tenu est dit.** Un harnais inconnu est `INVALID`, un harnais qui ne peut pas lancer (compte non
connecté) est `REFUSED` `HARNESS` avec la raison de Session, avant toute écriture : aucune carte n'est créée. Un harnais qui lance mais ne
tient pas tout ce que le fichier de l'agent déclare (motifs refusés, connecteurs, relève au seuil de contexte : `identity.unheld`) ne refuse
pas : la carte naît, et une ligne de son journal, écrite par le core dans la transaction de sa naissance, dit « ⚠ non tenu par <harnais> : … ».
Le modèle et l'effort qu'un tel harnais efface ne sont pas gardés sur la carte (`Tuned.cleared`). Le formulaire lit le tout en une fois
(`Cards.tuning`, `GET /cards/tuning`), jamais sondé. `Tuned.agent_file` dit si l'agent a un fichier : ce sont alors « les défauts de l'agent », sinon
ceux de l'instance. La page d'une carte porte le même `Tuned` (`CardDetail.tuned`), calculé par Agent pour ce que la carte a demandé, avec
l'origine de chaque valeur et sans refuser un harnais dont le compte s'est déconnecté depuis : la console l'affiche, elle ne recalcule rien. Cette lecture accepte un paramètre facultatif `harness` : donné, la réponse dit ce que
ce harnais efface et ne tient pas du fichier de l'agent (`Tuned.cleared`, `Tuned.unheld`), ce que la console lit quand le Directeur le choisit,
pour avertir avant la création ; sans lui, ce sont les défauts.

## Ce que cette décision amende

- **ADR 0067 D1** (« un agent est le fichier de l'instance, et rien d'autre ») : l'agent n'est plus seul à décider de son réglage. La
  naissance d'une affectation peut en porter un, venu d'une carte ; le fichier reste la seule déclaration de l'agent, et ce qui est
  superposé ne s'écrit jamais dedans.
- **ADR 0090 D5** (le harnais est fixé à la naissance de la session) : inchangé dans son principe. Le réglage est fixé avant cette
  naissance, jamais après.

## La dette

Le catalogue des modèles et des efforts vit dans la console (`utils/models.ts`), hors de `Traits`, tant que Mistral Vibe n'a pas de
liste de modèles. Le jour où il en aura une, le choix de modèle et d'effort lui sera ouvert, et la règle de D6 disparaîtra avec la
différence.

## Les risques que cette décision connaît

- Le compte d'un harnais peut se déconnecter après la création : le lancement échoue comme il échoue aujourd'hui pour un agent sur ce
  harnais. Hors périmètre.
