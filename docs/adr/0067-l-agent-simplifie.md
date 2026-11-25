# ADR 0067 — L'agent simplifié : une identité, rien d'autre ; le poste porte son brief

**Statut** : proposé (2026-11-17) ; amendé par l'ADR 0071 (D1 : `reports_to` n'est plus une clé du fichier) ; amendé par l'ADR 0091 (D1 : le persona accepte `title`) ; amendé par l'ADR 0096 (le format de l'agent perd `[persona]` et gagne `title` et `description` au premier niveau), carte 24 de l'instance medicis, volet A, en attente de la confirmation du Directeur. Les mots du
Directeur : « l'agent effectif ne sait pas ce qu'est un template » ; « fonction et poste semblent redondants » ; « "guide de board"
disparaît comme notion : le texte propre au board est le brief du poste, et il n'entre en jeu qu'à l'affectation ». Amende l'ADR 0032
(les couches, D2 ; le complément de board, D1 ; la fonction, D3 ; la traduction par template, D6 bis) et l'ADR 0042 (la fonction de
l'agent, D1 et D4 ; le complément `[agents.<id>]`, D1). Le volet B (`owns`, le gardien de documents), la rotation et la pondération des
affectations, et les personas restent hors de cette décision.
**Amendé par l'ADR 0076 (2026-11-19), D4** : `template = "<mot>"` revient dans le fichier d'agent comme provenance, sans version, que l'agent ne reçoit pas ; `function` reste refusée.

## Le contexte

Un acteur du travail s'écrivait en quatre endroits : un template du paquet (tiré une fois), le fichier `agents/<id>.toml` de l'instance,
le complément `[agents.<id>]` du board, qui remplaçait champ par champ le fichier, et le poste du board, qui nomme l'agent. Un champ
`function` répétait sur l'agent le type du poste, et le core vérifiait seulement que les deux concordaient. Le fichier gardait même une
note `template = "<id>@<n>"` et le service résolvait trois couches (`Agent.over`) à chaque naissance. Or l'agent est une identité : il
ne doit rien savoir du poste qu'il tient, du board où il le tient, ni du modèle d'où son fichier a été copié.

## Les décisions

**D1. Un agent est le fichier de l'instance, et rien d'autre.** `agents/<id>.toml` (nom, visage, personnalité, instructions, skills,
outils, modèle, effort, `brief`, département, `reports_to`, `conversation`) est sa seule définition. Aucune couche ne le complète : ni
le board, ni le core, ni une brique au-dessus (`Agent.over` et `Birth.over` disparaissent). Une clé inconnue reste une erreur ; `function`
et `template`, que les fichiers d'avant écrivaient, sont refusées en disant ce qui les remplace. Sa version (ADR 0042, D2) reste
l'empreinte de ses instructions et de ses permissions.

**D2. Le type d'un poste se lit à la clé qui le déclare.** `master` (Board Master), un état `master` (Stage Master), `[watch] master`
(Task Master), un type `orchestrator` (Orchestrateur), `[instance] master` (Instance Master) : la clé dit
le type, l'agent n'en dit aucun. Le champ `function` de l'agent disparaît, avec le contrôle de concordance (ADR 0042, D4) : un poste
prend tout agent que l'instance déclare (un fichier, ou le template d'un agent sans fichier, servi alors par l'agent générique). Le
garde-fou perdu (ne pas mettre un « développeur » à un poste de master) est faible, et le board et la relecture le couvrent. Ce qui
suivait la fonction de l'agent suit le type du poste qu'il tient : `[priority] functions` ordonne par le type du poste que tient l'agent
d'une session (le premier que lui donnent les boards et l'instance), et le recrutement d'un agent propose tous les postes du board.

**D3. Le complément de board `[agents.<id>]` disparaît ; le texte du board est le brief du poste.** Un poste se déclare comme avant (un
agent, une liste, des poids), et sa forme longue prend un `brief` :

    orchestrator = { agents = "card-orchestrator", brief = """…""" }
    master       = { agents = { ravel = 2, messiaen = 1 }, threshold = 60, brief = "…" }

C'est la forme longue de l'ADR 0042 (D6), qui portait déjà `threshold` ; `agents` accepte les trois formes d'un poste. Le brief est le
travail à faire à ce poste, dans ce board. Il n'entre en jeu qu'à **l'affectation** : le premier message d'une affectation dit d'abord le
`brief` de l'agent (ADR 0032, D7 bis), puis le brief du poste, puis les données de la naissance. L'agent, lui, ne le connaît pas. Le brief
vient toujours de l'owner : le poste pour un master, un orchestrateur, un stage master ou un task master ; le texte de la délégation pour
une tâche déléguée ; la carte pour une carte. Un seul mécanisme. Un fichier de board qui écrit `[agents.<id>]` (ou l'ancien `[roles.<id>]`)
ne se lit plus, et dit où écrire (« un agent s'écrit dans agents/<id>.toml de l'instance ; le texte propre au board est le brief du
poste »). Le board ne déclare plus aucun agent : un agent nommé par un poste est déclaré par l'instance, ou le board ne se lit pas.

**D4. Le template n'est qu'un modèle copié à la création.** `debussy instance agents pull` copie le fichier du paquet dans `agents/<id>.toml`
et l'oublie : plus de champ `template`, ni de version `@n` dans les templates du paquet, ni de résolution au chargement. Les états d'un
template se réduisent à `to_pull` (pas de fichier de cet id) et `pulled` (un fichier : il est l'agent, sans lien avec le modèle).
`diff` montre toujours l'écart du fichier avec le template d'aujourd'hui ; ce qui disait « en retard » (`behind`) et « à soi » (`own`)
n'a plus de sens. Le template reste le moyen pour un agent sans fichier d'être connu d'un poste (l'attention de l'instance dit lequel
tirer).

**D5. Les mots.** « Rôle » (déjà évité par le glossaire) et « fonction » ne désignent plus rien : « poste » est le seul mot, et son type
se lit à la clé. Le glossaire garde « type de poste » ; dans le code, le champ du poste s'appelle encore `function`
(`Post.function`, `function_name` des vues de poste), et le renommer est un suivi, sans effet sur ce que le Directeur écrit.

## La migration d'une instance

1. Dans chaque `agents/<id>.toml` : retirer `function` et `template`. Un fichier qui garde l'une des deux ne se lit plus, et le dit.
2. Dans chaque `boards/<id>.toml` : pour chaque `[agents.<x>]`, déplacer le texte propre au board dans le brief du poste qui nomme `<x>`
   (`master`, `orchestrator`…, forme longue), puis retirer la table. Ce qui vaut sur tout board (la manière d'être de l'agent) va dans
   `instructions` du fichier d'agent ; ce qui dit le travail ici (états, artefacts, dépôt, commandes du board) va dans le brief. Un
   `model`, un `persona` ou des `skills` qu'un `[agents.<x>]` écrivait vont dans `agents/<x>.toml`.
3. Un agent que seul un board déclarait (un `[agents.watcher]`, un `[agents.archivist]`) reçoit son fichier `agents/<x>.toml`.
4. Dans `debussy.toml` : `[priority] functions` garde sa clé et ses mots, lus désormais sur le type du poste que tient l'agent.

Le même mouvement vaut pour `docs/examples/*.toml` et le board `meta` du core.

## Options écartées

- **Un agent par board** (`orchestrator-debussy`) : multiplie les agents ; le brief du poste porte la différence.
- **Un « guide de board » que l'agent lit** : une notion de plus ; le texte est le brief du poste, donné à l'affectation.
- **Garder `function` en information** : un mot sans effet qu'un fichier et un board pourraient contredire.
- **Garder `template = "<id>@<n>"` en note** : une trace d'un lien que l'agent n'a plus à connaître.

## Amendement (ADR 0096, carte 167, 2026-11-24)

Le format de l'agent perd `[persona]` et gagne `title` et `description` au premier niveau (hors version, hors kit). Le nom, le visage et la
personnalité sont ceux d'une persona (`personas/<mot>.toml`) que `cast.toml` associe à l'agent. L'ancien bloc `[persona]` est lu encore une
version, là où `cast.toml` n'a pas de ligne.

## Amendement (ADR 0093, D11, carte 167, 2026-11-25)

Le format de l'agent gagne `[[requires]]` : des blocs `sources = ["owner/repo", …]` qui disent où chercher ses skills. Hors version
(`model.VERSIONED`) et hors kit, comme `template` et `department` ; l'assignation ne la garde pas (`GONE`).
