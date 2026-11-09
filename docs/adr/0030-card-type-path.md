# ADR 0030 — Le chemin d'un type de carte, que le cadrage peut changer

**Statut** : accepté (2026-11-09). Conçu avec le Directeur une question à la fois, relu par un utilisateur simulé et une revue
d'architecture, puis réconcilié avec l'ADR 0022, livré entre-temps (le Directeur : « type changeable » ; « un board a forcément un
type, ça fait partie de sa configuration, le board master peut aider à en créer un » ; « succès et échec sont distingués » ; « la
carte égarée, elle peut aller n'importe où, c'est le board master qui la replace »). Amende l'ADR 0022 (D1 : le type fixé à la
création, le type implicite) et l'ADR 0017 (la fin d'une carte, la carte égarée).

L'ADR 0022 dit ce qu'une carte d'un type **porte** (artefacts, décisions, genres de ligne, orchestrateur) ; le type ne touche pas aux
états. Le Directeur veut davantage : « le type de carte est bien plus complexe » qu'une étiquette, et choisir le type est un des
premiers gestes du cadrage (une carte rapide, une carte avec effort de conception, une carte d'analyse, un livrable externe). L'ancien
moteur en avait l'idée (#32 : une typologie, « une suite ordonnée d'étapes du catalogue ») sans la tenir.

## Les décisions

**D1. Un type est aussi un chemin parmi les états du board.** `states = [...]` dans `[[types]]` : les états par lesquels passent ses
cartes, dans l'ordre du board (sans : tous). Le board garde tous les états, leurs conditions et ses colonnes, une seule vue partagée ;
une carte ne passe que par le chemin de son type. Elle naît à l'état de naissance du board s'il est sur son chemin, sinon au premier
état de son chemin. Écarté : une machine d'états par type (les colonnes ne se partageraient plus).

**D2. Le `from` du board est le défaut, le type le remplace état par état.** `from = { état = [...] }` dans un type : pour ses cartes,
ce `from` remplace celui du board ; sans, celui du board vaut, réduit aux états du chemin. Sans cela, faire sauter `review` à une
`analyse` l'ouvrirait aussi à une `evolution`. La grammaire refuse un chemin hors de l'ordre du board, ou dont un état est
inatteignable depuis sa naissance (« le from du board, réduit au chemin, est vide : donnez un from au type »).

**D3. Le type d'une carte se change, tant que son état est sur le nouveau chemin** (amende 0022, D1). À la création : le type nommé,
sinon le premier du board. Ensuite, `debussy card type --id N --to T` (`POST /cards/{id}/type`) : une ligne `type` au journal, genre
du core, signée par qui l'a posée. Refusé (409) si l'état de la carte n'est pas sur le chemin du nouveau type, avec les types possibles
depuis là. La fenêtre du choix vient des chemins : les états du cadrage sont sur le chemin de tous les types entre lesquels on choisit.
Les artefacts et décisions déjà posés restent (jamais réécrits) ; le nouveau type dit seulement ce qui s'ajoute. Aucun droit propre :
qui change un type relève des rôles (ADR 0028), déclaré, jamais prouvé (ADR 0018).

**D4. Un board a forcément un type** (amende 0022, D1). Plus de type implicite : un board sans `[[types]]` est valide (il existe, son
master répond) mais ne prend aucune carte (`refused`, `NO_TYPE`), et sa page demande d'en créer un. Créer un type, c'est le demander
au master du board (`debussy board type`, `POST /boards/{id}/types`), qui l'écrit dans le fichier ; l'éditeur reste ouvert pour
l'écrire soi-même. La définition de départ d'un board a un type. On ne reprend pas les cartes d'avant : une carte dont le board ne
déclare plus le type est **hors de son type** (D6).

**D5. Une fin dit comment elle finit : succès ou échec** (amende 0017). `end = "success"` ou `end = "failure"` sur un état
(`end = true` est refusé, avec la raison). Une carte à un état de fin a une **issue**, que la brique Board juge et que la carte porte
dans ses vues et compte.

**D6. Une carte égarée va n'importe où, et le master la replace** (confirme l'ADR 0017 amendé, #209). Une carte à un état hors du
chemin de son type, ou que le board ne déclare pas, peut entrer dans n'importe quel état de son chemin, quel que soit son `from`. Une
carte hors de son type (son type n'est plus déclaré) se déplace selon le seul board, ne porte rien de nouveau, et peut recevoir
n'importe quel type. Sur le board, elles sont à part ; le master, à qui l'on dit les cartes de son board, les voit marquées et les
replace.

**D7. Le reste suivra sous la même forme.** Les rôles d'un type (ADR 0028), ses enfants, sa destination, un modèle de brief, et les
types de ligne (ADR 0024) reprendront le chemin quand ils seront livrés.

## La grammaire

    [[states]]   … end = "success" | "failure"
    [[types]]    … states = ["todo", "doing", "done"]     facultatif : son chemin, dans l'ordre du board (sans : tous)
                   from = { done = ["doing"] }            facultatif : remplace le from du board, pour ses cartes

## Options écartées

- **Le type fixé à la création** (0022) : choisir le type est un geste du cadrage, qui vient après.
- **Le type implicite** (0022) : un board sans type n'est pas configuré ; le master aide à le faire.
- **`end = true`** : le Directeur distingue succès et échec.
- **Une carte égarée qui revient d'abord à sa naissance** : le Directeur préfère qu'elle aille n'importe où, et que le master la replace.
