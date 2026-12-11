# ADR 0045 — Le prototype : une page jouée dans un cadre sans origine, dont le retour passe par le Directeur

**Statut** : proposé (2026-11-11), en attente de la confirmation du Directeur. Vient de la carte 51 « Prototypage » : « je n'ai pas encore
trop vu de possibilité pour prototyper à l'intérieur d'une carte, d'une intention ». Amende l'ADR 0021 (D3 : un artefact servi ne
s'exécute pas), l'ADR 0025 (une forme de plus, et un retour qui n'est pas la réponse d'un questionnaire) et l'ADR 0033 (une forme de plus,
comme les captures).

**Amendé** (carte 460) : D10 — le mode Zone fige le cadre sous un calque de la page, sans rien lui demander ; une zone tracée sur le
cadre est un commentaire du Directeur (ADR 0033 D5), pas un message du cadre.

## Le contexte

Prototyper, c'est montrer au Directeur une page qu'il essaie et d'où il renvoie un choix ou une note. Or un artefact de forme `file` n'est
montré que s'il est une image ou un texte ; tout autre fichier, `.html` et `.svg` compris, n'est qu'un lien vers son URL. Cette URL est
celle de la console (relayée par elle) : une page déposée par une session s'y exécutait **dans l'origine de la console, avec le cookie du
Directeur**. C'était une faille déjà là, indépendante du prototypage (tranche 1 de la carte). Il fallait ensuite un moyen de jouer une page
écrite par une session, donc non fiable, sans lui donner la porte du Directeur.

## Les décisions

**D1. Tout artefact est servi sans le droit d'exécuter un script.** La gateway répond à chaque artefact avec une
`Content-Security-Policy: sandbox; default-src 'none'` et `X-Content-Type-Options: nosniff`. Un `.html` ou un `.svg` ouvert seul
n'exécute rien. Amende 0021 D3.

**D2. Une forme `prototype`.** Un type d'artefact peut déclarer `form = "prototype"` (avec `file`, `questionnaire`, `link` et `captures`).
Un dépôt est **un seul fichier `.html`**, en UTF-8, de 200 Ko au plus (une page autonome : son script et son style dedans, ses images en
`data:`), vérifié au dépôt et refusé avec sa place (`PROTOTYPE`) ; rien n'est gardé s'il est refusé.

**D3. Un cadre sans origine.** La gateway sert un prototype avec `sandbox allow-scripts; default-src 'none'; script-src 'unsafe-inline';
style-src 'unsafe-inline'; img-src data:; connect-src 'none'`, et la console le joue dans un `<iframe sandbox="allow-scripts">`,
**jamais `allow-same-origin`** : le cadre n'a ni cookie, ni stockage, ni accès à la gateway ou à la page. Il est servi **sans requête
réseau** : ni `fetch`, ni ressource, ni script externes. La politique n'interdit pas au cadre de se naviguer lui-même (`location`,
`<meta refresh>`), sans conséquence : il ne tient que ses propres données. Elle ne doit pas se dire « sans accès réseau ». Le lien du cadre
reste sous lui, pour l'ouvrir seul : il y est servi avec le même en-tête.

**D4. Le cadre ne parle que par `postMessage`, la page n'entend qu'un cadre qu'elle a dessiné.** Le cadre n'envoie que des données, vers
`*` (l'origine du parent est inconnue d'un cadre sans origine). Un cadre sandboxé a l'origine `"null"`, comme tous les autres : elle ne
prouve rien. La page n'écoute donc que la fenêtre d'un cadre qu'elle a elle-même dessiné (`event.source`), lit le message strictement
(deux formes, `{type: "choice", artifact, question, option, note?}` et `{type: "note", text}`, sans champ en plus, tailles bornées) et
ignore tout autre.

**D5. Rien n'est écrit sans le clic du Directeur.** Le message d'un cadre n'écrit rien : il devient l'unique proposition que la page
montre, hors du cadre (« Le prototype propose : réponse « B » à « … » », ou la note), le dernier message remplaçant le précédent ; la
réponse ne part qu'au clic sur Envoyer. Pourquoi : un script écrit par une session ne signe pas au nom du Directeur ; sans ce geste, il
ferait écrire à la console, avec le cookie du Directeur, des lignes `reply` ou `prototype-answer` que seul le Directeur peut écrire, et
l'orchestrateur, auteur de la page, les lirait comme venant de lui. Le cadre ne sait pas si son message a été accepté.

**D6. Un choix répond à un questionnaire déposé avant, une note est une ligne `prototype-answer`.** Un choix est la réponse d'une question
d'un questionnaire (ADR 0025), validée par le core comme celle du Directeur (artefact, question, option) et dite à l'orchestrateur : aucun
verbe de plus. Une note libre, hors de toute question, est une ligne du journal de genre `prototype-answer`, que le type de la carte
déclare (`by = "director"`, ADR 0021). Le dernier retour compte. Le refus du core est montré au Directeur, dans l'onglet du prototype.

**D7. Un retour n'ouvre rien.** Une réponse ou une note ne déplace pas la carte et n'ouvre aucune condition : seule la décision ouvre
une étape (ADR 0021 D4). L'orchestrateur lit le retour comme un avis.

**D8. La forme se lit à la lecture, non au dépôt.** Le contrôle d'un dépôt (un `.html`, la taille) a lieu au dépôt ; le service d'un
fichier suit la forme du type **telle que le board la déclare aujourd'hui**. Si un board change la forme d'un type, ses anciens dépôts
(un `.svg`, un autre fichier) sont servis et dessinés selon la forme d'aujourd'hui, sans être revalidés. Sans conséquence : l'origine reste
opaque. Un type que le board ne déclare plus est servi comme un `file`, au plus strict.

**D9. Le cadre n'est pas lié à un questionnaire précis.** Tout cadre dessiné est entendu, et `artifact` y est libre : le prototype d'une
version repliée peut proposer une réponse à n'importe quelle question de n'importe quel questionnaire de la carte. Le core la valide, et
le Directeur la confirme : c'est le plafond accepté.

**D10. Le mode Zone fige le cadre, il ne le lit pas** *(carte 460)*. Sur la page d'un prototype, le mode Zone pose un calque de la
page sur le cadre. Le calque prend le pointeur, et le cadre est `inert` : rien de ce que le Directeur trace ne l'atteint, ni clic, ni
focus, ni proposition. La page dessine la zone en proportions de la boîte du cadre, qu'elle mesure elle-même. Elle ne demande rien au
cadre : pas de troisième message, ni défilement ni état lus, et `allow-same-origin` reste exclu (D3). La zone n'est pas un message
du cadre (D4) : c'est un commentaire du Directeur (ADR 0033 D5, amendement de la carte 460), qui ne s'écrit qu'à l'envoi, comme tout
retour (D5). Le cadre continue de jouer sous le calque ; ce qu'il enverrait pendant le mode suit D4-D5, comme avant. **Le cadre ne
quitte jamais le DOM** : l'en retirer pour le remettre le rechargerait et perdrait l'état que le Directeur avait préparé avant
d'appuyer sur `z`. Seul le calque paraît et disparaît.

## Options écartées

- **`allow-same-origin` sur le cadre**, ou une CSP plus lâche : le script lirait le cookie du Directeur et appellerait la gateway en son
  nom. C'est la seule régression grave possible : le test d'en-tête exact, `Prototype.test.ts` et l'e2e du cookie la tiennent.
- **Un prototype qui appelle la gateway** (`connect-src` ouvert) : il parlerait en tant que Directeur ; le retour passe par la page.
- **Des ressources de la gateway** (bibliothèques, images, styles) : tout est dedans ; à rouvrir à la seconde utilisation.
- **Que la console écrive dès le message du cadre** (écrite d'abord, retirable ensuite) : voir D5.
- **Un état `prototype` dans le core** : le board déclare l'étape où l'on prototype, comme toute étape ; le core n'en connaît que la forme.
- **Un contrôle par le focus** (« le cadre est l'élément actif ») : partiel, non prouvé ; ne remplace pas un geste.
- **Lier le cadre à un questionnaire par la grammaire** : à reprendre à la seconde utilisation.
- **Lire le défilement et l'état du cadre** par un troisième message (`view`) : il amenderait D4, et mérite sa carte, si le Directeur
  la veut. La note de la zone dit ce qui est ouvert ou défilé.
- **Une image du cadre**, à recadrer en vignette : la page ne lit pas un cadre sans origine (D3).

## Conséquences

- Les gardes : `test_an_artifact_is_never_served_with_the_right_to_run_a_script`, `test_a_prototype_runs_scripts_but_in_an_opaque_origin`,
  `Prototype.test.ts`, `useCardPrototypeInbox.test.ts`, `cardPrototypeMessage`, et l'e2e du cadre (ni cookie, ni stockage, ni gateway ;
  l'URL ouverte seule ne lit pas le cookie ; un cadre étranger et le message de la page elle-même sont ignorés ; rien n'est écrit avant
  Envoyer).
- L'identité reste « déclarée, jamais prouvée » (ADR 0018) : la porte est un obstacle, pas une preuve ; D5 ne la rend pas plus que cela.
- Les gardes du mode Zone (D10) : `PrototypeStage.test.ts` (le cadre `inert` et jamais remonté en mode Zone), et l'e2e du mode Zone sur
  un prototype (un clic dans le mode ne propose rien ; le compteur du cadre survit à l'entrée et à la sortie du mode).
- Les captures (ADR 0033) restent la forme des preuves non interactives.
