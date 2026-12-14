# ADR 0086 — L'usage de la console : une extension qui le trace, un crochet du core qui le dit

**Statut** : proposé (2026-11-22), carte 104 « Self Analytics », tranche T1 (l'intention, l'ADR, le crochet et les deux marqueurs). La
demande du Directeur : savoir où il clique, ce qu'il fait défiler et consulte, où il écrit, et le temps que lui coûte chaque endroit,
pour améliorer la console. Amende l'ADR 0057 (D11, point e). **Les décisions D1 à D9 sont à confirmer par le Directeur.**

## Le contexte

On améliore la console sans savoir comment le Directeur s'en sert, et les agents qui la reprennent n'ont que le code. Mesurer l'usage
est une capacité que l'instance peut ne pas vouloir : c'est une extension (ADR 0057), éteinte par défaut. Mais ce qu'elle mesure décrit
un comportement détaillé, et parfois ce que le Directeur a choisi de ne pas envoyer. D'où une garantie, des mots fermés et des bornes
écrites avant la première ligne de code.

Le core ne nomme aucune extension (ADR 0057 D1) : il ne pose que ce qu'une extension ne peut pas faire seule. Ce que fait l'extension
(sa collecte, son stockage, sa page) est dans son dossier, `extensions/usage/`, et dans les tickets suivants de la carte.

## Les décisions

**D1. L'intention, et la garantie.** L'extension `usage` trace sur la machine, et tout y reste ; le Directeur lit le digest, l'efface, et peut le
confier à un agent par une carte, toujours après un aperçu et sur son acte. **Rien ne sort de la machine sans son acte** : ni routine, ni
analyse automatique, ni agrégation entre instances. L'agent lit exactement le résumé vu en aperçu, dans une session de modèle, comme tout agent ;
la trace elle-même reste sur la machine. Le board de destination est le board produit de Debussy, configuré une fois ; sans
lui, « Analyser » est refusé et la page le dit avant le clic. Éteinte, elle ne laisse aucun code dans la console, aucun écouteur, une
route qui répond 404 et aucun fichier. Son intention est `extensions/usage/README.md`.

**D2. Ce qui est tracé, et ce qui ne l'est jamais.**

| Geste | Tracé | Jamais |
|---|---|---|
| Clic | le nom de route, le `data-test` **littéral** le plus proche (sinon `null`), le rôle | l'aria-label, le texte affiché, les coordonnées, un `data-test` dynamique (il peut contenir un id) |
| Visite | un événement à la sortie : la profondeur maximale en déciles, le temps actif (onglet visible et un geste dans les 60 s), le temps de vue de chaque bloc (visible à 50 % pendant 1 s ou plus) | le défilement pas à pas, le replay, le contenu affiché |
| Rédaction | la surface (l'une des 21 de `reword.ts`), le délai avant la première frappe, le temps de saisie actif, l'issue (envoyée, abandonnée, reformulation demandée ou acceptée), le nombre de fichiers joints | **le texte, sa longueur**, le rythme de frappe, les corrections, le presse-papier |
| Commande | son id et sa source (touche ou palette) | les frappes qui ne sont pas des commandes |
| Contexte | la classe de largeur, le rail plié ou non, la langue | les paramètres de route, les valeurs de query, l'empreinte du navigateur |

La longueur est exclue : pour un message envoyé, le texte est déjà dans le registre à la même seconde ; pour un brouillon abandonné, elle
serait la seule trace de ce que le Directeur a choisi de ne pas envoyer. Le digest ne contient que des mots du code : aucun id, aucun
numéro de carte, aucun texte.

**D3. Le stockage.** `<runtime>/usage/AAAA-MM-JJ.jsonl`, en ajout seul, un événement par ligne, gardés `days = 30` jours par défaut. Un
événement n'a pas d'horodatage : le jour UTC est le nom du fichier. Jamais dans le dépôt de l'instance, qui est poussé.

**D4. La liste fermée des mots, extraite par Python des sources.** Le digest est calculé en Python, et « jamais cliqué » a besoin de la
liste : c'est donc le Python de l'extension qui lit les sources dont la console est construite (`app/`, `layers/` et les couches des
extensions allumées), une fois par processus, à la première écriture. Le plugin transmet le `data-test` le plus proche tel quel ; Python met
`el: null` à tout mot absent de la liste avant d'écrire. Une seule règle, un seul endroit. Ce que le core y ajoute, en T2 : une fonction
du noyau qui dit où sont les sources. Les commandes « aller à » dont l'id se déduit du chemin (`goId`) fuiraient un id (le board
`k3x9ab` donne `go.boards.k3x9ab`) : le plugin résout le chemin par le routeur, garde `go.<nom de route>` (`go.boards-id`) quand la
route a un paramètre, et l'id tel quel sinon.

**D5. Amendement de l'ADR 0057 D11 : (e) `onConsoleEvent`.** Un seul crochet pour tout ce que la console dit à une couche, avec un type
fermé, `ConsoleEvent` (`app/composables/useConsoleEvents.ts`) :

    { type: "command"; id: string; via: "key" | "palette" }
    { type: "compose"; surface: ComposerSurface; outcome: "sent" | "reword-asked" | "reword-accepted"; files: number }

`onConsoleEvent(listener)` sert au plugin d'une couche, dans le navigateur seulement ; `emitConsoleEvent(e)` à `useKeymap` et à
`Composer`. Chaque écouteur est appelé dans un `try/catch` : la faute d'une extension n'empêche ni la commande ni l'envoi. Sans
écouteur, rien ne se passe : le core ne mesure rien lui-même. `useKeymap` dit `command` avant d'exécuter (`announced`, `utils/keys.ts`) :
`via: "key"` pour un raccourci, `via: "palette"` pour la palette (`run(id)`, que le layout lui donne). `Composer` ne dit que ce qu'il
sait exactement : `sent` quand il émet `submit` (un seul chemin, `send()`, pour le formulaire et les touches, qui n'émet rien quand le
champ est figé ou vide), `reword-asked` et `reword-accepted` ; `files` est le nombre de fichiers en attente, et jamais un texte.

L'issue d'une rédaction n'est pas dite par le core au-delà de cela : la couche déduit le reste en ne lisant que « vide ou non » (une
rédaction est envoyée quand le `<form>` qui tient le champ est soumis, ou quand sa page a vidé le champ sans frappe ; abandonnée
quand une frappe le vide ou que la page est quittée avec le champ non vide). Limite connue : une page qui vide le champ à l'annulation
compte comme un envoi.

**D6. Les deux marqueurs.** Le `Composer` porte `data-surface="<surface>"` sur sa racine : le mot de l'endroit où l'on écrit, déjà
fermé par `COMPOSER_SURFACES`. `BaseFold` prend une prop `name: string` **requise**, rendue en `data-test` de sa `<section>` : seuls 5
des 50 `BaseFold` portaient un `data-test`, et la couche a besoin d'un nom pour chaque bloc. `nuxt typecheck` refuse un `BaseFold` sans
`name`. Le nom s'écrit `<couche>-<lieu>-<quoi>` (`card-rail-cost`), jamais une valeur déjà prise par un autre `data-test`, et il est un
**littéral** : une règle ESLint (`foldSyntax`, `vue/no-restricted-syntax`) refuse `:name`, car Python doit pouvoir l'extraire des
sources.

**D7. L'engagement.** Un `data-test` littéral et le `name` d'un pli sont désormais lus en production : les renommer coupe une série
de mesures. La revue le tient ; aucune garde ne le peut (ADR 0018 : déclaré, jamais prouvé). Un `data-test` dynamique (`:data-test`)
n'est jamais lu.

**D8. Les bornes** (en T2, côté extension ; elles sont écrites ici pour ne pas dériver). Un lot est limité par `LIMITS` à 200
événements et 64 Ko ; les types et les clés sont fermés (une clé inconnue : 422) ; les formats (`[a-z][a-z0-9-]{0,63}`) et les durées
(0 à 86 400 000 ms) sont bornés ; la journée est plafonnée à 20 000 événements, au-delà desquels un seul événement `capped`, écrit par
Python seul, est gardé. La couche ne pose rien si `GET /limits` ne donne pas `extensions.usage` (un `wire` en faute, D10 de l'ADR 0057) ;
cela prouve aussi qu'une couche lit `/limits.extensions`, ce que l'amendement du 2026-11-19 de l'ADR 0057 demande à la prochaine
extension qui aura du code.

**D9. Ce qui est dehors.** Le replay, la carte de chaleur à la souris, les enregistrements d'écran ; toute lecture du digest par un agent
de sa propre initiative ; toute commande CLI de l'extension ; l'analyse automatique ou périodique ; l'agrégation de plusieurs instances.
« Analyser » rend au serveur l'aperçu exact, octet pour octet, et le serveur le joint tel quel au brief de la carte, borné par
`check_files` (ADR 0080) : il ne le recalcule pas. La page de l'extension s'atteint par sa commande `usage.open` (palette, `g u`, libre),
sans entrée dans la barre latérale : ce serait un crochet de plus dans le core.

**D10. La page se lit d'un coup d'oeil (amendement du 2026-11-22).** Le digest sert deux rendus du même résumé : `markdown`, le texte que l'agent lit,
et `figures`, les mêmes agrégats en vues (`UsageFigures`, dont `by_day`, un jour UTC par ligne, et le pourcentage d'abandon calculé par le serveur)
pour que la page les dessine (tuiles, barres, jauge de défilement) sans bibliothèque. Rien de nouveau n'est mesuré ni gardé : le texte gagne la
section « Par jour », la page ne dessine rien que le texte ne dise, et la console ne trie, ne groupe ni ne calcule aucune part. Le texte brut
reste sous la page, replié, et c'est lui, octet pour octet, que l'aperçu montre en texte brut puis que la carte reçoit.

**D11. La mesure dit vrai (amendement du 2026-12-14).** Le premier digest d'une semaine d'usage réel a montré six chiffres que la
mesure fabriquait. On les corrige sans rien tracer de plus que D2 :

- **Les blocs d'une visite sont ceux de sa page.** Au changement de route, la page quittée est encore dans le DOM : ses plis étaient
  reportés à 0 ms sur la visite suivante et le digest les disait « jamais vus » sur une page qui ne les a pas. Un pli reporté qui
  quitte le DOM sans avoir été vu est oublié (`forget`), sauf si la nouvelle page en a un du même nom.
- **Un pli lu dans le popover du rail est vu.** Rail replié, le corps d'un pli est déplacé dans le popover et sa section reste cachée :
  aucune intersection ne le disait. `BaseFold` porte `data-peeked` tant qu'il y est montré, et la couche le compte vu, onglet visible.
- **Le rail dit qui l'a replié.** `rail` gagne `squeezed` : la page l'a replié pour sa place (`needs`) ou son focus, ce que `AppPage`
  dit par `data-squeezed` ; `folded` ne veut plus dire que le choix du Directeur.
- **Un clic garde le plus proche de ses noms littéraux.** Le plugin envoie le `data-test` le plus proche et, dans `up`, ceux d'au plus
  quatre ancêtres ; Python garde le premier que la liste fermée tient (D4), n'écrit jamais `up`, et met `el: null` si aucun. Un nom
  dynamique (`nav-<id>`) cède ainsi au littéral qui l'entoure ; il n'est toujours ni lu ni écrit (D7).
- **L'envoi d'un questionnaire est dit.** Ses champs sont des `Composer` en mode formulaire, sans `<form>`, et le bouton « Envoyer »
  envoie ce qu'ils tiennent : `QuestionSteps` dit `compose`/`sent` sous `answers` (amendement de D5 : le `Composer` n'est plus le seul
  à le dire). La couche ferme alors comme envoyées les rédactions de cette surface dont la page a retiré le champ (les étapes
  précédentes), au lieu de les compter abandonnées à la fin de la page.
- **Le temps actif commence à l'arrivée, la fenêtre compte des jours.** Le geste qui quitte une page ouvre le compte de la suivante :
  le temps entre l'arrivée et le premier geste est celui de la page atteinte (D2 : « un geste dans les 60 s »). Le digest de `n` jours
  lit aujourd'hui et les `n - 1` jours d'avant, et non plus les `n` derniers fichiers, qui pouvaient couvrir dix jours pour un titre
  de sept.

Ce qui reste connu et accepté : un `sent` dit par le `Composer` précède la réponse du serveur ; un clic sans aucun `data-test` littéral
au-dessus de lui (le bouton d'envoi d'un `BaseFormDialog`, téléporté) reste sans nom.

## Ce qui ne change pas

`test_the_core_names_no_extension_and_holds_none_of_their_code` reste vert : `usage` est désormais le nom d'une extension (son dossier
existe), le core ne le dit nulle part. L'extension n'a pas encore de paquet : la garde d'import de l'ADR 0057 D7 n'a rien à tenir.

## Ce qui n'est pas décidé

Le seuil du plafond quotidien et les durées gardées se règlent à l'usage ; ils se changent dans l'extension, sans toucher au core.
