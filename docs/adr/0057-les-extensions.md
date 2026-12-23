# ADR 0057 — Les extensions : déclarées par l'instance, découvertes par point d'entrée, jamais nommées par le core

**Statut** : proposé (2026-11-13), carte 51 « Extensions Voix », tranches 1 (le modèle d'extension côté Python), 2 (une route de passerelle) et 3 (la console) ; carte 20 (la page Extensions). **Les décisions D1 à
D12 sont à confirmer par le Directeur** : le cadrage les donnait « à confirmer ». Les tranches suivantes (une route, une couche de la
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

**D10. Une extension apporte une couche de console par un troisième point d'entrée, groupe `debussy.console`.** Le nom est celui de
l'extension, la valeur son paquet (`debussy_<nom>`) : la couche est le dossier `console/` de ce paquet, une couche Nuxt ordinaire
(`nuxt.config.ts`, `app/`). Elle est trouvée sans importer le paquet (une extension en faute n'arrête pas le build) et ne compte que si
l'instance la déclare et ne l'éteint pas (`kernel.extension.console_layers`). `debussy start` en tire `Site.layers` et les passe par
l'environnement du build et du serveur de dev, `DEBUSSY_CONSOLE_LAYERS` (dossiers joints par `os.pathsep`) ; `nuxt.config.ts` en fait
son `extends`, sans en nommer aucune. Les sources de ces couches entrent dans `sources_key` (leurs fichiers, avec leur rang) : activer ou
éteindre une extension, ou changer sa couche, refait le build. Le dossier `console/` étant dans le paquet, la roue de l'extension
l'embarque comme n'importe quel fichier du paquet, sans `force-include` (vérifié : une roue hatch du paquet factice porte les cinq fichiers de sa couche) : installer une extension suffit.
La couche est construite même si le `wire` Python de l'extension échoue (le build ne le sait pas) : sa route répond 404 (D8) et la
couche doit alors ne rien dessiner. Prouvé par un prototype, puis par l'e2e (une extension factice, `core/console/e2e/probe/`).

**D11. Ce que le core offre à une couche, sans connaître aucune d'elles.** (a) *Sa CSS* : la couche la déclare dans son `nuxt.config.ts`
(`css`), jamais dans `app/assets/css/` ; stylelint la tient aux mêmes règles (aucune couleur écrite, les jetons `--sk-*` des palettes
seuls) par un motif, `../../extensions/*/debussy_*/console/**/*.css`. ESLint, lui, ne l'atteint pas hors de `core/console/` (il cherche
sa configuration depuis le dossier de chaque fichier) : l'extension s'en donne une, ou ses règles se tiennent à la revue ; ses `.vue`
sous `core/console/e2e/probe/` y sont tenus. (b) *Une commande clavier* : la couche la déclare dans son `app.config.ts`
(`extensionCommands`, des `CommandSpec` qui se fondent dans la liste du core) et son plugin lui donne un acte (`provideExtensionActs`) ;
`useKeymap`, au layout seul, la lie comme toute commande : elle se choisit par id dans `[shortcuts]`, paraît dans la palette (tant
qu'elle a un acte) et dans la page Raccourcis (toujours). Son id est préfixé du nom de l'extension (`<nom>.<verbe>`). (c) *Un point
de montage* : le plugin donne un composant (`provideOverlay`) que le layout dessine par-dessus la page, côté navigateur seulement. (d)
*L'accroche aux champs texte, par délégation d'événements* : `useActiveField` (un `focusin`/`focusout` sur le document, posés une fois,
quand une couche le demande ; aucune page ni aucun champ n'est touché, un champ à venir est couvert ; nul au changement de page) donne
le champ où l'on saisit, `writeField` y écrit comme la frappe (le setter natif de `value`, puis un événement `input`, ce que `v-model`
écoute : UTextarea, UInput et un champ natif suivent). Sont des champs : `<textarea>` et `<input>` de type text, search, tel, url,
modifiables ; les autres types (mot de passe, fichier, nombre, date…) ne le sont pas, et la marque `data-no-dictate`, sur le champ ou
ce qui le tient, en exclut un (posée sur l'identifiant de la porte et l'éditeur TOML du board ; le mot de passe et la clé le sont par
leur type). Une extension éteinte : aucune commande, aucun montage, aucun écouteur, rien de dessiné.

**D12. Le core ne nomme toujours aucune extension : la sonde d'e2e en est une fausse.** `core/console/e2e/probe/` est un paquet
`debussy_probe` avec ses points d'entrée (son `dist-info` à côté, qu'une variable `PYTHONPATH` « installe » pour l'e2e) et une couche
(un bouton près du champ actif, une commande) ; l'e2e la déclare et prouve le build, l'accroche sur UTextarea et UInput, la commande
dans la palette et la page Raccourcis. `test_the_core_names_no_extension_and_holds_none_of_their_code` reste vert : « probe » n'est pas
une extension du dossier `extensions/`. Le mot `data-no-dictate` nomme la dictée, pas une extension (à confirmer : une marque plus
générale, `data-no-attach`, ne dit pas ce que la carte veut).

**D13. La console montre l'état des extensions et en parle avec l'agent ; elle n'écrit jamais `debussy.toml` (carte 20).** La page
`/extensions` (près du lien Instance) liste les extensions déclarées avec leur état au démarrage (`GET /instance/extensions`, ce que
`Keeper.about().extensions` dit, D5) et la cause d'une faute. On n'y active, n'éteint, n'installe rien : « Discuter », par extension ou
en général, ouvre une session de l'instance (`POST /instance/extensions/sessions`, `Keeper.start_extensions`) à qui l'on dit l'état
des extensions et comment elles se déclarent ; c'est cette session, l'agent `instance-master` (sa pastille est sur la page), qui édite
`debussy.toml`. La page est générique : le core ne nomme aucune extension. Un changement n'a d'effet qu'au redémarrage : `extensions`
rejoint les champs de la définition qu'un redémarrage applique (`attention.FIELDS`), donc l'attention « La définition a changé » et le
bandeau « Redémarrage requis » de la page, avec le bouton de redémarrage de l'instance, confirmé. La configuration d'une extension
(qui peut porter un secret) n'est jamais montrée : une modification de sa seule configuration se dit « configuration modifiée ».

## Ce qui n'est pas décidé

L'accroche d'ESLint aux couches hors de `core/console/` ; une commande CLI
fournie par une extension ; un hôte de service d'extension ; l'installation ou le retrait d'un paquet d'extension depuis la console
(se dit à l'agent) ; l'état « à chaud » des extensions : la page dit celui du démarrage.

## Amendement du 2026-11-19 (carte 60) : Voix est retirée

L'extension Voix (ADR 0058, abandonné) est retirée de Debussy ; le modèle d'extension reste, pour VPN et Schedule. `ENGINES`, dans
`test_architecture.py`, est vide, et la sentinelle de `test_the_core_names_no_extension_and_holds_none_of_their_code` lit `vpn` et `schedule`.

Quatre choses ne sont plus prouvées par aucun test : une route d'extension servie de bout en bout, un job d'extension dans la file,
`/limits.extensions` lue par une couche de la console, la garde d'import sur du vrai code (il ne reste que `debussy_template`). La prochaine
extension qui aura du code reprendra ces preuves dans son ticket.

La marque de D11 et D12 s'appelle désormais `data-no-extension` (et `NO_EXTENSION` dans `fields.ts`) : elle dit qu'un champ ne prend rien
d'une extension, et non plus le nom de la dictée. Cela règle le « à confirmer » de D12.

## Amendement du 2026-11-22 (carte 104) : D11 (e), `onConsoleEvent`

Ce que le core offre à une couche gagne un cinquième point (voir l'ADR 0086, D5) : *(e) ce que la console lui dit*. Le plugin d'une
couche appelle `onConsoleEvent(listener)` (`app/composables/useConsoleEvents.ts`, dans le navigateur seulement) et reçoit un événement
d'un type fermé, `ConsoleEvent` : `command {id, via}`, dit par `useKeymap` (une touche ou la palette), et `compose {surface, outcome,
files}`, dit par `Composer` (envoyé, reformulation demandée ou acceptée). Un écouteur qui lève n'empêche ni la commande ni l'envoi ;
sans écouteur, rien ne se passe. Le core pose aussi deux marqueurs que la couche lit (`data-surface` sur le `Composer`, `name` de
`BaseFold` rendu en `data-test`). Une extension éteinte : aucun écouteur.

## Amendement du 2026-12-14 (carte 515) : la part offerte

D4 se resserre. Une extension reçoit toujours `Debussy`, mais elle n'en prend que la part que liste `core/domain/debussy/interface.json`. Cette part regroupe les noms qu'elle importe du core (`debussy.session.Tell`, `debussy_gateway.Who`) et les membres de `Debussy` jusqu'au verbe (`debussy.build.Debussy.cards.create`). Trois tests la tiennent : `test_an_extension_takes_of_the_core_only_its_part`, `test_every_name_the_core_offers_exists` et `test_the_offered_part_guard_bites`. Un nom entre dans la part par un commit qui dit pourquoi. Un nom qui en sort casse les extensions publiées : il demande un amendement de cet ADR. La garde ne voit pas un verbe appelé sur une classe importée, qui est offerte entière, ni un verbe appelé par un alias (l'alias d'un module, `import debussy.card as c`, compte le module pris). Les tests d'une extension restent libres.

## Amendement du 2026-12-23 : l'e2e lance plusieurs fichiers à la fois

`pnpm e2e` lançait un fichier à la fois : chaque instance construit la console pour ses propres couches (D10), dans le même dossier. Ce sont des couches différentes qui s'y gênent, pas des instances. Les fichiers d'e2e qui allument les
mêmes extensions tournent donc côte à côte, sur une seule construction, et ces groupes l'un après l'autre (`core/console/scripts/e2e.mjs`, qui lit les `[extensions.<nom>]` de chaque source). Ceux qui n'en allument aucune passent en
dernier : leur construction est déjà là, faite quand la couche cassée d'`extensions-build` a fait échouer la sienne. Deux démarrages d'un même checkout préparent la console l'un après l'autre (`stack.preparing`, un verrou sur son
dossier) : le second trouve la construction du premier.
