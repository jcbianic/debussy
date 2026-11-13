# ADR 0057 — Les extensions : déclarées par l'instance, découvertes par point d'entrée, jamais nommées par le core

**Statut** : proposé (2026-11-13), carte 51 « Extensions Voix », tranches 1 (le modèle d'extension côté Python) et 2 (une route de passerelle). **Les décisions D1 à
D9 sont à confirmer par le Directeur** : le cadrage les donnait « à confirmer ». Les tranches suivantes (une route, une couche de la
console, une commande clavier, des contrats d'import étendus) amendent cet ADR au fil de leur écriture.

## Contexte

Le glossaire définit l'**extension** : une capacité optionnelle qu'une instance active ou non, qui nomme le core sans que le core la
nomme, et qui laisse Debussy entier une fois retirée. Le dépôt n'avait pas de moyen de la charger : le gabarit `extensions/template`
disait « rien dans le core ne charge encore une extension ». Une première extension (Voix, la dictée) a besoin de ce moyen avant de
s'écrire.

## Les décisions

**D1. Le core ne nomme aucune extension, et ne contient aucun de leur code.** Ni son nom, ni son paquet, ni son moteur (le mot
`whisper` n'y paraît pas), ni une dépendance sur elles : rien dans `core/` ne dit qu'une extension existe. Elle est trouvée, pas
enregistrée. `test_the_core_names_no_extension_and_holds_none_of_their_code` le tient : les extensions sont celles du dossier
`extensions/` et les intentions de son README ; le test refuse leur paquet (`debussy_<nom>`), leur table ou leur dossier
(`extensions.<nom>`, `extensions/<nom>`) et le nom d'un moteur partout dans `core/`. Le mot nu (« voice ») n'est pas refusé : c'est
aussi celui de la persona (`agentVoice`). Deux gardes le complètent : `core/` ne livre que ses trois paquets
(`test_the_core_ships_three_packages_and_no_extension_package`) et ne fournit aucune extension par ses propres points d'entrée.

**D2. L'instance déclare, dans `debussy.toml`, une table par extension : `[extensions.<nom>]`.** La présence de la table l'active ;
`enabled = false` l'éteint sans effacer sa configuration ; le reste de la table est **la configuration de l'extension**, que le noyau
garde telle quelle et que l'extension valide elle-même. Une extension installée mais non déclarée n'est pas chargée : c'est
l'instance qui choisit, pas l'environnement.

**D3. Le paquet d'une extension se déclare par un point d'entrée, groupe `debussy.extensions`.** Le nom du point d'entrée est celui
de l'extension ; sa valeur désigne une fonction `wire(debussy)` (`debussy_<nom>:wire`). Le standard des paquets Python, sans registre,
sans fichier à tenir dans le core ; une instance épingle ses extensions comme ses autres dépendances (ADR 0015).

**D4. Au démarrage, `build.py` charge les extensions déclarées après les briques, et leur donne `Debussy`.** `wire(debussy)` reçoit
toutes les briques par leur interface, **`debussy.settings`** (le runtime, l'instance et donc sa configuration, par
`kernel.extension.config`) et `debussy.extensions`. Elle est appelée une fois. Le chargement est le fait du noyau
(`kernel/extension.py`), qui ne connaît aucune brique : `Debussy` lui est passé comme un objet. Une extension s'exécute dans le
processus de Debussy avec les droits de l'instance : ADR 0018, pas une frontière de sécurité.

**D5. Une extension absente ou en faute n'arrête pas Debussy ; `debussy instance show` dit pourquoi.** Même précédent que les
raccourcis (ADR 0031, D5). Chaque extension déclarée a un état dans `Keeper.about().extensions` : `loaded`, `off`, `absent` (aucun
paquet n'expose son point d'entrée), `failed` (son import, sa fonction `wire`, ou la déclaration elle-même ne se lit pas ; la cause en
français). Une table `[extensions]` mal écrite n'est donc pas une erreur du fichier de l'instance, contrairement à `[ports]` : le
reste de la définition se lit. Le rapport est celui du démarrage ; un changement du fichier ou de l'environnement se voit au
redémarrage.

**D6. Où vit le code d'une extension : `extensions/<nom>/`, un paquet `debussy_<nom>`, ses tests dans `extensions/<nom>/tests`**
(que le `pytest` du core lance déjà). Un `pyproject.toml` propre à l'extension (son point d'entrée, ses dépendances) s'ajoute avec
la première extension qui en a une ; le gabarit en donne la forme. Une extension n'importe que le paquet d'une brique (ADR 0014, D1).

**D7. Les règles d'import du core atteignent les paquets d'extension par un motif, tenu par un test.** import-linter ne lit que des
paquets qu'il peut importer par leur nom, et le core n'en nomme aucune : ses contrats ne peuvent pas les lister (`root_packages` ne
connaît pas de motif). `test_an_extension_s_package_holds_the_import_rules_of_the_core` parcourt `extensions/*/debussy_*` et tient les
trois mêmes règles : le domaine de l'extension sans HTTP (`fastapi`, `starlette`, `uvicorn`, `httpx`, permis dans son seul module
`gateway`), aucun bord de la CLI (`debussy_cli`, `typer`, `click`, la passerelle d'une extension non plus), et des briques le seul
paquet (ADR 0014, D1). Le test se prouve sur des sources écrites exprès.

**D8. Une extension ajoute une route par un second point d'entrée, groupe `debussy.gateway`.** Le nom est celui de l'extension, la
valeur son module « bord » (`debussy_<nom>.gateway`), qui exporte `router(bricks)`, de la forme de celui d'une brique, et
éventuellement `LIMITS`, `{nom: nombre}`. `create_app` importe ces modules et inclut leurs routeurs derrière une garde : une route ne
répond que tant que son extension est `loaded` ; éteinte, absente ou en faute, elle n'a pas de route (404, comme tout chemin que rien
ne sert). La garde est nécessaire parce que `create_app` assemble l'application avant que Debussy soit construit (« importer
l'application n'ouvre aucun fichier ») : l'état des extensions n'est pas connu à ce moment. Contrepartie : le module d'une extension
installée mais non déclarée est importé, sans que sa route réponde. La porte du Directeur (ADR 0027) est un middleware de toute
l'application : la route d'une extension est derrière elle (401 sans session), comme celle d'une brique.

**D9. `GET /limits` sert aussi les limites des extensions chargées** : `extensions: {<nom>: {<limite>: nombre}}`, vide sans elles.
La console ne recopie aucun nombre ; une extension qui n'en déclare aucune n'y paraît pas.

## Ce qui n'est pas décidé

La couche de console, sa CSS, une commande clavier et l'accroche aux champs (tranche 3) ; une commande CLI
fournie par une extension ; un hôte de service d'extension ; la remontée de l'état des extensions dans la console (l'instance
l'affichera quand une tranche en aura besoin).
