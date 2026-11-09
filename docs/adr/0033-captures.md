# ADR 0033 — Les captures : la grammaire d'un artefact de preuves d'écran

**Statut** : proposé (2026-11-09), en attente de la confirmation du Directeur. Vient de la carte 16 : « un artefact est versionné, défini
par une clef, une config et un statut (avant / après) […] chaque clef aura une explication sur ce qu'il faut attendre de la capture […]
c'est l'orchestrateur, avec le Directeur, qui dépose les preuves à déposer […] et commenter une des captures. On définit ici la grammaire
de l'artefact de type capture, pas ce qu'il doit faire », puis, devant la grammaire seule : « je pensais plus à ce que tu me montres les
écrans de consultation dans la console ». Amende l'ADR 0022 (une forme de plus) et l'ADR 0025 (un genre de ligne du core de plus, comme
`reply`).

## Le contexte

Un artefact de forme `file` est montré tel quel : une capture est une image dans une liste. Rien ne dit de quel écran elle est, dans
quelle configuration, si c'est l'avant ou l'après, ni ce qu'on doit y voir ; et personne ne dit à l'avance quelles preuves rapporter.
Un dépôt est une version (plusieurs `--file` d'un appel, #315). La console ne peut ni passer d'un écran à l'autre, ni apparier avant et
après, ni dire ce qui manque : ce sont des règles du domaine (ADR 0016), à calculer dans la brique.

## Les décisions

**D1. Une forme `captures`.** Un type d'artefact peut déclarer `form = "captures"` (avec `file` et `questionnaire`).

**D2. Un dépôt de captures : un manifeste et ses images, une version.** Un fichier TOML, le manifeste, et les images qu'il décrit, déposés
d'un seul appel. Le manifeste est le plan de preuves que l'orchestrateur écrit avec le Directeur : `[axes]` facultatif (un axe est un
mot, ses valeurs des mots : le core n'en connaît aucun), des `[[keys]]` (`id`, `label`, `expect`: ce qu'on doit voir sur la capture,
`configs`: les combinaisons attendues, chacune une valeur par axe, `axe=valeur,…`; sans axes, une config vide) et un `[[shots]]` par
image (`file`, `key`, `config`, `side`: `before` ou `after`, `ref`: le commit ou la branche dont elle est tirée, obligatoire : c'est elle
que la superposition affiche). Un manifeste sans `[[shots]]` pose le plan seul : tout manque, et cela se voit.

**D3. Lu et vérifié au dépôt, tout ou rien.** Une erreur est refusée avec sa place et son code (`PLAN`, `KEY`, `CONFIG`, `SIDE`, `REF`,
`SHOT`, `MANIFEST`, `IMAGE`) : une clé ou une config que le plan ne demande pas, un côté ou une ref mal formé, une image que le
manifeste ne décrit pas (ou qu'il décrit deux fois), un fichier qui n'est pas une image (reconnue à ses premiers octets : PNG, JPEG, GIF,
WebP), plusieurs manifestes. La config est gardée canonique (par nom d'axe). Chaque ligne du journal garde sa part : le manifeste son plan,
une image sa clé, sa config, son côté et sa ref.

**D4. La brique calcule l'appariement.** Chaque version d'un type de captures rend ses `proofs` : pour chaque clé du plan et chaque config
qu'il demande, la clé, son explication, la dernière capture `before` et la dernière `after` (une capture absente est `None` : ce qui
manque). La console ne fait que le dessiner.

**D5. Un commentaire porte sur une capture.** `debussy card comment --id N --artifact L "…"` (`POST /cards/{id}/comments`) écrit une ligne
du genre `comment`, signé, sur la capture entière (sa ligne), et le dit à l'orchestrateur, comme une réponse (ADR 0025, D3). `comment`
est un genre du core, qu'un type de carte ne peut pas déclarer ; il ne déplace rien. Ses commentaires sont dans la vue de la capture.

**D6. La console consulte.** La page d'un type de captures est une consultation : les clés du plan à un clic (flèches du clavier), les
configs de la clé, ce qu'il faut y attendre, les deux côtés côte à côte ou superposés (l'après sur l'avant, seul ou mélangé), chacun
sous un bandeau de sa couleur qui dit sa ref, un zoom par paliers, un commentaire sous chaque côté.

## Options écartées

- Une capture déposée seule avec ses métadonnées en options (`--key`, `--side`…) : un dépôt est une version, un appel par capture
  éclaterait la version ; le manifeste dit tout d'un coup, et se relit.
- Des métadonnées libres dans le fichier (EXIF, nom) : rien ne les vérifie.
- Des axes fixés dans le core (mobile/desktop, fr/en, dark/light) : ce sont les besoins d'un board.
- Que la console déduise l'appariement et les preuves manquantes : une règle du domaine (ADR 0016).
- Annoter une zone de l'image : le commentaire porte sur la capture entière ; une zone attend sa seconde utilisation.
