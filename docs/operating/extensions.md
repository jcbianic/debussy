# Les extensions — le contrat commun (v0)

Une **extension** est une capacité optionnelle d'une instance (`docs/GLOSSARY.md`). Chacune est une entrée de `core/etc/modules.json` ;
sa clé `contract` dit, de la même façon pour toutes, ce qu'on peut en faire. La règle pure est `core/src/guildery/domain/extension.py`
(`VERBS`, `HOWS`, `faults`, `state`), ses tests `core/tests/guildery/test_extension.py` épinglent aussi le vrai `modules.json`.

**État de la livraison : rien de vivant ne lit `contract` encore.** Ni la passerelle ni la console ne l'utilisent ; l'écran et le
service viennent dans les cartes suivantes de la série « Contrat des extensions ». Ce fichier fixe le vocabulaire avant elles.

## Les 6 verbes et les 4 façons
Chaque entrée porte les 6 verbes `install`, `uninstall`, `turn`, `configure`, `diagnose`, `status`. Un verbe vaut `null` (« sans objet »)
ou `"<façon>:<quoi>"`, la façon étant l'une de :

| façon | le quoi est | exemple |
|---|---|---|
| `flag` | un fichier-drapeau de `operating/` | `flag:REMOTE_HOLD` |
| `conf` | des clés de `guildery.conf` | `conf:REMOTE_DEVICES LAN_NET` |
| `command` | une commande de `bin/` | `command:bin/voice setup` |
| `file` | un fichier d'état que l'extension écrit | `file:runtime/remote.json` |

`faults(entrée)` liste ce que le contrat d'une entrée a de faux (absent, verbe manquant ou inconnu, façon inconnue, quoi vide) ; `[]` = sain.

## Les 3 extensions (telles que `modules.json` les déclare)
| id | install | uninstall | turn | configure | diagnose | status |
|---|---|---|---|---|---|---|
| `voix` | `command:bin/voice setup` | `command:bin/voice remove` | `flag:VOICE_OFF` | `null` | `command:bin/voice status` | `command:bin/voice status` |
| `vpn` | `command:bin/tls` | `null` | `flag:REMOTE_HOLD` | `conf:REMOTE_DEVICES LAN_NET` | `file:runtime/remote.json` | `file:runtime/remote.json` |
| `gestion-horaires` | `null` | `null` | `null` | `null` | `null` | `null` |

`vpn` s'installe par `bin/tls` et n'a pas de désinstallation (sans objet) ; `voix` n'a pas de `configure` dans ce contrat.

## Ce que le cœur ignore d'une extension (voix, 2026-11-07)
Le cœur (`core/src`, la passerelle `guildery_gateway`) ne nomme aucune extension (garde : `core/tests/test_architecture.py`). Ce qu'une extension apporte, elle le déclare :
- **ses routes** : `extensions/<nom>/src/guildery_<nom>/gateway.py` expose `register(ctx) -> Plugin(id, router, features(), view(), key, commands())`. `guildery_gateway/plugins.py` les découvre (dans l'ordre de `modules.json`), les importe tard et sous `try` : une extension **absente** (pas de `gateway.py`), **coupée** (son id, son `switch` ou son dossier dans `MODULES_OFF` : ni importée ni montée, ses routes répondent 404) ou **cassée** (import, `register` ou route déjà prise : l'erreur est la `fault` de sa ligne dans `GET /api/extensions`) ne fait jamais tomber la passerelle. Un drapeau (`VOICE_OFF`) n'est pas une coupure de conf : l'extension reste montée et répond « coupée » elle-même. `Ctx` remet au plugin l'état lu (`state_home`), l'arbre du code, les gardes d'écriture (`guard_write`, `read_body`, `respond`), le service de conversation, le journal, `Switches` et `refresh` ; un plugin n'importe jamais `guildery_gateway.app`. `app.py` monte les routeurs, `state.py` réunit les `features()`, `extensions.py` met `view()` sur la ligne sous la clé `key` (`voice` pour la voix : le fil ne change pas) et les `commands()` dans la liste. Le BFF de la console est un simple relais.
- **ses drapeaux et ses phrases** : l'entrée de `modules.json` dont `contract.turn` vaut `flag:<NOM>` fait un geste d'interrupteur nommé par son `switch`, sinon par `messages.name`, sinon par son id ; le drapeau est `operating/<NOM>` (rangé en données par `bin/lib/layers.py`, sans ligne dans `layers.json`). `messages` = `{name, off, already_on, already_off}` (phrases du drapeau et des gestes déjà faits ; neutres si absentes). Fonction pure `domain/switches.extension_flags`, lue par `service/switches.Switches` (`modules=` pour un test).
- **ses clés de conf** : une section délimitée de `instance/<id>/instance.conf` (`# ---- extension voice … # ---- end extension voice ----` : `VOICE_TTS`, `VOICE_TTS_DEVICE`) ; le `guildery.conf` du cœur n'en porte aucune, l'extension a ses valeurs par défaut.
- **ses études** : `extensions/<nom>/docs/` (`voice-study.md`, `voice-naturalness-study.md`).

## Les tests d'une extension
Les tests de l'extension `<nom>` vivent dans `extensions/<nom>/tests/` (avec `__init__.py`, sans quoi le dossier est ignoré) et sont lancés par `bin/test`, pas par un runner à part :
- **découverte** : `bin/lib/suite.py` découvre `core/tests` (niveau haut `core/`, noms `tests.…`) puis chaque `extensions/*/tests` (niveau haut : la racine de l'arbre, noms `extensions.<nom>.tests.test_x`). Un module d'extension et un module du cœur de même nom de fichier ne se heurtent donc pas ; `test-durations.json` les compte sous le nom pointé. Les fichiers `*.test.mjs` de ces dossiers sont lancés par `node --test`.
- **environnement** : l'unité d'une extension a pour PYTHONPATH la racine, `core/src` et chaque `extensions/*/src` (comme `pyrun` et la passerelle) ; elle importe `tests.support` du cœur (`tmp_home`, `ROOT`). Une unité du cœur ne voit pas les paquets des extensions.
- **`bin/test --fast`** : un fichier de `extensions/<nom>/` (hors `tests/`, ou un test lui-même) lance les tests de cette extension ; un fichier du cœur que l'extension exerce se déclare dans `core/tests/impact.json` (`map`: chemin → `extensions/<nom>/tests/test_x.py`). Un dossier d'extension sans tests retombe sur `map`/`none`, sinon la suite entière.
- **garde** : `core/tests/test_extension_tests.py` exige, pour chaque entrée de `modules.json` dont les `files` sont dans `extensions/<nom>/`, un `tests/` avec un `test_*.py` ou une exemption écrite avec sa raison (`EXEMPT`) ; une exemption qui a désormais des tests est une faute.
- **le lanceur** : `core/bin/lib/pyrun module:<paquet.module>` lance `<paquet.module>.main(argv, home=…)` ; `extensions/vpn/tls` en est l'exemple.

Le vpn est la première extension à avoir ses tests (`test_tls`, `test_demo`, `test_serve_demo`, `test_tls_launcher`, et le côté distant du juge d'accès : `test_access_remote`, `test_remote_audit`) ; `voix` a désormais les siens (`test_voice`, `test_voice_remove`), `discord` est exemptée (extension en cours de retrait). Le côté passerelle de la voix (`core/console2/gateway/tests/test_voice.py`) reste dans la suite pytest de la passerelle : il demande fastapi, que les unités unittest de `bin/test` n'ont pas.

## L'état unique et les deux niveaux « éteint »
`state(entrée, off=, flags=, installed=, diagnosis=)` rend `declared`, `installed`, `on`, `cut`, `health` à partir des faits qu'un appelant a lus :
- **non activée** : le `switch` de l'entrée est un mot de `MODULES_OFF` dans `guildery.conf` (`cut: "conf"`) ; seul `guildery.conf` la rallume ;
- **coupée** : le drapeau du verbe `turn` est posé (`cut: "flag"`) ; la console peut le lever. `REMOTE_HOLD` présent = le vpn est coupé ;
- la conf l'emporte sur le drapeau : « non activée » est dite avant « coupée » ;
- sans `installed` donné, une entrée est installée si elle a des `files` : une extension seulement déclarée (`gestion-horaires`, `files: []`) rend `installed: false` et `on: false`.

La clé `contract` est facultative : une entrée qui ne l'a pas est simplement « non déclarée » (`declared: false`), pas une erreur de l'état.

`diagnose` est un contrôle « ok ou liste de fautes » (`health` vaut `"ok"` ou la liste, `None` si pas lancé). Les sources déclarées de
`voix` (`bin/voice status`) et de `vpn` (`runtime/remote.json`) **ne sont pas encore des producteurs de cette forme** : un futur service
les traduira ; aucune n'est appelée aujourd'hui.
