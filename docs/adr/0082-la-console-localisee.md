# ADR 0082 — La console localisée : des catalogues par couche, la langue choisie par le lecteur

**Statut** : proposé (2026-11-19), carte 40 « Console localisée » de l'instance medicis. La demande du Directeur : « J'aurai besoin que
la console soit localisée, plutôt que les chaînes soient écrites en dur dans le code. » D3 amendé le 2026-12-23 (audit UX, point 94) : à la porte, la langue du navigateur. Amende la règle « One language per surface » de
l'`AGENTS.md`, qui fixait le texte de la console en français.

## Le contexte

Les textes de la console (1 000 à 1 200 chaînes, dans environ 250 fichiers) étaient écrits en dur, en français : pour la montrer dans une
autre langue il fallait réécrire chaque composant, et pour changer un libellé le chercher partout. Aucun mécanisme de langue ; des
pluriels faits à la main (`n > 1 ? "s" : ""`, faux en anglais) ; Nuxt UI, qui ne recevait pas la langue, affichait ses propres textes en
anglais dans une console française.

## Les décisions

**D1. Le périmètre (Q1).** Le texte que la console écrit, et les attentions de l'instance (carte 40, tranche 14). Restent dans leur langue
d'origine : les `why` des `DomainError` (français), le contenu de l'instance (boards, états, titres, briefs, noms d'agents), ce que les
agents écrivent, les journaux. Un écran en anglais mêle donc des textes des deux langues ; c'est accepté. La CLI reste en anglais, la
documentation (ADR, glossaire) aussi.

**D2. Deux langues, `fr` et `en`, `fr` par défaut (Q2).** Le français est la référence : chaque message `fr` est le texte d'avant, octet
pour octet. `utils/locale.ts` (pur) porte `LANGUAGES`, `DEFAULT_LANGUAGE` et `pluralRules`. Les langues qui s'écrivent de droite à
gauche et toute autre langue sont hors de la décision.

**D3. Le lecteur choisit sa langue (Q3), un cookie par instance (Q6).** L'ordre de résolution d'un navigateur est : le cookie
`debussy-lang-<id de l'instance>` (son choix dans « Apparence »), sinon `[instance] language` de `debussy.toml` (la langue de l'instance,
`instance init --language`, `fr` par défaut), sinon `fr`. C'est une fonction pure, `languageOf`. La langue du navigateur
(`Accept-Language`) n'est pas lue : le rendu reste déterministe. Le cookie porte l'id de l'instance parce qu'un cookie ne distingue pas
les ports ; à la différence de la palette et du style, partagés entre instances. *L'architecte avait recommandé la langue de l'instance
(puis un cookie unique) ; le Directeur a tranché pour le lecteur, et pour un cookie par instance.* La tranche du socle (T1) pose le
mécanisme sans choisir : tant que le plugin de langue n'existe pas, la console est en `fr`. Le plugin (`app/plugins/language.ts`) tourne
avant le rendu : il lit l'id et la langue de l'instance sur la route ouverte `GET /director` (l'id n'est pas un secret ; la passerelle les
relit à chaque demande dans l'instance tenue), garde la réponse dans un `useState` que le middleware de la porte relit au lieu de
redemander, puis lit le cookie. Une passerelle muette, ou un champ absent : `fr`. `language` s'applique sans redémarrage, comme `name`,
`version` et `icon` : mais c'est la passerelle en marche qui doit relire le fichier (`POST /instance/reload`, le bouton de la console) ;
la commande `debussy instance reload` relit dans son propre processus et ne change pas ce que la passerelle tient.

*Amendement (audit UX #1377, point 94, 2026-12-23) : à la porte, la langue du navigateur.* Devant la porte (`/login`, `/welcome` :
`atTheDoor`), le lecteur n'a encore rien choisi et ne peut rien choisir : sans cookie, la première des deux langues que son navigateur
demande (`Accept-Language`, lu au serveur ; `navigator.languages` dans le navigateur) passe avant celle de l'instance. Un navigateur qui
ne demande ni l'une ni l'autre y voit celle de l'instance. Passée la porte, l'ordre d'avant vaut sans changement : le cookie, sinon la
langue de l'instance ; la langue est donc décidée de nouveau quand une navigation franchit la porte. Le rendu reste déterministe : le
serveur décide de la première page et le navigateur l'hydrate sans relire. Ce que la porte accepte ou refuse n'en dépend pas.

**D4. `@nuxtjs/i18n` (Q5).** Le module (vue-i18n 11), avec `strategy: "no_prefix"` (aucune URL ne change), `detectBrowserLanguage: false`
(la langue est choisie par le plugin de la coquille, D3, pas par le module) et `experimental.typedOptionsAndMessages`. *L'architecte avait
recommandé un module maison sur `Intl` ; le Directeur a tranché pour la bibliothèque.* Nuxt UI suit la langue (`<UApp :locale>`, de
`@nuxt/ui/locale`) et `<html lang>` aussi (`useLocaleHead`). Une montée de Nuxt peut casser l'i18n : à surveiller à chaque mise à jour
du lockfile.

**D5. Pluriels.** vue-i18n applique par défaut la règle anglaise (« 0 attentes »). `i18n/i18n.config.ts` déclare `pluralRules.fr` d'après
`Intl.PluralRules("fr")` : 0 et 1 au singulier. Un message s'écrit `"{n} attente | {n} attentes"` et s'appelle `t("clé", { n }, n)`.

**D6. Un catalogue par couche, sous le préfixe de la couche.** Chaque couche porte `i18n/locales/{fr,en}.json` : la coquille
(`core/console/i18n/`), une brique (`layers/<b>/i18n/`), une extension (`extensions/<x>/debussy_<x>/console/i18n/`, apporté par `extends`,
sans que le cœur la nomme : ADR 0057) et la sonde des tests. Chaque clé commence par sa couche : `shell.` pour la coquille, `<brique>.`,
`<extension>.` (`voice.`), `probe.`. Nuxt fusionne les couches et une clé en double en écraserait une autre en silence : le préfixe
l'interdit. Une couche n'emploie que ses clés et celles de `shell.`. Un message ne contient pas de HTML : une phrase balisée passe par
`<i18n-t keypath>` et ses slots. `@`, `{`, `}`, `|` et `$` s'y écrivent `{'@'}`, etc.

**D7. `tk` et `label`.** `definePageMeta`, `app.config` et les tables d'énumérés ne peuvent pas appeler `t()`. `tk("clé")`
(`utils/i18n.ts`) marque une clé dans une donnée sans la traduire, et le typecheck refuse une clé absente du catalogue `fr`. `label(clé)`,
rendu par `useLabel()`, est le seul point de traduction d'une clé portée par une donnée : partout ailleurs, `t("littéral")`. Un util qui
écrit du texte reste pur : il reçoit le `Tongue` du lecteur (sa langue et `t`) en paramètre, sans langue par défaut : un appelant qui l'oublie ne type pas.

**D8. Les gardes.** Un texte en dur ne revient pas, et chaque garde nomme sa raison :
- `@intlify/vue-i18n/no-raw-text` refuse le texte d'un gabarit et des attributs qui en portent (`label`, `title`, `placeholder`,
  `aria-label`, `description`, `alt`…), dans tous les dossiers : la migration s'est faite un dossier à la fois, par une liste de
  dossiers exemptés (`I18N_PENDING`) que chaque tranche raccourcissait ; la dernière l'a supprimée, avec sa plomberie ;
- `valid-message-syntax` (un `@agent` non échappé), `no-dynamic-keys` (sauf dans `useLabel`) ;
- `debussy/layer-calls` refuse la clé d'une autre couche, comme son composable : la règle des couches, appliquée aux clés ;
- `lint/catalogues.test.mjs` (lancé par `pnpm test`) : le préfixe de la couche, les mêmes clés en `fr` et en `en`, chaque clé employée,
  chaque clé employée connue. Il remplace `no-missing-keys` et `no-unused-keys` du plugin ESLint, qui ne lisent ni `tk`, ni les `.ts`, ni
  les extensions (hors du dossier de la console) : on ne garde pas les deux. Il tient aussi le ton et les nombres (D10).

**D9. Les tests.** Le harnais `node --test` installe le vrai vue-i18n en `fr`, avec les catalogues de toutes les couches et les mêmes
`pluralRules` (`test/i18n.ts`) : `mount` et `mountComposable` le donnent à ce qu'ils montent (`$t`, `useI18n`, `<i18n-t>`), et une clé
absente fait échouer le test. Les tests unitaires et les sélecteurs e2e gardent leurs textes français ; `inLanguage("en", fn)` sert aux
rares cas anglais.

**D10. Le ton et les nombres (audit UX #1482, points 105 et 110).** En français, Debussy dit « vous » au Directeur, partout : la console,
les extensions, le `why` d'un refus. Seul un texte écrit pour un agent (le brouillon d'un message que le Directeur lui envoie) le tutoie, et
sa clé est dans `TO_AN_AGENT`. Un nombre s'accorde par le pluriel de vue-i18n (`{n} carte | {n} cartes`), jamais par « (s) » ; un message
en anglais ne garde aucun mot français. `wording` (`lint/catalogues.mjs`, tenu par `lint/catalogues.test.mjs`) refuse les trois, et un
pluriel anglais dont les deux formes sont inversées. Le ton d'un refus du domaine, aucune garde ne le tient : la revue.

## Les conséquences

- Aucune chaîne ne change en français ; les textes de Nuxt UI passent au français.
- La migration a été une pile de tranches (carte 40) : après chacune la console marchait, et le lecteur d'une console en anglais voyait
  les deux langues mêlées entre deux paliers. Elle est finie : plus de liste d'exemptions, plus de français par défaut dans les utils
  (`FRENCH`, `provideFrench` supprimés), et un e2e « console en anglais » parcourt les pages d'une instance nue avec des sentinelles de
  français par page. Un texte français ajouté à la console sans clé échoue au lint ou, dans un util, au typecheck.
- Toute carte qui touche la console touche ses textes : on migre une brique quand elle est calme.
- Les extensions changent d'API : les clés dans les métadonnées de page (ADR 0057, D11), en `tk`.
