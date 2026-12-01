# ADR 0112 — Remonter une demande au produit : un travail d'agent, sous liste blanche, relu au gate

**Statut** : proposé (2026-12-01), carte 291 de l'instance medicis, « demandes d'évolution du produit, médiées par l'instance ». Amende
l'ADR 0101 (la demande d'évolution) : son principe, « aucune issue GitHub n'est surveillée », reste vrai. Construit au ticket T1 de la
carte (le formulaire, l'Action et cet ADR, dans ce dépôt) ; le skill et le type de carte sont construits dans `debussy-templates`.

## Le problème

Un utilisateur d'une instance butera sur des manques du produit sans canal pour les remonter : la demande reste dans sa conversation, ou
arrive brute, sans dire ce qui a été essayé. Le Directeur de Debussy reçoit du bruit, ou rien. Le dépôt va devenir public : toute issue y
sera lisible de tous.

## Les décisions

**D1. Remonter une demande est un travail d'agent, pas du core.** Le steward de l'instance reconnaît qu'un besoin relève du produit (et
non de l'usage, de la version, de la config ou d'une extension), le reformule et en fait une carte du board self (ADR 0101, `Cards.request`).
Le core ne change pas, la console non plus (ADR 0104) : le savoir-faire est un skill de la bibliothèque `debussy-templates`, la trace est un
type de carte du board self (ADR 0063, ADR 0017 A12).

**D2. La garantie de confidentialité est le gate, pas la liste blanche.** Le texte qui sort est limité à : version de Debussy, besoin en
mots du glossaire, essais et codes de refus, contournement. Jamais de nom de projet, code, chemin, branche, nom d'instance, extrait de
conversation, personne ou URL. Le skill contrôle cette liste avant le dépôt, mais ce qui garantit que rien de privé ne sort est le gate
« Publier » (ADR 0108) : le Directeur de l'instance lit le texte exact, titre compris, et le texte publié est celui relu
(`gh issue create --body-file`).

**D3. L'authentification est le `gh` de l'utilisateur.** Aucun jeton n'est embarqué. Si `gh` échoue, la carte reste au gate et l'erreur est
rapportée telle quelle.

**D4. Le canal s'écrit en un seul endroit : le brief du type de carte de l'instance.** Il vaut `jcbianic/debussy` en production, un dépôt
de test ailleurs. Le pointeur est à sens unique : la carte connaît l'issue, l'issue ne connaît pas la carte. Le suivi après dépôt est
hors périmètre.

**D5. Deux contrats tiennent les deux dépôts ensemble.** Ils existent en double ; les changer, c'est changer les deux dépôts dans le même
sens, ce dépôt d'abord.
- (a) *Les intitulés.* Le brouillon reprend les titres `###` que GitHub rend pour le formulaire `demande-d-evolution.yml`, dans cet ordre :
  Version de Debussy, Besoin, Échelon retenu, Essayé aux échelons 3 et 4, Refus rencontrés, Contournement. Les intitulés sont fixes ; le
  contenu est dans la langue de l'utilisateur.
- (b) *La ligne de pied.* Le corps d'une issue déposée par le steward se termine par la ligne
  « Reformulée par le steward d'une instance Debussy, validée par son utilisateur. », fixe quelle que soit la langue. L'Action la lit.

**D6. Le formulaire** `.github/ISSUE_TEMPLATE/demande-d-evolution.yml` porte les labels `via-instance` (nouveau) et `needs-triage`. « Essayé
aux échelons 3 et 4 » est obligatoire : c'est le filtre contre le bruit. Il ne promet ni délai ni réponse ; le Directeur de Debussy trie à
la main.

**D7. Une Action repose les labels.** Une issue créée par `gh issue create` perd ses labels en silence quand son auteur n'a pas le droit
d'écriture, ce qui sera le cas de tout utilisateur d'un dépôt ouvert. `.github/workflows/via-instance.yml` s'exécute sur `issues: opened`
avec `permissions: issues: write` et sans action tierce. Si la dernière ligne non vide du corps est la ligne de pied (D5b), elle pose
`via-instance` et `needs-triage` ; sinon, elle ne fait rien. Quiconque recopie la ligne de pied obtient deux labels, sans autre
conséquence.

**D8. Le corps d'une issue ne s'interpole jamais dans un `run:`.** Sur un dépôt public, `${{ github.event.issue.body }}` dans un script
laisserait n'importe qui injecter du code. Le corps, comme tout champ de l'événement, passe par `env:` et se lit comme une variable
d'environnement.

## Ce qui ne change pas

Le core, la console et les templates du core. Le label `demande-instance`, qui porte d'anciennes issues closes, n'est pas réutilisé. Le
label `via-instance` doit exister sur `jcbianic/debussy` pour que l'Action et le formulaire le posent.
