# ADR 0038 — La priorité : quand des sessions attendent une place, l'instance dit qui passe d'abord

**Statut** : proposé (2026-11-10), en attente de la confirmation du Directeur ; amendé le 2026-11-10 (D1, D3 : par fonction, ADR 0042). Vient de sa demande (carte 30) : le message d'un Board
Master, court et d'effet immédiat, attendait derrière les orchestrateurs de cartes ; une priorité « entre postes, entre boards, voire
entre étapes », « configurable au niveau de l'instance ».

## Le contexte

La capacité des runs est une gate souple (ADR 0013) : un message qui n'a pas de place est retenu (`held`) et la passe
(`Sessions.sweep`) le réveille, du plus ancien au plus récent. Toutes les sessions sont à égalité. Session ne nomme aucune brique
au-dessus (ADR 0016) : elle ne sait ni ce qu'est un board, ni une étape.

## Les décisions

**D1. L'instance déclare l'ordre dans `debussy.toml`, `[priority]`.** Trois listes, chacune du plus urgent au moins urgent :
`functions` (les fonctions des agents, ADR 0042 D4 : `instance-master`, `board-master`, `lane-master`, `stage-master`,
`orchestrator`), `boards`, `states`. Un mot que la liste ne nomme pas passe après ceux qu'elle nomme, et un agent sans fonction aussi ; une liste absente n'ordonne rien ; sans `[priority]` rien ne change. Une clé
inconnue ou une liste mal formée est `BAD_INSTANCE` : l'instance refuse de démarrer, une passe ne tombe jamais sur un fichier faux. Le
noyau la lit avec le reste de la définition (`kernel.instance.Priority`) : un changement vaut au redémarrage, comme le reste de la
définition.

*Amendé le 2026-11-10.* La priorité se disait par rôle, `roles` ; depuis l'ADR 0042 le rôle d'une session est l'id de l'agent qui
la joue, et l'ordre se dit **par fonction** : deux agents d'un même poste ont le même rang, un agent nouveau prend celui de sa
fonction sans que `[priority]` change. `roles` ne se lit plus : `BAD_INSTANCE`, qui dit d'écrire `[priority] functions = […]`,
comme l'ADR 0032 D4 l'a fait des anciennes formes (aucune instance ne l'écrivait encore : un refus clair vaut mieux qu'une
traduction qui devinerait la fonction d'un ancien rôle).

**D2. On compare dans l'ordre : la fonction, puis le board, puis l'étape, puis l'ancienneté.** Le rang d'une session est le triplet de
ses places dans les trois listes (`Priority.rank`), comparé terme à terme ; à rang égal, le plus ancien d'abord, comme avant.

**D3. Session ordonne, une brique au-dessus dit le rang.** `Sessions.sweep(rank=)` reçoit une fonction `(owner, role) -> tuple` et
trie ce qui attend avec elle, la plus basse d'abord ; sans `rank`, l'ordre d'avant. `Debussy.ranking()` (`build.py`, la racine de
composition) la compose : la fonction est celle de l'agent qui joue la session (son rôle en est l'id, `Assignments.functions()`), le board et l'étape sont ceux de la carte dont son agent est l'orchestrateur
(l'owner de l'agent, `card:<id>`), ou le board dont il est le master (`board:<id>`). Le rang est recalculé à chaque passe : une carte
qui change d'étape change de rang sans rien à resynchroniser, et rien n'est gardé dans le grand livre. Aucune lecture quand une seule
session attend, ou quand l'instance n'ordonne rien. Les fonctions se lisent dans les fichiers des agents (`agents/` de l'instance) : une
fois par passe, à son premier rang, jamais pour chaque session ; pas du tout quand `functions` est absente. Un agent changé de
fonction prend son rang à la passe suivante, sans redémarrage, comme un poste le vérifie.

## Ce qui n'est pas décidé

La préemption : la priorité choisit qui prend la prochaine place libre, elle n'interrompt aucun run, et un message qui arrive au moment
où une place est libre la prend sans passer par la file. Une place réservée aux postes du haut. Le rang dans la file dit dans le motif
d'un message retenu. Le rôle « Task Master », qui n'existe pas encore (carte 28) : sa fonction se nommera dans `functions` quand elle existera.
