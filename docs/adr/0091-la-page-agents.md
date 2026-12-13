# ADR 0091 — La page Agents : une seule vue, l'équipe par département, un lieu par colonne

**Statut** : proposé (2026-11-22), carte 114 de l'instance medicis, « repenser les pages Organisation ». Amende l'ADR 0042 (D10 : la page
Organisation et ses vues ; D1 : les clés du fichier de l'agent) et l'ADR 0067 (D1 : les clés du persona). Remplace l'ADR 0071 (D4 : la console
garde Postes · Départements · Liste). Cite l'ADR 0079 (la recrue d'un board). Le prototype de référence est l'artefact 3564 de la carte.

## Le contexte

Le Directeur cherche d'abord qui compose l'équipe, puis qui tient quoi et où, et regarde le coût en dernier. Les trois vues de la page
(Postes, Départements, Liste) répartissaient ces réponses sans jamais montrer, pour un agent, ce qu'il tient à l'instance et sur chaque
board. Depuis l'ADR 0079, une recrue d'un board n'est pas forcément titulaire d'un poste : aucune vue ne la disait.

## Les décisions

**D1. Une seule vue, sans sélecteur.** La page s'appelle **Agents** et vit à `/agents` (la fiche d'un agent à `/agents/<id>`) ; `/organisation…`
y mène par une redirection permanente qui garde la query et le hash. Postes, Départements et Liste disparaissent, avec leurs commandes
(`p`, `d`, `l`), leur cookie et leurs textes. Toute ancienne adresse `?view=…` (`posts`, `departments`, `list`, `tree`, `constellation`)
mène à la vue unique : la page ne lit plus `view`. *Remplace l'ADR 0071 D4 ; amende l'ADR 0042 D10.*

**D2. Le tableau.** Une ligne par agent, rangée sous son département (« Sans département » en dernier), les agents triés par nom affiché
puis par id. Colonnes : l'agent (visage, nom lié à sa fiche, titre court ou « modèle · effort », bouton « Converser », ADR 0050), l'instance,
chaque board, le coût cumulé en dernier. Dans la colonne d'un lieu : le poste prioritaire de l'agent (le premier que les briques au-dessus
donnent), « Équipe » s'il n'est que recrue (ADR 0079), rien sinon ; le poste l'emporte sur « Équipe ». Les lieux, leur ordre et ce que
chacun tient viennent de `AgentListing.places` ; la page ne calcule rien d'autre que `agentRoster` (`utils/roster.ts`, pure).
`AgentListing.posts` (`PostBox`, `PostBoxHolder`) sort : la page de l'agent garde les parts, les poids et la garde.

**D3. Le lieu est un filtre, gardé dans l'adresse.** `?place=<scope>` restreint le tableau aux agents qui tiennent quelque chose dans ce lieu ;
il survit au rechargement et se partage. Pas de cookie ni de commande : les lieux changent avec les boards. Un lieu inconnu ne restreint rien.

**D4. Les signalements, hors du tableau.** « Sur aucun board » marque l'agent qui ne tient rien nulle part, et l'en-tête le compte. Deux agents
de même nom affichent chacun « Même nom que <id> ». Un fichier d'agent qui ne se lit pas est signalé en tête de page (fichier et erreur) ;
sans fichier illisible, pas d'avertissement. Les entrées du registre sans fichier ni poste ni recrue n'entrent pas dans la composition :
une section repliée dit leur nombre et leur coût, avec un lien vers chaque fiche.

**D5. Le titre court : `[persona] title`.** Une clé facultative du persona, une ligne de 60 caractères au plus, affichée sur la ligne de
l'agent et dans son rail (`AgentView.title`, vide si absente : rien n'est inventé). Elle n'entre ni dans l'empreinte d'une version ni dans ce
que la session apprend ; ce n'est pas la `function` refusée par l'ADR 0067 D4, qui était lue par le moteur. *Amende l'ADR 0042 D1 et l'ADR 0067 D1
(les clés du persona : `name`, `face`, `personality`, `title`).* Les titres des agents d'une instance sont un commit de l'instance.

*Amendé le 2026-11-23 (carte 124) : les clés de `[persona]` deviennent `name`, `face`, `personality`, `title`, `description`. `description` a le statut de `title` : hors kit, hors `prompt()`, hors empreinte. La console nomme « rôle » le titre court.*

*Amendé le 2026-12-12 (carte 492) : le tableau se trie par colonne (Agent, chaque lieu, Coût cumulé), à l'intérieur de chaque département ; les départements, leur ordre et leurs sous-totaux ne bougent pas. L'ordre de D2, nom affiché puis id, devient le tri par défaut, montré sur « Agent ». Le tri vit dans l'adresse avec le lieu (D3) : `?sort=<clé>&asc=1`, la clé étant `agent`, `cost` ou le scope d'un lieu. Rien ne s'écrit pour le défaut, et une clé inconnue y revient. Le premier clic trie en croissant, sauf le coût, qui commence en décroissant. Les ex æquo se départagent par nom affiché puis id. Dans la colonne d'un lieu, une cellule vide reste en dernier dans les deux sens.*

## Ce qui n'est pas décidé

L'activité en direct, le coût par période, le point d'attention dans la navigation : cartes suivantes. Au-delà de quatre ou cinq boards, le
tableau devient large ; le filtre n'y remédie qu'en partie.
