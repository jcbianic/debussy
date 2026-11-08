# L2 — Priorities

Owner: the Director (ratifies). The Guildery drafts the traces.
Upstream: L1 = `inklyne/.debussy/strategy/` (vision, problem-space, personas A1–A4).
Backlog: GitHub Issues on `jcbianic/inklyne`. Each priority below maps onto issues
that carry its id in their `trace.priority`.

2026-10-07 (Director) : north_star `activation-2nd-session` → `weekly-active-writers` ; définition `instance/guildery/departments/data/kpi-framework-v2.md`

## Release v1.3.10 — set by the Director 2026-09-24

### P-2026-W39-01 — "Continue Writing" only ever resumes the writer's own work
On the home dashboard, the **"Reprendre le projet" / "Continue Writing"** card
must only ever point to a project the user **owns and writes**. It must never
point to a read-only claimed reference/demo project, even when that project is
the most recently touched one in their list.
- Scope (Director, 2026-09-24): exclude projects the writer doesn't **own**. Owned
  reference texts are not excluded.
- trace: mission `habit-formation` · persona `[A1, A2]` · north_star
  `weekly-active-writers` (the resume card brings a writer back to write this week).
  Strategy: confirmed 2026-09-24.

### P-2026-W39-02 — Stop Prima Lectio annotations from drowning the manuscript
AI annotations currently bury the manuscript. Back away from "Prima Lectio
annotates everything":
- only the annotations of the **current reading** are visible (Director: the
  latest completed reading's items);
- only annotations tied to an **action item** (worklist) appear in the margins,
  plus the writer's own pins from the current reading;
- **entity annotations are not margin annotations** and don't count as such.
  They get a separate pane for exploration.
- First, understand **what is bloating the annotations today**, then reduce
  annotations on manuscripts **drastically**. Existing prose-mention rows are
  hidden, not purged.
- trace: mission `habit-formation` · persona `[A2, A4]` (A4 is AI-wary: an
  over-annotated manuscript is exactly what drives it away) · north_star
  `weekly-active-writers`. Strategy: confirmed 2026-09-24.

### P-2026-W39-03 — Move the public Writing Journey page forward
Move forward on the **public page that shows the hours put into making a text**
(the Writing Journey / authenticity track). Existing work: PR #1875 (plans only).
- **On hold (2026-09-24):** the #1875 plan is being challenged. #1877 (pasted-word
  undercount) goes ahead in v1.3.10 as the truthfulness prerequisite.
- Already decided for when it resumes: a new token after withdraw, a link-only page
  (`robots: false`), and "Check this text" as a follow-up.
- trace: mission `habit-formation` · persona `[A4, A3]` · north_star
  `weekly-active-writers`. Strategy: trust & authenticity, the proof-of-human
  counterpart to the coach's "never writes for you" guarantee. Confirmed 2026-09-24.

## Release v1.3.12 (asked for v1.3.11, built in milestone 1.3.12) — set by the Director 2026-09-28

### P-2026-W40-01 — Mobile audit: horizontal scroll, Prima Lectio readability, rung-choice modal
Three mobile UX complaints, given together as one direction (Director,
2026-09-28) — shape into separate issues as warranted:
1. Some screens still scroll horizontally on mobile — at least the project
   screen and/or the story screen. Audit which, and why.
2. Prima Lectio isn't readable on mobile — needs a way to expand its
   components.
3. The rung-choice screen/modal doesn't display well on mobile — audit it.
- trace: mission `habit-formation` (mobile is where a habit session actually
  happens for a writer on the move). persona / north_star: not set by the
  Director at this level — the shaper claims them per issue only where that
  issue's own change reaches that persona (see `core/prompts/shaper.md`).
  Strategy: direction given 2026-09-28 (chat), not a SHAPE-meeting trace.

### Cadrage 1.3.12 — Director, scope validated 2026-10-03 (11 issues + #2035 via grill q17 B)
Patch « mobile + Reprendre » : correctifs seulement, plus un outil de recette invisible en prod.
Ordre des priorités :
1. **Mobile** (P-2026-W40-01) : #1953 Prima Lectio lisible sur téléphone d'abord (c'est la
   promesse du hero, sur le chemin du visiteur payant : doit sortir avant la première dépense),
   puis #1952 (défilement horizontal), #1954 (modale des échelons), #1955 (descriptions en double).
2. **« Reprendre » suit la dernière écriture** : #1982 (PR #1983, le pointeur `lastNodeId` ne bouge
   plus qu'à l'écriture), puis #2004 (la carte de la page projet suit ce même pointeur : une seule
   source pour les deux surfaces). Note de release : le pointeur actuel reste jusqu'à la prochaine
   écriture. trace : `habit-formation` · north_star `weekly-active-writers`.
3. **CI verte** : #1961, #1963 (aucun changement visible).
4. **Outil de recette** #2010 : overlay des stacks de preview, **jamais visible en prod** (double
   verrou : branche renseignée et environnement ≠ `production` ; build de prod vérifié avant merge ;
   capture de la prod après déploiement). `kind: enabler`.
- Recette des composants partagés (modales de #1954/PR #1958, switcher de #1952/PR #1957) : par
  captures, mobile et desktop, l'écran corrigé et 2–3 autres usages.
- Hors release : toute feature ; ce qui ne rentre pas va dans une autre release.

## Standing rule — work while no priority is open (Director, 2026-09-27)
While there is budget, the Guildery keeps work in flight. When the Director has
set no product priority for the next release yet, **bugs, then refactors** are
the default candidates (open `type:bug`, then `type:refactor` / `tech-debt`
issues), each one PR under the L5 size caps, built onto the next release branch.
The governor also asks the Director for his priorities and suggests some; it
doesn't wait idle for the answer.
- trace for such issues: mission `habit-formation` · `kind: bugfix` (a bug
  writers hit) or `kind: enabler` (engineering gain), with a one-line `why:`.

## Standing rule — debt-neutral releases (Director 2026-10-08, ask 290ec1f7b8 A, P3)
Every scope Product proposes from now on closes at least as many debt issues as the release's
review opens, the oldest ones in the zones the release touches first; Product picks them with
Tech at the cadrage. The release review's debt dimension gives the balance; a deficit is a
`should` finding. Full text: L5 « Norms from the debt audit » 3.

## Pacing for this release
The weekly quota resets Thursday 21:00. Each 24h may use about 1/7 of it
(enforced by `bin/usage`, see `docs/operating/runtime.md`).

## Release v1.3.11 — direction set by the Director 2026-10-02
Patch « fiabilité » : correctifs seulement, pas de grosse feature. Outillage des captures d'écran
sans serveur (#1942, #1552) en tête. #1069, #1977 et #1336 vont dans 1.4.0 (grill q20 A, q21 : « c'est
reporter à 1.4.0 »; les issues sont grillées dans leur release); #1369 sort vers une mineure (destination à trancher); #1405 (drill de restauration) = piste devops hors release.

## Release branches open at once — Director 2026-10-02 (ask a0ea554952, A)
Up to three release branches may be open in parallel: 1.3.11, 1.3.12 and 1.4.0. Each still needs its
own cadrage and grill before anything is built on it; parallel branches do not lift that gate.

## Release v1.5.2 — patch « refactors sans changement visible », cadrage validé 2026-10-28 12:25Z, grill 2026-10-28
Périmètre validé (Director, console 12:25Z, `covers: 3016,3017,3018,3019`) : #3016 (module d'accès unique), #3017 (langue
d'un écrivain lue à un seul endroit), #3018 (point d'entrée unique des e-mails), #3019 (pas d'écriture de nœud sans sa copie
d'avant), plus #2992 (statut des exercices) déjà intégrée. Branche `release/1.5.2`, jalon 1.5.2. Pas de priorité nommée :
règle « bugs puis refactors » et règle des releases neutres en dette ; trace `kind: enabler`.
Entrées du Director (2026-10-29 12:29Z, trois issues ouvertes par lui, « trouvées par la revue de 1.5.1 ») : #3039 (essai :
`/billing/status` relu au plus une fois par minute avant l'essai, un contournement forgé du paywall doux ne le démarre plus,
durée tirée de la config ; trace `kind: bugfix`, mission habit-formation ; couvre le critère 1 de #3008, `Refs #3008`) ;
#3040 (rattrapage des comptes d'avant 1.5.1 face aux CGV/CGU « essai au premier projet ») : décision du Director du 29/10,
on rattrape ces comptes après la release, pas de clause transitoire dans 1.5.1 ; trace de l'option A, persona `[A1]`,
north_star `weekly-active-writers` (B seule : `kind: bugfix`, ni persona ni north_star) ; #3041 (onze suites mineures de la
revue) : trace commune mission habit-formation, ni persona ni north_star (`kind: bugfix`, `enabler` pour les parts B, C, F).
Rien ne se construit sur ces trois avant la fusion de #3034 (1.5.1) dans main et la resynchro de `release/1.5.2`.
Ouvert au grill (2026-10-29) : #3040, q14 manière (données, clause, mixte), q15 coupure, q16 essais finis, q17 la phrase
« effacé à 30 jours » ; #3041, q18 découpe et place des parts, q19 sujet du journal d'envoi, q20 commande de restauration au
drill #1405. Proposé dans q12 : si #3008 entre, son critère 2 prend sa branche « la PR dit pourquoi » (les CGV de 1.5.1,
q5 A, disent que l'ouverture du paiement démarre l'essai), contrats inchangés.

## Release v1.5.1 — patch « confidentialité, fuites et infra urgents », cadrage validé 2026-10-26 19:13Z, grill 2026-10-26
Périmètre validé (Director, console 19:13Z) : #2403 #2442 #2598 #2653 #2878 #2879 #2884 #2948, plus les PR en vol sur
release/1.5.1 : #2936 (refonte des mails) et #2930 (essai au premier projet). Branche `release/1.5.1`, jalon 1.5.1.
Grill q1 B (Director 2026-10-26 20:22Z, contre la reco A de Product) : l'essai de 7 jours qui démarre au premier projet
(#2930, brouillon de docs, chemin protégé facturation) se construit dans 1.5.1, en trois PR empilées (écriture, écran,
lecture), chacune relue par Security. Écart assumé par le Director : une feature de facturation sous un numéro de patch, en
plus de la fiche admin et des mails ; ne part plus en « Première semaine » (1.7.0). Ses suites se tranchent au même grill :
contrats CGV/CGU (q5), moment de l'événement de conversion Reddit pendant la campagne (q12), ordre d'entrée dans main face
à 1.6.0 (q9), élargissement de la campagne (q20). Le prompt du coach (#2829) garde son chemin vers main, hors jalon. La
première lecture gratuite (#2922) le gardait aussi au 2026-10-26 ; le 2026-10-27 17:33Z le Director l'a reciblée sur
release/1.6.0 avec ses huit tranches (jalon 1.6.0 posé par le balayage) : § v1.6.0. Grill q2 B (Director 20:22Z, reco Tech et Security) : #2403 garde le message d'une
erreur seulement pour les erreurs propres à l'application ; la politique (#2884) dit « aucun texte d'écrivain dans les
messages d'erreur », pas « aucun contenu » en absolu. trace : `kind: bugfix` pour les correctifs ; l'essai, persona `[A1]`,
north_star `weekly-active-writers` (activation : les jours d'essai ne s'usent plus avant le premier projet).
Grill, suite (Director 2026-10-26 20:23–20:28Z) : q3 A, sept tâches planifiées dans un fil à part, garde et test, les deux
tâches Prima Lectio en suivi hors jalon (#2598). q4 C, #2936 telle quelle, dérogation de taille pour tout (contre la reco A
de Tech : une relecture de 50 fichiers, gabarits de relance livrés sans envoi). q5 A, CGV, CGU et page légale (FR, EN)
disent que l'essai démarre au premier projet, phrase de Marketing relue par Security, livrée avec le code ; démarrage
silencieux ; landing, tarifs et pubs ne bougent pas. q6 A, le lien de chaque porte (import, page blanche) est construit dans
1.5.1, petite PR d'interface, la bienvenue l'attend ; garantie du mail « lit et critique ». q7 A, le digest du lundi rappelle
une relecture de cercle due tant que le tour est ouvert. q8 autrement (« on ne mentionne rien ») : les notes ne parlent pas
des fuites corrigées. q9 A, 1.5.1 entre dans main avant 1.6.0, #2879 sort du jalon. q10 A, politique : 30 jours chez
Anthropic, DPA et clauses types (#2884), #2681 fermée sans révocation. q11 A, règle du bucket posée tout de suite par le
Director (#2653), issue close sur ses sorties. q12 autrement (« on aligne sur le vrai démarrage du trial ») : l'événement
« essai démarré » vers Reddit part à la création du premier projet. q13 C, pas de relevé de production avant la mise en
production. q14 A, purge à 90 jours des envois sans compte, dans 1.5.1 (#2949 entre au jalon). q15 C, #2878, comptage et
audit de Security, ses trouvailles corrigées dans 1.5.1. q16 A, #2442 reproduit avant tout correctif. q17 B, le lot Prima
Lectio réel (#2884) se lance à la fin, sur la tête finale. q19 C, revue de release sur preuve (vidéo, sorties), sans lecture
de diff par le Director : les chemins protégés (inscription, migration, script des sauvegardes, facturation de l'essai) sont
lus par Security et QA. q20 autrement (« on reste sur la même lancée côté Reddit ») : la campagne garde ses plafonds, pas
d'élargissement lié à 1.5.1. q18 A (Director 20:38Z) : les quatre mails de bienvenue (bienvenue et bienvenue lecteur, FR et
EN) sont vus par le Director dans Gmail, Apple Mail sur iPhone et Outlook, en clair puis en sombre, avant leur approbation ;
QA écrit les commandes, Design relit d'abord l'aperçu local. q6 A tenu dans #2936 (Tech, 21:37 Paris) : le lien des portes
(`?start=import|blank`) y est déjà, pas de PR d'interface à part ni d'issue.
Ask du 2026-10-27 (suites de la relecture de #2973) répondue **A** (Director, console, 2026-10-27 22:43Z) : #2980
(`event.extra` filtré par formes seulement) entre dans 1.5.1 et fusionne avant #2971, dont la phrase Sentry tient donc
(« aucun texte d'écrivain dans les messages d'erreur », §2 et §10, FR/EN). Security lit #2981 et #2982 tout de suite, sans
code ; un site qui porte vraiment du texte d'écrivain entre au jalon sous cette même réponse (comme q15 C) ; les audits
eux-mêmes restent sans jalon. Aucune puce aux notes (q8).
Revue 1.5.1, triage du Director (2026-10-27 22:13–22:15Z) : trois bloquants entrent au jalon, #3005 (purge du journal des
mails hors de la boucle), #3006 (CGV, CGU et mentions légales, avant #2930 ou avec elle), #3007 (types de la fiche admin,
stock FE>500L). Les suites de f8 (#3008–#3015) restent hors de 1.5.1 (L5, revue 1.3.10, 1) ; leur placement attend l'ask
f8 du 2026-10-27 (reco : 1.5.2 pour #3008–#3014, #3015 au cadrage de 1.7.0).
Ask du 2026-10-27 répondue **A** (Director, console, 2026-10-27 22:42Z) : #2985 (verrou par défaut de 10 ans posable par
la clé du serveur, au-delà des 400 jours de la politique) entre dans 1.5.1, avec #2974 (même script, même runbook) ;
Security choisit le moyen (poser, baisser ou ôter le verrou) et le relit dans la même passe. #2974 étant fusionnée, la part
de code est une nouvelle PR sur release/1.5.1 ; une part chez Scaleway, s'il y en a une, est au Director, sans retarder 1.5.1.

## Release v1.6.0 (ex-1.5.0, ex-1.4.0) — Director, scope validated 2026-10-03 ; renumérotée 2026-10-12 et 2026-10-25
Renumérotée une 2e fois (Director 2026-10-25 15:24Z, console : « rescope everything to release 1.6.0 (you rename the branch
the milestone and everything) and you rebase on main ») : jalon, branche `release/1.6.0`, grill et cadrage renommés le
2026-10-25 17:57Z (gouverneur), mêmes questions ; « grill 1.6.0 qN » est l'ancien « grill 1.5.0 qN ». « Première semaine »
passe en 1.7.0 (§ v1.7.0). Dans les sections écrites avant le 2026-10-25, « 1.5.0 » désigne cette release et « 1.6.0 »
« Première semaine ».
Renumérotée une 1re fois (Director 2026-10-12, console : « non elle passe en 1.5.0 le rebranding prend 1.4.0. C'est lui conditionne
la pub. ») ; « grill 1.4.0 qN » est le même grill. Dans les sections écrites avant le 2026-10-12, « 1.4.0 » désigne cette
release ; 1.4.0 est désormais le rebranding (jalon « 1.4.0-rebranding », renommage différé).
Mineure « Preuve » (A4) : sortir le Journey public, sobre — un relevé de ce que l'écrivain a fait,
sans revendication d'auteur — plus le correctif des scènes.
Périmètre (8 issues) : #1974, #1975 (fermée le 2026-10-25, ci-dessous), #1986, #1987 (Journey, largement mergés), #1988 (PR #1997, à
découper en deux : logique ~130 lignes puis présentation ~190), #1995 (résumé scindé « pendant les
sessions » / « le texte », après la PR 2 de #1997), #1913 (retrait d'un record public après
downgrade, 2 PR), #1069 (correctif ciblé sans migration ; la refonte des scènes avec migration sort
en #2291, sans jalon — grill 1.6.0 q2 ; + #2204 docs et FAQ du relevé, q1 A).
Hors release : #1977 et #1336 (mineure « boucle coach » ultérieure), #1026 (certification), #1914, #1912.
Épopée de la première lecture gratuite (#2922, ADR-013 ; tranches #2899 #2923 #2924 #2925 #2940 #2947 #2998 #2999, brouillons
de ses sessions, ≈ +20 700/−7 400) : reciblée sur release/1.6.0 par le Director le 2026-10-27 17:33Z, jalon 1.6.0 posé par le
balayage ; le grill 1.6.0 est passé sans elle et le 2026-10-26 elle allait vers main hors jalon (§ v1.5.1). Tant qu'une de ses
PR est ouverte sur la release, 1.6.0 attend (livraison, revue, make ci final). Ask 99d54f86ea répondue **A** (Director, console,
2026-10-27 22:12Z) : elle entre dans 1.6.0. Issue parent #3002 (trace habit-formation, [A1], weekly-active-writers ;
`status:blocked`). Avant toute fusion d'une tranche dans la release : un grill complémentaire de 1.6.0 (facturation et compteur,
chemin IA et texte d'accueil après la politique de #2884, événements et tableau de Data #2947 #2999, textes de landing #2940 face
au lexique et à la campagne, ordre face à l'essai #2930 de 1.5.1) et la relecture de Security sur les chemins protégés. Ses trois
migrations se chaînent sur la tête Alembic de release/1.6.0, `20261010_001` (relevé du shaper de #3002 le 2026-10-28, revérifié par
Product sur 81c634da : `20261025_001` est la tête de main, sous la chaîne Journey ; la pointe de #2999 a une seule tête,
`20261026_001`). Ne pas re-parenter `20261025_002` sur `20261025_001` : ce serait une fourche. La Guildery ne la construit ni ne la rempile.
La date de 1.6.0 suit la fusion de sa dernière tranche.
Marketing : pub payante lancée le 18 ou le 19 octobre (Director 2026-10-17 16:54Z, ask 8e8d6cedb8 répondue « autre » : « On lance
le 18 octobre ou le 19 »), avant 1.6.0 et 1.7.0. La condition du 2026-10-12 tient (rebranding 1.4.0 en prod, tag v1.4.0 du
14/10) ; grill 1.6.0 q20 C (rien de payant, même un test sans le relevé, avant « Première semaine », 1.7.0) ne tient plus.
Lexique strict hors app, « preuve » et
« certifié » interdits (q8 A) ; le relevé se présente par ce qu'il fait, vague et ouvert, sans
deviner son usage (q21, note du Director : « quand votre texte circule, vous pouvez montrer le temps
que vous avez passé à le produire ») ; accroches de #2006 reprises vers
« montre ton processus ». trace : mission `habit-formation` · persona `[A4, A3]` · north_star
`weekly-active-writers` (Journey) ; #1069 `kind: bugfix`.
Ordre de mise en production (grill 1.3.13 q7 A) : 1.6.0 attend que 1.3.13 soit déployée. Les numéros fixent l'ordre de
sortie (le déploiement refuse une version qui n'est pas la plus récente des notes) : 1.4.0 rebranding, puis 1.4.1 (correctif
Reddit #2573), puis 1.4.2 (ex-1.3.15, renommée par le Director le 2026-10-14), puis 1.4.3 (ex-1.3.16, renommée par le Director
le 2026-10-14), puis 1.4.5 (bannière de maintenance #2601, ex-1.4.4, Director 2026-10-17) et 1.4.6 (patch de fiabilité,
ex-1.4.5 puis 1.4.4, renommé par le Director le 2026-10-19 16:22Z), puis 1.6.0 (ex-1.5.0), puis 1.7.0. Entre 1.4.5 et 1.4.6 : la
bannière d'abord, le patch l'attend (ask du 2026-10-19 répondue B, Director 2026-10-22 12:23Z, contre la reco A de Product) ;
l'ordre suit les numéros (constat f5 de la revue). Pour l'ordre, cela remplace q13 A et q14 A du grill du patch (le patch
d'abord, dès qu'il est prêt) ; pour le placement, q13 A et q16 A : #2569, #2648, #2647 reviennent à la bannière, dont le
make ci final passe le premier.
Revue (grill 1.6.0 q35 B, remplace q17 A) : cinq passages, un par couche de dépendance, ~150 min ;
1) contrôles de publication #1997, correctif de la revue du coach, serveur de la liste #1913, règle de
suppression des scènes #1069 ; 2) fuseau, libellés, fiche de publication, écran de la liste,
annulation des scènes (Cmd+Z) ; 3) actualisation, résumé scindé #1995 ; 4) captures, docs, notes
#2204 ; 5) recette sur la stack, revue de release, `make ci`. À chaque passage le gouverneur dit ce
qui est prêt et ce qui attend une réponse ; lecture sur téléphone, stack sur ordinateur. Visite
(q36 B) : ~20 min sur ordinateur de la page publique assemblée, une fois #1995 fusionné, avant le
`make ci` final, sur la liste de 8-10 constats de QA, avec le vrai texte de la recette (q32 C : QA
l'écrit dans l'éditeur réel sous un compte « Recette 1.4.0 » ajouté par DevOps à ton portail). Tests
de bout en bout (q33 B) et planches 390 px FR/EN (q34 A) : QA les passe sur une copie propre de la
stack, une planche par part qui change l'écran avant sa fusion. Après la mise en prod (q18 A, réduite
par q36 B) : le Director ne vérifie plus que l'aperçu du lien dans une messagerie, le vrai téléphone et
les en-têtes du serveur de prod. Mesure (q19 B) : deux requêtes base de Data, lancées par le Director
au déploiement puis à J+30, et `utm_source=journey_record` sur les deux liens de la page publique vers
l'accueil ; pas de requête de comptage avant la construction (q22 C).
Origine des mots (grill q5 A, q23 B, q26 A, 2026-10-08/09) : la barre garde « Créé dans l'éditeur
(tapé ou collé) », couleurs neutres ; tapé et collé à poids égal dans « Pendant les sessions », sans
légende de confiance ; le marquage du collé (#2355) entre en silence ; l'afficher (« venu de
l'extérieur, importé ou collé ») est #2409, après 1.6.0, sans jalon.
Entrées après le cadrage (2026-10-08) : #2340 relevé vide d'un chapitre importé sous un conteneur
(recette J1 constat 3.2, grill q32 C) ; #2366 cliquet CCN>15 dans ci-fast et #2367 `make
metrics-ratchet` (audit dette, ask 7bccb5d18b A), **construites en premier**, avant toute autre PR de
1.6.0 encore à bâtir, une fois le grill passé ; elles comptent pour le solde P3 de 1.6.0 (Tech les
tient pour de l'outillage, pas de la dette de ses zones ; le Director a tranché). Si la revue montre
malgré tout un déficit, candidats de Tech : #1372 (pourcentage de progression calculé 5 fois côté
front), #2056 (listes de pages publiques, que #1997 porte à cinq).
Entrée (Director 2026-10-08 16:37Z, conversation avec Data) : #2310, l'étoile polaire (écrivains actifs
hebdo) au tableau de bord admin, `kind: enabler`, invisible des écrivains, deux PR ; avancée de « première
étape de 1.7.0 » (« Première semaine ») pour lire la mesure dès 1.6.0. Découpage proposé (Product ; taille à confirmer par Tech) : PR 1 endpoint,
tests sur les cas de Data et doc durable `docs/architecture/north-star.md` (elle cite le code de cette
PR) ; PR 2 section du tableau de bord, EN/FR, libellé de la carte « Écriture ». Revue : PR 1 au passage
1, PR 2 au passage 2. Construite une fois le grill passé, comme le reste.
Entrée 2026-10-09 : #2462, tampon d'origine du presse-papiers ajouté par #2317 (PR #2448) : identifiant
interne qui sort vers les autres apps, tampon forgeable (ask du 2026-10-08 répondu B « recoupé suffit »,
grill q25) ; verdict de Security sur la borne de #2318 avant la fusion de #2448. Hors release : #2461
(dépôt depuis une autre fenêtre sur un paragraphe avalé, défaut antérieur qui ne fausse aucun compte).
Entrées du Director lui-même (sa session, 2026-10-15 16:29–16:33 Paris) : #2590 connexion Reddit, email facultatif (auth +
migration ; sa session la construit, #2592 backend puis #2593 front, vers main ; 1.6.0 la reçoit en se rebasant) ; #2594
ajouter et vérifier un email (après #2590 ; l'invite dans l'onboarding se tranche avant son builder) ; #2591 version de
référence après un import ou un lot de paragraphes (suite de sa PR #2589, au jalon, vers main). Décisions Product sur #2591
(2026-10-15, label decision:product) : déclencheur nouveau, jamais `session_end` (le relevé ne prend pas l'importé pour du
travail de séance) ; durable, rétention bornée comme `session_end` ; ne ferme ni n'ouvre de tranche (patch + 1) ; libellé
« Texte ajouté » ; pas de migration (colonne VARCHAR validée par l'application, corrigé le 2026-10-15). trace : #2590 `[A1]`, #2594 `[A1, A3]`, #2591 `[A2]`.
Entrée du Director, même voie (sa session, 2026-10-15 17:50 Paris, créée au jalon) : #2596, couche backend de #2590 (livrée
par sa #2592 vers main ; #2593 ferme #2590) ; rien pour un builder de la Guildery. trace : #2596 `[A1]`.
Entrée 2026-10-16 (gouverneur, couverte par une décision) : #2605, test qu'un membre qui lit le journal ne voit pas les
marques de collé du propriétaire (condition de Security pour la PR 2 de #2355, 2026-10-12 ; L5 « 1.3.11 » 1, relecture de
#2492 finding 1) ; bloquée sur #2492, passe avant la PR 2 de #2355, donc avant la 2e PR de #2538. trace : kind enabler.
Hors release : #2606 (une sauvegarde sans plages sur un texte répété peut marquer des mots tapés ; seulement par les routes
stories et MCP, l'éditeur envoie ses plages), en suite, sans jalon.
Entrée 2026-10-23 (Product, couverte par une décision) : #2853, à la synchro de release/1.6.0 sur main après 1.4.5, `/journey`
passe dans `TOKEN_PREFIXES` de la table de #2754 au lieu de perdre son `robots: false` dans le conflit de `nuxt.config.ts`
(décision du 2026-09-24, P-2026-W39-03 : page par lien seul ; `follow-up` du Director sur f20 de la revue de 1.4.5, 22/10
22:07Z). Partie de la synchro, pas un chantier à bâtir avant. trace : `kind: bugfix`, `[A1, A2, A3, A4]`.
Entrée 2026-10-25 (gouverneur, couverte par une décision : un bloquant de revue entre au jalon, Director 2026-10-06) : #2905,
trouvée à la revue de #2652. La synchro de release/1.6.0 sur main a réuni `GET /admin/north-star` (#2466, PR 1 de #2310), qui
injecte un dépôt, et la règle de couches de #2877, qui l'interdit : la base est rouge, aucune PR de 1.6.0 ne passe ci-fast. Route
vers un service, sans entrée dans `KNOWN_OFFENDERS`, réponse inchangée ; ~20 lignes backend, aucune puce aux notes, à bâtir
avant toute autre fusion vers release/1.6.0. trace : `kind: bugfix`, pas de persona.
Entrée 2026-10-25 (gouverneur, couverte par une décision : un bloquant de revue entre au jalon, Director 2026-10-06) : #2907,
trouvée aux revues de #2464 et #2906. La même synchro a laissé deux têtes Alembic (`20261010_001`, `20261024_001`) : les trois
migrations de la branche étaient chaînées sur une ancienne tête de main. Re-parenter `20260925_001` sur `20261024_001` (Tech,
3 lignes, 2 fichiers, aucun DDL), livré dans #2906 avec #2905 ; Security relit. Aucune puce aux notes. Contrainte d'ordre : toute
migration qui entre dans main avant 1.6.0 (#2879 et ses quatre branches, un patch) refait une fourche et oblige à re-parenter
1.6.0 une seconde fois ; #2879 se place après 1.6.0, ses parents deviennent alors `20261010_001` (Tech). trace : `kind: bugfix`,
pas de persona.
Entrée 2026-10-25 (gouverneur, couverte par une décision : un bloquant de la racine entre au jalon, Director 2026-10-06) : #2938,
deux rouges sur la racine c178e2cb (Tech 17:47Z, Security 17:51Z). Un `return` nu dans `services_versioning.py:191` (pyright,
rien à l'exécution) ; et la fourche Alembic recréée par #2849 (perf de l'inscription, fusionnée dans main le 25/10 16:30Z avec la
migration `20261025_001`) : `20260925_001` se re-parente sur `20261025_001`. C'est la contrainte d'ordre ci-dessus, réalisée par
une autre PR que #2879 : elle vaut pour toute migration de main avant 1.6.0, pas seulement #2879. Security relit la migration ;
aucune puce aux notes. trace : `kind: bugfix`, mission `habit-formation`, pas de persona.
#1975 fermée le 2026-10-25 (Product) : ses décisions (Director 2026-09-30, grill q1 A, q5 A, q8 A, q21, q23 B) sont tranchées et
portées par #1986, #1987, #1988, #1995 et #2204 (docs et FAQ, q1 A) ; le grill la fermait avec #2204, qui reste ouverte et suffit.
Révision 2026-10-26 (revue 1.6.0 f6, triée « fix » par le Director 20:35Z ; Product) : #1995 ne vaut plus que pour la page
publique. La page du propriétaire n'a plus de Résumé depuis l'ask c08d2f8110 B (2026-10-17, #2643) ; ses grills (q6 A, q34 A)
portent sur la page publique seule, le reste tient. Gardée, pas sortie : le Résumé public met encore tapés et « dans le texte »
dans la même rangée. Elle se bâtit après #2652 (même composant), puis #2204 (q30 B), sans attendre les autres piles.
Ask du 2026-10-26 (f8) : #2776 (page du manuscrit, sa session, brouillon vers main) sort de 1.6.0, réponse B du Director (ask
a6f10f41a6, 2026-10-27 22:13Z) : jalon retiré, `status:blocked` (« Attend : 1.6.0 dans main »). Les piles éditeur ne bougent pas.
Une fois 1.6.0 dans main : un rebase de #2776 sur main, puis un cadrage lui donne sa mineure.
Entrée 2026-10-27 (Product, couverte par grill 1.5.1 q16 A, « la page Journey de 1.6.0 attend le verdict ») : #2976, la sonde
SSR de #2972 rejouée sur la pile 1.6.0 avec deux vrais relevés publiés (`/journey/<A>`, `/en/journey/<B>`, N=2000, C=64),
après la fusion de #1995, avant la visite (q36 B) et le `make ci` final ; un écart rouvre le correctif de #2442 dans 1.6.0.
Mesure seule, aucune puce aux notes. trace : `kind: bugfix`, mission `habit-formation`, pas de persona.
Entrées 2026-10-27 (Product, couvertes par une décision), après la cascade : #2995, la description FR du relevé public écrit son
mois en anglais au rendu serveur (« le October 27, 2026 ») ; couverte par grill q7 B (ligne d'aperçu FR et EN), après la fusion
de #1995 ou empilée dessus, correctif dans `useLocalizedDate` si la cause s'y confirme. #2996, `journey-record-flow.screens.ts`
sème 170 mots sous le seuil de 200 ; même cause que #2979 (critère 4 de #2959, f11), dans le passage dept:tech de #2994.
Aucune puce aux notes. trace : `kind: bugfix`, pas de persona.
Entrée 2026-10-27 (Product, couverte par l'ask 54a85ee8c9 répondue B, Director 22:12Z) : #3001, dans le même onglet et avant
rechargement, un paragraphe entier collé dans n'importe quel texte retrouve « Importé » / « IA » et compte collé (#2317 critère
3) ; suite de #2480, inchangée. Au sommet de la pile du collage (#2476 → #2480 → #2518 → #2568) ou après sa fusion, jamais en
parallèle ; Security relit ses critères avant la construction. Aucune puce aux notes. trace : `kind: bugfix`, pas de persona.

## Release v1.4.6 (ex-1.4.5, puis 1.4.4) — patch « fiabilité », cadrage validé 2026-10-18 09:36Z, grill 2026-10-19
Renumérotée deux fois le 2026-10-19 : 1.4.4 (grill 1.4.5 q13 A, Director 15:45Z : « plus précisément 1.4.5 va devenir 1.4.4
et 1.4.4 devient 1.4.5 »), puis 1.4.6 (Director 16:22Z, fil de la release : « can you rename this release 1.4.6 ? Fast. ») ;
il n'y a plus de 1.4.4, la bannière de maintenance reste 1.4.5 (section suivante). Ordre de sortie : § v1.6.0. Jalon #42,
branche release/1.4.6, grill, cadrage et revue suivent le nouveau numéro (gouverneur) ; « grill 1.4.5 qN » et « grill 1.4.4
qN » du 2026-10-19 désignent le grill de ce patch (série q1-q20, fil grill-1.4.6-20261019-173231).
Nature : patch, correctifs seuls, sans migration ni feature, déployé pendant la campagne Reddit ; règle « bugs puis
refactors », pas de direction de la console.
Périmètre (5) : au cadrage #2662 (collisions de versions, PR #2664), #2663 (connexion tenue à l'authentification, PR #2666),
#2670 (fenêtre d'import, PR #2673) ; entrées au grill : #2669 (garde d'abonnement des routes d'écriture, q2 A), #2671 (garde
de dépôt de l'assistant de création de projet, q3 A) ; plus la PR #2668, page d'accueil sans l'app, entière (q1 A, ci-dessous).
#2569 et #2648 (rouges e2e de main, entrées par q13 A) et #2647 (registre des métriques, q16 A) en sont ressorties vers la
bannière 1.4.5, qui sort d'abord (ask de l'ordre de sortie répondue B, Director 2026-10-22 12:23Z) ; leurs correctifs repris à
l'identique sur release/1.4.5 par #2818. Le patch attend la bannière (§ v1.6.0).
Entrées par les tris `fix` des revues de release (décisions couvrantes, ligne « Entrée au milestone » sur chaque issue) :
#2675 (f16 de la revue de 1.4.5, 19/10), #2718 et #2719 (f30, f31 de la revue de 1.4.6, 19/10), #2819 (f32, f13, f12,
22/10 12:27–12:31Z), #2674 (f3, solde de dette : helper de connexion dans `app/core/db.py`, issues de découpage des trois
fichiers backend de plus de 600 lignes, 22/10 19:32Z ; son tri de f1 du 19/10 la voulait déjà ici). Refactors et dette
sans migration ni écran : le patch reste un patch ; « bugs puis refactors » les range en dernier (Product, 2026-10-22).
Grill 2026-10-19 (Director) : q2 A, un seul geste « rendre la connexion après lecture » dans le cœur de la base, garde
complète, appelé par l'authentification puis par la garde d'abonnement ; inventaire des dépendances qui relisent d'abord ;
rafale étendue à une route d'écriture ; Security relit authentification et facturation en une passe. q3 A, la garde de #2670
réutilisée par l'assistant, essai de dépôt à la main sur les deux écrans. q4 B, 0 nouvel essai pour la copie avant
modification (collision = fusion, journal en information), 3 pour fin de séance, avant suppression, restauration. q10 B,
refus d'ajout avec sa phrase propre (« Votre liste est inchangée »), « en plusieurs fois », message effacé quand la liste
change, limites tirées des réglages ; rien d'ajouté à l'écran. q12 B, notes : les puces de la fenêtre d'import seules, pas de
puce sur l'historique des versions. q14 A, déploiement dès que la release est prête, et depuis l'ask B du 2026-10-22 pas avant
la sortie de la bannière 1.4.5 ; date et heure transmises à Data pour
les relevés J+3 et J+7 de la campagne. q5 A, #2673 découpée en deux PR empilées ; elle était déjà fusionnée par le Director
(18/10 21:22Z) : ask du 2026-10-19 (garder la fusion et relire en deux passes, ou annuler et relivrer). q9 C, « Annuler »
passe par la même confirmation que les autres gestes de fermeture, avec un texte propre à l'import (« Garder ma liste » /
« Abandonner l'import »), FR et EN, captures à 390 px. q16 B, garde de dépôt prouvée par les tests unitaires plus un essai
réel filmé sur la pile (zone, à côté, page derrière), noté dans la PR ; le test en navigateur réel #2672 reste une suite.
q17 A, un test d'intégration SQLite par la vraie boucle : 3 puis 5 copies avant modification donnent exactement une
version, aucune erreur au journal ; une fin de séance survit à trois collisions ; requête Sentry au Director après le
déploiement. q18 B, sonde de rafale sur les trois chemins d'authentification (web, variante tout compte actif, MCP) plus
une route d'écriture derrière la garde d'abonnement ; avec q2 A cette route est corrigée dans le patch, donc son test est
vert et obligatoire (une marque « échec attendu » stricte casserait au premier passage) ; requête Sentry après le
déploiement (erreurs de pool par route). q19 B (contre la reco C de QA) : la fenêtre d'import se relit sur le film de QA
sur la pile (bureau et mobile, clair et sombre : liste, Échap, ajout, refus, feuille, récapitulatif), pas d'essai sur
iPhone ; un seul créneau à la fin (serveur sur preuve, film, essai de dépôt, revue de release : 30 à 40 min).
Page d'accueil sans l'app (#2668, PR sans issue) : q20 autrement (Director 15:52Z : « non ça reste sur 1.4.5 ») et q1 A
(Director 16:00Z, « toute la page dans 1.4.5 », soit ce patch) : toute la page entre dans ce patch, 1.4.6
(livraison, composants sans hydratation, consentement réécrit, variante connectée) ; ni release à elle ni 1.5.0, PR au
jalon 1.4.6, branche release/1.4.6. Le patch attend donc ce code et ses trois relectures (Guildery, Design, Security) ; la
PR dépasse le plafond de 400 lignes, découpe par Tech ; avec q14 A la landing change pendant la semaine de test de la
campagne si 1.4.6 sort avant J+7 (effet annoncé de l'option A, choisie par le Director) ; depuis l'ask B du 2026-10-22, 1.4.6
attend 1.4.5 et cette date recule d'autant (dit à Data, Product 2026-10-22) ; date de déploiement à Data ;
trace de la PR : #2676 (sortie du jalon le 2026-10-24, aucune PR ne la couvrait : « suite, hors release » au corps de #2888,
Director 18:42Z ; ouverte sans jalon, close au résultat de la passe de revue). Réponses qui s'y appliquent : q6 A, l'identifiant de clic Reddit reste dans la mémoire de la page
seule, cookie posé seulement après le
consentement publicitaire, la perte d'attribution écrite dans la PR et dite à Data ; q7 A (contre la reco C de Design), un
script bloquant minuscule en tête de page pour thème, variante connecté et langue, aucun éclair, son coût mesuré en
Lighthouse mobile ; q8 B, HTML natif plus le script unique (Échap et tap extérieur sur les volets, flèches et rôles
d'onglets), sans la boucle, chaque ajout de script mesuré ; q11 A, le connecté ne voit qu'un bouton « Mes projets », sans
menu de compte, l'exception au « rendu identique » écrite dans la PR, captures FR/EN 320, 390 px et bureau, clair et sombre ;
q15 B, avant « prête à relire » : parcours de bout en bout sur la vraie page pré-rendue avec assertions réseau (sans choix
ou après refus, aucune requête Google ni Reddit, aucun cookie hors nécessaires ; une après acceptation), retrait par le
pied de page qui efface les cookies, adresses à jeton sans mesure, script en fichier, choix gardé 6 mois dès le premier
jour (anticipe #2667), mesures Lighthouse jointes, relecture Security du script.
trace : mission `habit-formation` · `kind: bugfix`, pas de persona ni de north_star.
Entrée 2026-10-25 (Director) : #2773, PR sans issue (« optimise project creation », création de projet par l'import
d'abord), fusionnée dans release/1.4.6 par la poussée de sa session à 01:27Z (merge 9b576050c, 255 fichiers, +14 125/−9 662,
aucune migration) ; l'ask du 2026-10-25 (A hors de 1.4.6, reco / B dedans / C coupée) est close sans réponse, B en effet.
C'est une feature dans un patch : hors de la nature écrite plus haut (« sans feature ») et de la règle semver (une grosse
feature va à une mineure) ; sa décision, notée telle quelle, le numéro reste 1.4.6. Pas de grill sur elle, pas de cadrage.
Effets : la date de déploiement transmise à Data couvre aussi le nouveau parcours de premier projet (l'activation des
relevés J+3 et J+7 mêle la landing et ce parcours) ; q12 B (puces de la fenêtre d'import seules) est élargie de fait aux
puces du parcours, que Product valide comme les autres (L5 § Release gates 4). Trace de #2773, absente de son corps :
mission `habit-formation` · persona `[A1]` · north_star `weekly-active-writers` (premier projet à son texte, premier
chapitre ouvert) · priorité : aucune de L2, entrée par décision du Director.
Suite Security #2686 (relecture de #1967 : backend connecté à Postgres en superutilisateur de l'image) : sans jalon,
hors nature du patch (rôle à changer sur une base existante) ; candidate du prochain cadrage après 1.4.5 et 1.4.6, une fois
le correctif de Security écrit et shapé (Product, 2026-10-19).

## Release v1.4.5 (ex-1.4.4) — Director, 2026-10-17 00:34Z (ask du 2026-10-15 sur #2601 répondu A) et 00:33Z (fil release-1.4.3) : 12 issues
Renumérotée (grill 1.4.5 q13 A, Director 2026-10-19) ; sort avant le patch de fiabilité 1.4.6, qui l'attend (ask de l'ordre de
sortie répondue B, Director 2026-10-22 12:23Z, § v1.6.0), et avant 1.6.0 (ex-1.5.0) ;
dans cette section, « 1.4.4 » désigne cette release. Périmètre validé le 2026-10-19 15:32Z (24 issues, fil scope-1.4.4) ;
#2569 et #2648 en sortent vers le patch (q13 A), puis y reviennent avec #2647 (ask B du 2026-10-22 : son make ci final passe
le premier ; correctifs repris à l'identique par #2818, ligne « Entrée au milestone 1.4.5 » sur chacune). Son grill reste à
écrire, sous son nouveau numéro.
Périmètre (12) : #2601, plus les onze cartes que le grill de 1.4.3 retenait, sorties de 1.4.3 par le Director (17/10 00:33Z,
fil release-1.4.3 : « sort les cartes de la 1.4.3 celles qui sont bloquées par le grill […] la sortie des 12 issues qui étaient
bloquées ») : #1222, #1667, #1692, #1768, #1798, #1809, #1810, #1827, #1886, #2137, #2569. Nature : patch de correctifs
(`kind: bugfix` / `enabler`) plus la bannière #2601, seule feature (écart assumé ci-dessous). Les onze gardent tout ce que
§ v1.4.3 a tranché pour elles (ordre, conditions, réponses du grill de 1.4.3 : q1, q3, q5-q8, q11, q12, q14, q15, q17, q19,
q20), écrit aussi sur chaque issue ; ce paragraphe-là de § v1.4.3 vaut désormais pour 1.4.4. q21 de 1.4.3 (qui joue la preuve
e2e de #2569) : A, QA (Director 2026-10-17 14:25Z, sur sa carte du grill 1.4.3), base `release/1.4.4`, écrit sur #2569. Grill
1.4.4 : il ne repose pas ces réponses ; il pose q2 du shape 1.4.3-1 (bornes de #2601), et seulement ce que le passage de 1.4.3
à 1.4.4 rouvre. Rien n'a été bâti pour les onze sur release/1.4.3.
Release à part pour la bannière de maintenance #2601 (annonce d'une fenêtre par un admin, bannière dans `/app/**`, plus de
nouvelle séance X min avant et pendant ; les séances en cours ne sont pas coupées). Sortie de 1.4.3, dont elle aurait étiré le
patch « vieux bugs » (~700 lignes d'app, une migration, 6 PR, ~60 min de revue). Construite en parallèle de 1.4.3, sortie
entre 1.4.3 et 1.5.0 ; branche `release/1.4.4` coupée de main à 3295c5c4 (jalon #41). Écart assumé par le Director : une
feature sous un numéro de patch (1.5.0 est pris, renuméroter coûterait une passe de plus) ; coût : un rechaînage de
migration de plus pour 1.5.0. La bannière ne peut pas annoncer le déploiement qui la livre : elle sert dès celui de 1.5.0.
Pour #2601, q1 du shape 1.4.3-1 (placement) est tranchée par cette réponse ; reste q2, bornes de durée et de préavis (reco
24 h au plus, 422 au-delà). Construction : migration chaînée sur la tête Alembic de main au moment du build (20261015_001
le 2026-10-17, #2592 prend 20261015_002), relecture Security de la PR 1. Trace de #2601 : mission `habit-formation`, persona
`[A3, A2]`, sans north_star (protège le texte).
Entrées sur décision du Director (2026-10-17 16:53Z, ask bcdc7b0af9 répondue A, contre la reco B de Product) : #2578 (accroche
de l'Atelier), #2582 (une seule modale de partage dans le fil), #2583 (tiroir de bilan anonyme aligné), #2586 (hand-off au nom du
client IA), sorties de 1.4.2. Petits changements, pas des correctifs : écart à la nature ci-dessus assumé par sa réponse. Leurs
questions vont au grill de 1.4.4, sur des shapes refaits contre `main` 56985927 (shape-1.4.4-2 et -3, 2026-10-18, les quatre
BLOCKED, 6 questions) : texte du lede de #2578 et nom de l'IA (reco « votre IA », `wording.md` entré avec 1.4.3 ; Product
s'y range, Claude reste nommé là où l'écrivain agit) et sa variante « retour », critère SSR et marge de #2582, forme du tiroir
de #2583, chaînes `{client}` de #2586. Sa réponse tranche la découpe de #2586 (q1 A du shape 1.4.2-3) : PR 1 seule
(~15 fichiers), les quatre autres surfaces dans #2642, sans jalon, planifiée selon la requête de prod (auteurs par client IA)
ou derrière #843. Revue : ~+25 min. Proposition de périmètre (en attente de sa validation) : 19 issues, les 12, #2632, #2639,
#2640 et ces quatre.
Entrées du Director au tri de la revue de 1.4.3 (2026-10-17, placées 18:35Z, ligne « Entrée » dans leur corps) : #2645
(f18, table des pages publiques, suite de #2616 ; #2056 reste hors jalon) et #2646 (f23, découpe de ai_coach/services.py).
Shapes contre 56985927 (2026-10-18, shape-1.4.4-4/-5/-6) : #2645 PASS, deux PR (l'enveloppe unique devant h3, dont trois
commentaires d'infra à relire par le Director ; la table des pages publiques), le reste de #2056 noté sur #2056 pour son
cadrage ; #2646 BLOCKED, sa q1 (forme de la livraison : PR empilées, déplacement seul sous dérogation de taille, ou cinq PR)
va au grill de 1.4.4 ; #2647 PASS, à fusionner avant le make ci final. decision:tech sur les trois.
Entrées après la livraison de 1.4.3 sans elles (Director, #2660 dans main, 2026-10-17 21:14Z ; Product 22:40Z, chacune couverte
par une décision, sa ligne « Entrée » dans son corps) : #2569 revient (L5 § Release gates, le rouge est dans main ; q21 A, base
`release/1.4.4`) ; #2648 (e2e editor-roundtrip-resilience.spec.ts:199 rouge au make ci complet du lot auto, dans main ; L5 §
Release gates) ; #2650 (f20 trié « fix », le « Rouvrir » de la carte, avec #2632) ; #2647 (f8 trié « fix », registre des
métriques, plus la ligne v1.4.3, critères à recaler par Tech). 1.4.4 part avant 1.5.0 : son make ci final rencontre les deux
rouges le premier. Leurs builders attendent le grill de 1.4.4, comme le reste. #2653 (sauvegardes 400 jours promises, ~430
gardées) : ask du 2026-10-17 (reco : le bucket s'aligne, le texte ne bouge pas).
Entrée du 2026-10-22, placée par le gouverneur sur la norme (L5 § Green, ligne « Entrée » dans son corps) : #2825
(consent.spec.ts:80 lit le cookie par sa position et rougit par intermittence la porte ci-fast des PR de la release, sans
rapport avec leur diff ; correctif à la cause, jamais un nouvel essai ; `kind: bugfix`, shape-1.4.5-17 puis un builder).
Entrées du Director au tri de la revue de 1.4.5 (2026-10-22 19:33–19:36Z, « fix », ligne « Entrée » dans leur corps ; shaper
shape-1.4.5-18, la gate fermée jusqu'à leurs GRID) : #2830 (f23) porte l'issue et la trace de #2775, paywall doux éteint par
défaut pour les nouveaux comptes : PR de la session du Director, entrée au jalon le 22/10 11:56Z hors du grill, approuvée par
lui pour 1.4.5 (console, 12:33:40Z, « bon pour la release »). Elle applique les CGV art. 4 (à la fin de l'essai sans
abonnement, l'écriture est restreinte) ; les comptes existants gardent leur réglage, un admin rallume le paywall doux compte
par compte. Découpe de Tech sans dérogation : #2826 (parcours e2e), #2775 (défaut, migration 20261022_003, relue par
Security), partie 3 (`/activate-trial`, `/reconcile`, docs ; relecture Security). Effet visible : une puce aux notes
(Marketing écrit, Product valide). Effet sur l'étoile polaire : un nouvel écrivain dont l'essai finit sans abonnement ne
peut plus écrire, donc la date de déploiement est une rupture de série à donner à Data. #2747 (f6, Security) : la relance
hebdomadaire et la jauge de Réglages › Usage ne suivent plus le story_id d'une ancienne séance vers le projet d'un autre
auteur. #2832 (f8, QA) : la table d'adresses, main contre la tête de release/1.4.5, sans code ; elle fait le GO de #2645
(q18 A), un écart non voulu est un NO-GO. #2831 (f1, texte des corps de #2727, #2699, #2704) : ouverte et close le 22/10.
Entrée du 2026-10-22 (gouverneur, 21:41Z, demande du Director « Régénérer les notes », 21:31:48Z ; L5 § Release gates 4) : #2837,
les notes de version FR/EN de 1.4.5 (doc-writer --dept marketing), PR docs seule vers release/1.4.5 ; GRID PASS (Product,
21:47Z). Puces contre ce paragraphe : #2830 (paywall doux éteint pour les nouveaux comptes) ; q14 A (#2727) dite ; q10 A,
#2729 sans puce ; q15 B, rien sur un bandeau au déploiement (#2701) ; #2697/#2698 sans puce tant que f5 de la revue est ouvert.
Entrées du Director au tri de la revue de 1.4.5, seconde ronde (2026-10-22 21:33–21:37Z, « fix », ligne « Entrée » dans leur
corps ; shaper shape-1.4.5-19 et -20, la gate fermée jusqu'à leurs GRID) : #2840 (f25 : un essai échu jamais abonné lit
« votre essai est terminé », pas « abonnement expiré » ; suite de #2830, `kind: bugfix`, frontend seul, la puce de #2830 la
couvre) ; refactors et dette, sans écran ni migration, en dernier : #2841 (f12), #2842 (f11), #2843 (f13), #2824 (f30, ligne
v1.4.4 du registre, avant le make ci final). #2844 (f15) : ouverte et close le 22/10. f9 accepté : la puce de #2706 dit
« une nouvelle version s'installe d'elle-même quand vous n'écrivez pas ; pendant une séance, un bandeau vous la propose »,
sans « jamais ».
Entrée du Director au tri de la revue de 1.4.5 (2026-10-22 22:05Z, « fix » sur f28, ligne « Entrée » dans son corps ; shaper
shape-1.4.5-21, la gate fermée jusqu'à son GRID) : #2847, la bannière de maintenance (#2734, #2735 fusionnées) n'est plus une
région vivante relue en entier chaque minute puis chaque seconde ; une région à part n'annonce que les phases et les seuils
de 5 min et 1 min. `kind: bugfix`, frontend seul, sans migration ni API : le patch reste un patch ; bug, donc avant les
refactors. Pas de puce à part aux notes : la bannière sort avec 1.4.5, sa puce (#2601) couvre la correction (Product, 2026-10-23).
Entrées du Director au tri de la revue de 1.4.5 (2026-10-22 22:08–22:09Z, « fix », ligne « Entrée » dans leur corps ; shapers
shape-1.4.5-22 et -23, la gate fermée jusqu'à leurs GRID) : bugs, frontend ou backend seul, sans migration ni API neuve, avant
les refactors : #2850 (f31 : un clic de démarrage relit la fenêtre après une annulation ; la confirmation de l'admin dit « dans
les 5 minutes ») et #2851 (f18, contre la reco `follow-up` : le verrou de démarrage rend sa connexion au pool ; le helper de #2666
n'est que dans 1.4.6, le shape dit comment la PR le porte). En dernier : #2852 (f17, domains.md et la fenêtre de maintenance ;
f10, à creuser, y entre s'il devient `fix`) et #2056 (f21, contre la reco `follow-up` : la table des pages publiques porte ses
drapeaux ; écarts de #2754 tranchés par Data le 2026-10-22 22:55Z : `/cgv` entre dans les sitemaps, un oubli ; `/en/p/**` reste
sans `swr`, à Tech sur une mesure ; les cinq pages `/en` en `prerender: 'both'`). Le patch reste un patch : la page `/cgv`
existe et est liée du pied de page, aucun écran ne change ; pas de puce aux notes, un sitemap n'est pas lu par les écrivains.
#2056 change des règles publiques dérivées après la table d'adresses
de #2832 (close, GO de #2645) : la table se reprend après sa fusion, avec les écarts de Data, pas à l'identique. Aucune puce aux notes (la bannière, #2601, couvre #2850). f29 : #2673 est dans 1.4.6, pas
de puce ici ; #2818 ferme #2648, #2569, #2647. f20 → #2853, entrée en 1.6.0, ex-1.5.0 (§ v1.6.0). (Product, 2026-10-23.)
Grill de la bannière (fil grill-1.4.5-20261019-173231 depuis l'échange des numéros, 16:18Z ; posé sous « 1.4.4 », mêmes qN) : q2 A, les deux coupes qui
arrêtent l'envoi de textes à Anthropic (R1 bouton « résumé par l'IA » et ses routes, P1 routes trigger/retry de Prima Lectio)
entrent ici, P1 fusionnée avant #2646 ; les 7 autres PR du retrait et la migration dans une release suivante (ask f10 du
2026-10-17 tranchée : C). q3 A (contre la reco B de Security) : #1792 et #2667 entrent, une seule PR texte et code (durées
Reddit, consentement à 6 mois), relue par Security ; la politique reste incomplète jusqu'à la sortie ; pas de ligne Anthropic
tant que R1 et P1 sortent avec la release. q4 B : #2646 en une PR de déplacement pur sous dérogation de taille. q5 A (contre la
reco B de Tech) : tout déplacer, lancement et relance compris ; plus de relecture Security d'office : depuis P1 (#2697, fusionnée
dans release/1.4.5 c6ae5479), la découpe (#2744) ne touche aucun fichier de facturation (shape-1.4.5-14, refait contre la
branche) ; le Director peut la demander (dit par le gouverneur le 2026-10-20 22:19 Paris). q20 D (contre
la reco C de QA) : un seul créneau de revue à la fin, tout lu par le Director (~240 min avant les entrées q2/q3, ~+25 min avec
elles). q21 A : coupures permises avant le 2/11, le Director note les fenêtres dans le fil du test, Data signale les jours.
q6 B (Director 22:47Z, après dig) : durée et préavis de blocage à 24 h au plus, début à 30 jours au plus, refus côté serveur
affiché dans le formulaire, une ligne de journal à chaque création, modification ou annulation ; les valeurs plus serrées de sa
note de dig (7 j, 1 h, 3 h) et le compteur de séances ouvertes ne sont pas retenus.
Grill (suite, 16:08–16:16Z) : q7 A, accroche de l'Atelier en « votre IA » (texte sur #2578) ; q8 A, variante « retour »
supprimée ; q9 A, l'avis et les tâches prennent le nom de l'IA connectée, « votre IA » sinon, boutons inchangés jusqu'à #2642 ;
q10 A, enveloppe ClientOnly et marge de 32 px retirées, rien ne bouge à l'écran ; q11 A, tiroir sans compte aligné sur celui
des connectés, date de fusion selon q1 ; q13 B, bannière complète ailleurs, une ligne dépliable dans l'éditeur et
en mode concentré (sa PR se coupe en deux) ; q14 A, total du profil en mots tapés seuls, dit dans les notes ; q15 B (contre
la reco A de Security), anciens choix de cookies datés à la prochaine visite, pas de bandeau au déploiement ; q16 A, #2647
passe au patch (1.4.6), remplacée par l'ask B du 2026-10-22 : elle revient ici ; q17 A, construction par vagues (1 : tête de la bannière et correctifs relus par Security ; 2 : suite
de la bannière, correctifs d'écran ; 3 : fin de la bannière, petits changements, refactors en dernier) ; q18 A, #2645 avec la
release, prouvée par la table d'adresses, fusionnée en dernier ; q19 A (contre la reco B de QA), planches seules pour les
Marges. q1 A (Director 19:27Z, contre la reco B de Marketing) : #2583 fusionne avec la release dès qu'il est prêt, sans
attendre le 26/10 ; Data note la date du déploiement qui change le trajet /write → inscription. q12 autrement (Director
22:50Z : « on recharge en auto en dehors des sessions ») : #1692 applique seule la nouvelle version, worker compris, hors
séance (connectée ou /write) et sans frappe récente ; en séance, le bandeau seul ; activation et rechargement en un geste ;
taille à rechiffrer par Tech. Grill de la bannière : toutes les questions à enjeu ont une réponse.
Révision du Director (2026-10-24, #2883 fusionnée par lui sur release/1.4.5 à 17:53:15Z, squash 2115078a : son choix B de
l'ask du 24/10 ; f44 de la revue 1.4.5, ronde 15). Elle défait trois décisions écrites plus haut. (1) La maintenance ne fait
qu'annoncer : plus de refus 423 au démarrage, plus de boutons grisés, plus de phase « locked » ni de champ de préavis de
blocage chez l'admin (migration 20261024_001). Restent la fenêtre, son début à 30 jours au plus et la ligne de journal à
chaque changement. Compte à rebours dans les 30 dernières minutes, seulement pour une séance ouverte, et la ligne unique
de q13 B. Ce que ce paragraphe, q6 B et #2601 disent du blocage ne vaut plus. #2847 et #2852 sont livrées par #2883 (ses « Closes ») ; #2850
et #2851 sont closes « non planifiées » (leur verrou n'existe plus). (2) Les routes trigger et retry de Prima Lectio
reviennent (#2697, P1, est défaite ; #2679 n'a plus d'objet), sur claude-sonnet-5-5 : le texte soumis repart chez Anthropic,
sur la clé d'Inklyne. q2 A ne vaut plus que pour R1 (#2698, résumé par l'IA retiré, maintenu). (3) La politique en/fr nomme
Anthropic, contre q3 A (« pas de ligne Anthropic ») ; ses manques (le portrait part aussi, la conservation chez Anthropic,
la garantie propre) sont dans #2884, sans jalon, qui peut sortir après 1.4.5 (Security, 2026-10-24 20:31 Paris). Avant
l'entrée de 1.4.5 dans main : un lot réel Sonnet 5.5 contre l'API (f46, QA, avec la clé du Director), la requête n'ayant
jamais quitté un client simulé. Notes : la puce Sonnet 5.5 tient à ce lot. (Product, 2026-10-24.)
Suivi Security #2681 (révoquer la clé Anthropic d'Inklyne) : caduc depuis la révision ci-dessus, la Prima Lectio rétablie
a besoin de la clé. Elle n'est plus jointe au message « 1.4.5 déployée ». #2884 la referme ou la recadre (Product,
2026-10-24 ; avant : geste prévu après la mise en prod de 1.4.5, Product 2026-10-19).

## Release v1.4.3 (ex-1.3.16) — Director, scope validated 2026-10-09 10:16Z (11 issues) ; renumérotée 2026-10-14
Recadrée (Director 2026-10-17 00:33Z, fil release-1.4.3) : « 1.4.3 sera une petite release mais la priorité est de débloquer
un blocage Google sur la mise à jour du branding ». Les onze issues que le grill retenait et #2601 passent en 1.4.4 (§ v1.4.5,
qui reprend pour elles l'ordre, les conditions et les réponses du grill ci-dessous). Périmètre : #2618 (PR #2620), #2619 (PR
#2622 indexation puis #2616 redirections, plan de Tech), PR #2617 (copy des landings, sans issue) et PR #2621 (politique de
confidentialité et page d'accueil pour la vérification OAuth de Google, sans issue ; trace dans le corps de la PR, kind
enabler, strategy acquisition), **#2621 d'abord**. Direction de la console : la sienne à poser. Nature : patch, la tient.
Entrée du 2026-10-17 (gouverneur, 04:30Z, bloquant trouvé en construction) : #2631, le test ui-integration « entity roster
tap targets » à 320 px FR rouge sur release/1.4.3 elle-même, que le make ci final lance (L5 § Release gates) ; correctif seul,
GRID PASS (Product 04:40Z) ; derrière le gate du grill (q21, ask du 17/10) comme le reste. Gate du grill 1.4.3 passé le
2026-10-17 à 14:29 UTC (Director, q21 A sur sa carte : l'option C de l'ask) ; aucune dispense écrite.
Entrée du 2026-10-17 (Director, ask 256517c11e répondu A, 08:26Z, contre la reco B de Product) : #2624, le dump public de
Nuxt Content, dans la PR #2616 (B) : (a) collection `content` retirée, (b) les 8 brouillons (16 fichiers) hors build, marqués
explicitement, leur 410 gardé ; les 26 essais de l'Atelier intacts et publics (c, Product : rien ne change) ; GRID PASS
(Product 08:45Z). Pas de nouveau créneau : elle se relit avec #2616.
Entrée du 2026-10-17 (gouverneur, 11:14Z, bloquant trouvé en construction, verdict de Security 13:05 Paris) : #2635, la purge de
`billing.failed_webhook_event` à l'effacement du compte, PR à part fusionnée avant la livraison (la politique de #2621, envoyée à
Google, doit être vraie) ; tenue en 1.4.3 par Product (la direction la couvre), le repli de Security (patch suivant si 0 ligne en
prod) n'est pas pris ; GRID PASS (Product 11:22Z). Backend seul, relu par Security ; rien de plus à l'écran dans le créneau.
Entrée du 2026-10-17 (gouverneur, 17:06Z, demande du Director « Régénérer les notes », 16:44Z ; L5 § Release gates 4) : #2641,
les notes de version FR/EN de 1.4.3 (doc-writer --dept marketing), PR docs seule intégrée après les PR qu'elle cite ; GRID PASS
(Product 17:08Z). Product valide chaque puce sur sa PR ; une puce sans PR fusionnée à la livraison bloque la release.
Livrée par le Director (#2660, main 56985927, 2026-10-17 21:14Z), sans make ci final ; fermées : #2618 #2619 #2624 #2630 #2631
#2634 #2635 #2641 ; #2569, #2648, #2650 et #2647 passent en 1.4.4, alors la bannière (§ v1.4.5 ; #2569, #2648, #2647 ensuite au patch, § v1.4.6). Notes #2659 fusionnées avant la validation de
Product : relues dans main, 4 puces sur 5 justes ; « « Annuler » la remet à sa place » est faux pour une lecture d'un seul point
(f28, ask du 2026-10-17). Ce qui suit est l'histoire de la release jusqu'au 17/10.
Renumérotée (Director 2026-10-14 20:48Z, fil de la release : « Il existe déjà une 1.4.2 donc celle-ci passe en 1.4.3 ») :
1.4.3 part après 1.4.2 (ex-1.3.15), avant 1.5.0. Jalon, branche, grill et cadrage suivent le nouveau numéro ; « 1.3.16 » plus
bas désigne cette release, « 1.3.15 » la 1.4.2.
Patch « vieux bugs » : défauts anciens restés sans release, correctifs seuls (règle « bugs puis refactors »), en parallèle de
1.3.15. Branche `release/1.4.3` (ex-`release/1.3.16`, coupée de main dd469f31), sur main f9b666db (1.4.2 comprise) depuis le 2026-10-15. Direction (grill q2, Director 2026-10-09 : d'accord) :
« Vieux bugs : défauts anciens restés sans release, correctifs seuls », à poser par lui dans la console. Grill q1 A : les onze
gardées telles que reformées (#1667 6b, #1692 avec garde, #2137 export archivé = données anciennes).
Périmètre (11, 10 depuis le 2026-10-13) : #1222, #1667, #1692, #1768, #1798, #1809, #1810, #1827, #1886, #2137. #870 (zoom) sort
du jalon (Director 2026-10-13, sur q18 : il conteste le retour du zoom dans l'app mobile, les écrans seront repris par le
rebranding 1.4.0) ; q9 B et q16 B tombent avec elle.
Sorties au cadrage : #1985 (caduque, fermée) ; #1769 (~250 lignes d'app, au-dessus du plafond, Tech) ; #1667 item 4 (figer la
posture à la mise en file : migration sur agent_tasks, issue à part pour une mineure), #1667 réduite au 6b. Grill q20 A
(2026-10-13) : #2413 (posture figée) vers la mineure « boucle coach », #1769 au patch suivant, allégée puis découpée par Tech.
Ordre : 1) tout de suite : #1809, #1810, #1886, #1692, #2137 (deux PR parallèles, une par comportement, Tech ; tests :
celui de l'export archivé se retourne, les deux de test_chapters.py restent, l'aperçu de relecture ne change pas ; nouveau test
relu = sans relecture, QA ; export archivé vide sans erreur, QA), #1768, #1827 ;
2) une fois 1.3.14 dans main : #1667 6b (#2352 touche le sélecteur) ; 3) une fois 1.3.15 dans main : #1222, #1798 (sessions).
Grill q11 B (Director 2026-10-10) : 2) et 3) lancés tout de suite sur la branche 1.3.16, rebase à l'arrivée de 1.3.14 puis 1.3.15
dans main ; #1667 corrigée dans le composable des postures, pas dans le gabarit du sélecteur.
Conditions : #1798 élargie à `sum_words_in_period` (défis, Tech), mots tapés seuls, séances défaussées toujours comptées, libellé
inchangé (grill q7 A) ; badges déjà gagnés acquis (grill q6 A, écrit dans la PR). Grill q14 autrement (2026-10-13) : aucune
requête de prod, ni Data ni Security (5 utilisateurs en prod), preuve `tests-verts` pour #1222 et #1798 ; q15 A : empreintes
déjà écrites laissées telles quelles. #1886 : grill
q5 B, rappels sur la fonction corrigée, fonction brute privée, l'issue se ferme ; grill q12 B (2026-10-13), une erreur Postgres dans
la purge n'arrête que le compte fautif (transaction annulée, repris au balayage suivant) : PR dans auth/, sa fusion. Grill q17 B
(2026-10-13) : toutes les PR validées sur preuve sans diff, sauf #1886 dont il lit aussi le diff, avis Security avant sa fusion.
#1810 : grill q8 A, filtre des types côté serveur.
#1692 : grill q3 C,
vérification maison à 15 min, rien ne se recharge tant qu'une séance d'écriture est ouverte (Tech) ; recette iPhone PWA
pour #1692 (jamais de rechargement en pleine séance), tests seuls ailleurs (QA). #1886 (purge des comptes, auth/) et
#1222 gap 2 : relecture Security. Solde P3 : #1768, #1827
(Tech), #843 en réserve si la revue ouvre plus de 2 dettes. Marketing : jamais le même jour que 1.5.0 (ex-1.4.0) ; numéro
final : 1.4.3 (Director 2026-10-14 ; le 1.4.2 du schéma du 2026-10-12 est pris par l'ex-1.3.15) ; #1798 formulée prudemment
dans les notes. trace : `kind: bugfix` / `enabler`. Revue (grill q19 C, 2026-10-13 ; durée revue par l'ask du 2026-10-17
répondu B, Director 00:35Z) : un seul créneau à la fin, quand tout est prêt (~120 min, revue de release comprise), téléphone puis
ordinateur (QA) ; la table curl de QA pour #2619 s'y rejoue, à la revue de release ; aucune PR de 1.4.3 ne lui est présentée
seule. Les deux créneaux (reco QA et Product) ne sont pas retenus. Durée à recaler avec QA au recadrage (cartes bloquées par le
grill vers 1.4.4, son message release-1.4.3 de 00:33:50Z), le créneau restant unique et à la fin.
Entrées après la validation (2026-10-15) : #2569 (rouge à un worker de manuscript-sharing.spec.ts:1332, sortie de 1.4.2 livrée,
L5 § Release gates : le rouge est sur main) ; #2601 bannière de maintenance, placée par le Director lui-même (sa session, 20:33Z),
**sortie le 2026-10-17 vers sa release à part 1.4.4** (ask du 2026-10-15 répondu A, 00:34Z). Ask du 2026-10-15 sur #2578, #2582, #2583, #2586 (sorties de 1.4.2), réécrite le 2026-10-17 (1.4.3 recadrée, grill passé) : répondue A (16:53Z), les quatre en 1.4.4 (§ v1.4.5, la bannière). Ordre
2) et 3) : leurs préalables sont remplis (1.3.14 et 1.4.2 dans main). La direction et la nature se reverront sur ses deux réponses.
Entrées du 2026-10-16, placées par le Director lui-même (22:47Z et 22:48Z) : #2618 (voie « À faire » des Marges : tâche tronquée,
perdue une fois cochée ; priority:high, decision:product ; shape 1.4.3-2) et #2619 (couverture Search Console ; decision:tech ;
shape 1.4.3-3 ; sa PR #2616, base release/1.4.3, +134 lignes d'app sous le plafond, +493 en tout au-dessus de celui de revue).
Deux correctifs : la nature de patch tient ; la direction « vieux bugs » ne les couvre pas (retours du 16/10), elle s'élargit de
sa main. Product : pour #2618, la lecture entière et l'annulation sont le correctif ; la section « Faites » avec « Rouvrir » reste
en 1.4.3 si le shape la tient sous le plafond sans migration, sinon elle sort en issue à part. Trace : `kind: bugfix` pour les deux.
Suites du 2026-10-17 (Product) : #2618 GRID PASS, ses q1-q3 tranchées par la PR #2620 du Director (une PR, retour en `noted`,
« Faites » plafonné à 50), qu'il a reciblée sur release/1.4.3 à 23:44Z. #2617 (copy des landings, leçons du banc de titres
Reddit), PR du Director mise au jalon de sa main (22:47Z), reciblée sur release/1.4.3 : du texte de site, rien d'une feature,
la nature de patch tient. Pas d'issue : sa trace va dans le corps de la PR (L5 DoD 2), strategy acquisition, persona [A1].

## Release v1.4.2 (ex-1.3.15) — Director, scope validated 2026-10-08 21:13Z (16 issues), re-validated 2026-10-09 10:01Z (15 issues, after grill q1 B) ; renumérotée 2026-10-14
Renumérotée (Director 2026-10-14 18:52Z, console : « tu peux renommer 1.4.2 et rebaser sur main please ») : 1.4.1 est prise
par le correctif Reddit (#2573) ; 1.4.2 part après elle, avant 1.5.0. Jalon, branche, PR ouvertes, grill et réponses suivent
le nouveau numéro ; « 1.3.15 » plus bas désigne cette release.
Patch « suites des releases récentes » : correctifs, tests et refactors laissés par les revues, recettes et lots récents ;
rien d'une feature. Branche `release/1.4.2` (ex-`release/1.3.15`) coupée de main e45643dd (1.3.13 dedans, 1.3.14 non).
Périmètre (16, 15 depuis le grill q1 du 2026-10-09) : #1210, #1895, #2082, #2087, #2093, #2095, #2242, #2341, #2342, #2347, #2377, #2383, #2384, #2387, #2388.
#2073 sort du jalon (grill q1 B, Director 2026-10-09) : PR #2075 reciblée sur `main`, relecture Security, sa fusion, conteneur
recréé hors vérifications ; 1.3.15 la récupère en se rebasant sur main.
Entrées après la validation (24 au jalon au 2026-10-15) : #2542 (2026-10-12, code d'appareil de /auth/app-link lisible chez
Google sans session, suite de la revue de #2347 : couverte par le périmètre validé) ; #2569 (2026-10-14, gouverneur :
manuscript-sharing.spec.ts:1332 rouge à un worker depuis `CI_CORES=1` du 2026-10-12, bloquant du make ci final, L5
§ Release gates ; correctif de test seul, chapitre dédié, invisible). Placées par le Director lui-même (sa session) :
#2575 logo rogné de la barre latérale repliée, #2576 fil d'Ariane qui répète le titre, #2577 point d'enregistrement qui
clignote, #2578 accroche de l'Atelier, #2582 une seule modale de partage pour le fil, #2583 tiroir de bilan anonyme aligné
(2026-10-14) ; #2586 boutons de hand-off au nom du client IA connecté, suite de sa PR #2574 (2026-10-15). Nouveautés
d'écran, petites : la release n'est plus « rien d'une feature » au sens strict, elle reste un patch (tout effort small).
Ordre : 1) tout de suite sur la branche :
#2242, #2341, #2342, #2095, #2087, #2082, #2093, #1895, #1210 ; 2) une fois 1.3.14 dans main : balise de #2347 en tête,
puis une seule mesure après, sur la pile de 1.3.15 (grill q13 B, pas de mesure avant), puis #2384 (sa PR juste avant celle de #2388, grill q11 A), #2388 (PR 1
abonnement et profil, puis le balayage), #2383, seconde PR de #2342, #2377, #2387. 1.3.15 attend 1.3.14 sans limite : la
vague 1 est fusionnée au fil de l'eau, la branche rebasée à l'arrivée de 1.3.14 dans main, la vague 2 démarre le jour même ;
on n'en reparle que si 1.5.0 (ex-1.4.0) part avant 1.3.14 (grill q12 A).
Conditions : #2341 se prouve par un test rapide passant par l'éditeur, rouge sans le correctif ; sans lui, elle sort du
jalon au créneau de la vague 1 et les notes passent à trois puces (grill q15 A) ; elle porte aussi la règle « un mot qui
n'a fait que grandir entre deux enregistrements ne compte pas » (grill q6 A) ;
#2388 balaie toute l'app, aucun texte anglais du serveur à l'écran, en PR de 15 fichiers au plus, découpe par Tech
(grill q7 B) ; #2342 côté navigateur seulement, plus l'en-tête du recueil dans une seconde PR (grill q3 C) ; #2387 n'entre que si
le Director valide le classement de #2386 avant la fusion de 1.3.14, ligne par ligne, tests en 3 PR (les deux fichiers
« prompt », sa fusion ; reste du coach ; reste et plan supprimé) sans dérogation (grill q5 C) ; #2377 déplacement pur,
paragraphes dans un fichier à part hérité par le service, tests projects/stories inchangés (grill q4 A) ; #2242 :
`make qa-down` arrête les trois processus de `make qa`, pas le Postgres (grill q14 A) ; #1210 : run ciblé de QA, une fois,
hors des trois essais du `make ci` (grill q17 A) ; #2347 : relecture Security, sa fusion.
Revue du Director : un créneau par vague, posé quand elle est verte (téléphone puis ordinateur), puis la revue de release
(grill q18 A) ; toute PR de chemin protégé, réglage réseau et code d'auth compris, est validée sur preuve (rouge avant,
vert après, tests existants intacts, script des assertions de prompts), sans lecture du diff (grill q19 C).
Solde P3 : 5 dettes fermées (#2377, #2082, #2093, #1895, #1210) contre ~7 ouvertes par
une revue (Tech) : écart probable de −2 accepté par le Director, signalé à la revue de release, rien d'ajouté (grill q2 A).
Marketing : pas le même jour que 1.5.0 (ex-1.4.0) ; numéro final : 1.4.2 (Director 2026-10-14 ; le 1.4.1 du schéma du
2026-10-12 est parti au correctif Reddit). trace : `kind: bugfix` / `enabler`, pas de persona ni de north_star.
Livrée (Director 2026-10-15 21:23Z, fusion de #2602 dans main, f9b666db ; sans réponse à l'ask 154, livrée telle quelle).
Sorties à la livraison : #2387 sans jalon (grill q5 C : le classement de #2386 n'a pas été validé avant 1.3.14) ; #2569 en
1.4.3 (L5 § Release gates : le rouge à un worker est sur main) ; #2578, #2582, #2583, #2586 sans jalon, ask au Director
(1.4.3 ou plus tard). Notes v1.4.2 (sa session, 19face3a) : chaque puce a son commit fusionné ; une imprécision signalée
(« ou « Aucune » » faux pour le recueil, qui dit « aucune séance pour l'instant »).

## Release v1.7.0 (ex-1.6.0, ex-1.5.0) — direction, Director 2026-10-08 (console, fil Product : « ok. go. »)
Mineure « Première semaine » (A1, l'écrivain sans projet) : du visiteur au premier exercice, puis au
retour dans la semaine. #2310 (l'étoile polaire au tableau de bord admin) n'en est plus la première
étape : elle passe en 1.6.0 (ex-1.5.0, ex-1.4.0, Director 2026-10-08 16:37Z) ; 1.7.0 la trouve en prod pour lire son effet :
écrivains actifs hebdo et activation J+7 lisibles au tableau de bord. Candidats A1, à trancher au cadrage :
#1849 (entrée sur la home pour un visiteur sans projet), #1186 (relais de la promesse de l'Atelier), #1183 (lisibilité du
catalogue), #1574
(hypothèses de la Machine à contes), un rappel de retour (issue à écrire).
Pas de jalon ni de branche avant le cadrage (périmètre proposé par le gouverneur, solde P3 avec Tech)
et le grill. Part après 1.6.0 (le relevé). Numéro 1.6.0 proposé par le gouverneur le 2026-10-12, jamais confirmé ; devenu
1.7.0 le 2026-10-25 quand le Director a renommé le relevé 1.6.0 ; à confirmer au cadrage. Pub payante : lancée le 18-19/10,
avant 1.7.0 (§ v1.6.0 ; q20 C ne tient plus).
trace : mission `habit-formation` · persona `[A1]` · north_star `weekly-active-writers`.

## Release v1.3.13 — Director, scope validated 2026-10-03, re-validated 2026-10-04 (13 issues, + #2057) ; jalon à 26 issues au 2026-10-08 (entrées ci-dessous, chacune sur une décision du Director)
Patch « qualité technique de la stack », né iso-fonctionnel ; **il ne l'est plus** (revue 1.3.13 f14, Product 2026-10-08) :
quatre puces de notes visibles pour l'écrivain, toutes entrées sur une décision du Director, le reste invisible. Ne plus
placer une issue ailleurs au motif que « 1.3.13 est iso-fonctionnelle ».
Périmètre (13 issues : les 12 ci-dessous + #2057, q21 B), tests fiables d'abord : #1900 (timer vitest : fermée sur preuve, sans PR ni cherry-pick, après le rebase sur un main contenant 1.3.11 et 1.3.12, 3 runs `--repeat 3` ; trou voisin en #2189, visé 1.3.14 — grill q25 A), #1910 (heap des workers, démarre tout de suite :
plafond de tas fixe `--max-old-space-size=3072` par worker dans `vitest.config.ts`, sans bornage des workers — grill q24 A, remplace q3 A ; hôte sans `NODE_OPTIONS` 8192, q1 B ; gain de #1896 chiffré ; s'il déborde il passe en 1.3.14), #1915 (fermée
avec #1900, sur la même preuve), #1897, #1873 ; puis #2020, #2032 (tests), #1785, #1793 (18 erreurs Stripe, ajout à
pyrightconfig), #1417 (garder addNoteNode), #2018 (déplacement pur, 26 références) ; #2034 (outillage).
Hors release : #1768 (498 lignes, sous le plafond), #1827, #1744 (migration), #2019, #2021, #2056 (attend 1.5.0, ex-1.4.0, et sa 5e liste de pages, q21 B).
Recette : 3 `make ci-fast` verts de suite sans `Errors`. trace : `kind: enabler` / `bugfix`, pas de persona ni de north_star (sauf #2221, ci-dessous). Réécritures du grill (2026-10-04) : #1417 = retrait de `addContentNode` seul, la branche `NodeHierarchy` reste, aucune requête en prod (q20 A) ; #2020 = les 3 sites prouvés, le reste classé sur #2184 sans jalon (q22 B) ; #2057 entre au jalon, 13e issue, première entorse visible à l'iso-fonctionnel (q21 B).
Mise en production (grill 1.3.13 q6 A, q7 A, q21 B) : 1.3.13 part sous son propre numéro ; #2057 se construit après le rebase sur un main contenant 1.3.11 ; 1.5.0 (ex-1.4.0) attend 1.3.13 (q7 A) : 1.3.13 part en prod d'abord, 1.5.0 ensuite. Les deux puces prévues au grill (la générique et #2057) sont devenues cinq (notes, ci-dessous).
Preuve des correctifs de flake (grill q13 autre, q14 A, q29 B, q30 B, q31 B) : la file `bin/verify` reçoit `--repeat N` (N vrais runs `make ci-fast` sur le même commit, hors registre et sans dédoublonnage, chacun `source: run`), livrée comme amélioration de la Guildery ; la série est rouge dès qu'un run est rouge, arrêt au premier rouge (`--keep-going` pour une mesure « avant »), et L5 §4 précise qu'une série rouge ne compte jamais comme vert. #1910 (hôte nu, q1 B) : sonde `heap_size_limit` avant/après dans les trois conditions, `yarn test --run` complet après avec `--logHeapUsage`, plus un témoin négatif ; la PR dit que l'avant est vert, et pourquoi.
Revue (q18 A, q34 B) : deux créneaux ; téléphone : #1910, #1897, #2020, #2032 (planches), #1785, #1873, #1417 (~33 min) ; ordinateur : #1793, #2018 (deux PR), #2034, run e2e, revue de release et `make ci` (~50 min). #2032 : pile 1.3.13 montée maintenant, captures avant/après au même commit avec comparaison pixel (q33 B). #1897 : ordre mélangé à graine fixe après mesure de la suite complète, jusqu'à 3 autres fichiers corrigés dans la PR (q32 B). #1785 : PR d'une ligne (q23 A).
Entrée au jalon (grill 1.3.14 q11, Director 2026-10-07, « autrement ») : #2140 (Sentry, secrets au-delà de 10 niveaux, une ligne et un test, invisible) quitte 1.3.14 et se construit sur release/1.3.13, avec elle en prod (#2311).
Autres entrées après le grill (26 issues au jalon, 25 PR fusionnées au 2026-10-08 + la PR des notes) : #2221 point sur le curseur des niveaux (ask 62b0a91eb3 B, 2026-10-05 ; #2253) ; #2243 et #2244 recherche de l'éditeur (retour utilisateur, Director 2026-10-06, Échap : ask 7ca98079a7 B ; #2246, #2248) ; constats de la revue triés fix le 2026-10-06 : #2254 f1 (#2264), #2259 f2 (#2266), #2255 f3 (#2258), #2256 f4 (#2265), #2260 f5, #2261 f7 (#2296), #2262 f8 (les notes : #2267, #2270, PR finale) ; #2269 « Débattre » répondait 500 (ask 10214dcc66 A, 2026-10-07 ; #2327) ; #2306 curseur à la fermeture de la recherche, bloquant du make ci final (2026-10-07 ; #2314).
Notes de version (date 2026-10-08, f13 ; puces validées par Product contre le code le 2026-10-08, f14) : improved, Prima Lectio, le point sur le curseur des niveaux au téléphone (#2253 ; sans « celui de votre profil s'il diffère » : la fenêtre ne le produit jamais, suggéré = profil) ; la générique FR « Améliorations internes. » / EN « Internal improvements. » (#2311, tests, CI, refactors) ; fixed, recherche de l'éditeur (#2246, #2248, #2266, #2314 : Ctrl/⌘+F dans le champ, Échap ramène sur le mot trouvé, plus de gel sur une longue pièce) ; notifications de cercle qui nomment la personne (#2215 pour #2057, #2258 pour #2255) ; « Débattre » enregistre la réponse (#2327, f18). trace : `kind: bugfix` / `enabler` ; #2221 persona A2, P-2026-W40-01.

## Release v1.3.14 — Director, scope validated 2026-10-07 (33 issues), re-validated 2026-10-07 21:12Z (37 issues ; au grill : + #2298 q3 A, + 3 issues de sécurité q12 A, q13 A et q19 B, + la description qu'on ne peut pas vider q23 B, − #2140 parti en 1.3.13 q11)
Patch « suites des 1.3.x » : correctifs, tests et refactors laissés par les revues et grills de 1.3.10 à 1.3.13 ; rien d'une feature.
Périmètre (37 au jalon) : #2016, #2019, #2033, #2043, #2044, #2045, #2055, #2058, #2067, #2068, #2157, #2162, #2184, #2189, #2192, #2196, #2197, #2205, #2217, #2218, #2222, #2223, #2224, #2225, #2226, #2234, #2241, #2245, #2252, #2257, #2263, #2268 ; + #2298 (grill q3 A, étape 5 après #2058) ; + #2307 (q12, referrer des pages d'auth), #2308 (q13, log 422 sans la valeur soumise), #2309 (q19, canal repr() du SDK Sentry), étape 1 ; + #2323 (q23 B, description qu'on ne peut pas vider, étape 5 après #2298 ; le front envoie le texte vide, contrat serveur inchangé, tranché au shape) ; #2140 en 1.3.13 (q11). #2162 : contrôle post-déploiement complété par Data (1re visite navigateur anglais sur /pricing sans cookie de langue = 1 `g/collect`, 1 PageVisit ; rupture EN datée à la mise en prod). #2055 (Product, après q15 A, demande de QA) : id de paragraphe absent sur /stories = 404 au lieu de 400, écart voulu prévu par le shape (aucun client), pas une régression.
Après la re-validation (2026-10-09) : + #2399 (masquer l'`input_value` des ValidationError pydantic chez Sentry ; même promesse que q29 B, jugée bloquante par Security ; corrigée dans #2391, étape 1) ; + #2425 (notes FR et EN, L5 § Release gates 4, Marketing écrit, Product valide chaque puce) ; + #2460 (rouge 4/52 du run écran de QA, q31 B + q17 B : fixture et titre de la liste des sessions, verrou de paragraphe à fenêtre étroite ; ≤ 10 lignes d'app, le reste en issue hors release). 40 au jalon, à re-valider par le Director. Numéro (q1 B) fixé à 1.3.14 le 2026-10-09, avant l'écriture des notes : 1.4.0 n'est pas partie (16 issues ouvertes), la PR vers main #2423 est ouverte.
Ordre proposé au cadrage : 1) sécurité #2140, #2033, #2157 ; 2) #2162 (aucune pub payante avant sa mise en prod, Marketing ; rupture de série datée, Data) ; 3) refonte des écritures de paragraphe #2055 + #2218 (#2068 doublon, à fermer ; test de caractérisation /stories et /nodes avant, e2e Reprendre à la fin de l'étape, QA), #2224, #2196, #2197 ; 4) visibles #2217, #2226, #2223, #2234, #2241, #2016 ; 5) nettoyage #2019, #2067, #2058, #2192, #2222, #2225, #2044 ; 6) après 1.3.13 dans main : #2189, #2252, #2257, #2263, #2268, #2184, #2205 ; #2043, #2045, #2245 construites pendant l'attente, revues au créneau du nettoyage (q28 B).
Ouverts pour le grill : aucun (q7 tranchée le 2026-10-08). Hors : #1984, adressage des forces de #2015, #2021, #2056, #2199, #2206, #2269 (migration, hors suites).
Grill 2026-10-07 (Director) : q1 B, 1.3.14 est un nom de travail ; le numéro se fixe au départ, au plus tard avant l'écriture des notes : 1.3.14 si elle part avant 1.4.0, sinon renommée 1.4.1 (jalon, branche, PR ouvertes reciblées) ; 1.4.1 reste libre pour un correctif de 1.4.0 qui partirait avant. q2 C, aucune coupe vers 1.3.15 : si 1.3.13 n'est pas dans main quand les étapes 1 à 5 sont vertes, la release l'attend, sans limite. q3 A, le brouillon de description perdu dans les réglages d'un projet (plus de 1 024 caractères : éditeur fermé, deux toasts génériques) entre, 34e issue : éditeur gardé ouvert, erreur sous le champ, à l'étape 5 juste après #2058, vidéo avant/après.
Grill 2026-10-07 (Director) : q5 B, #2043 et #2044 en une PR par fichier, dérogation de taille écrite dans la PR, preuve mécanique de déplacement pur (chaque ligne ajoutée est une ligne retirée, imports à part) ; plus de coupe sur volume (q21 A) ; #2045 reste sous le plafond. q6 B, #2162 compte une seule vue par arrivée, redirection de langue comprise (/pricing → /en/pricing = 1 vue) : la vue d'arrivée attend la vérification de langue, deux PR, la file Reddit avant consentement est touchée (rien n'est envoyé avant consentement) ; la condition « adresses anglaises en /en/… » de A ne s'applique pas.
Grill 2026-10-07 (Director) : q4 B, dans la refonte #2055, le nettoyage du HTML (liens, images, balises) reste côté /stories et import d'un brouillon local ; le service de l'éditeur et ce qu'il enregistre ne bougent pas ; les routes d'écriture de /stories restent, format de réponse inchangé ; leur suppression (C) pourra venir dans une autre release, si les logs d'accès de prod montrent zéro appel sur 30 jours.
Grill 2026-10-07 (Director) : q8 A, #2252 surligne ~500 occurrences de part et d'autre de l'occurrence active (plafond, S) ; compteur et Entrée/↑/↓ exacts sur toutes ; test déterministe dans les tests de chaque PR ; cache du texte normalisé si le scan seul dépasse ~50 ms en build de prod. q9 B, contre la reco A, #2192 garde la redirection OAuth après 1,5 s même si l'écrivain a quitté l'écran de succès (la connexion aboutit toujours) : consent.vue ne change pas, il ne reste que le retrait du `vi.waitFor` mort, PR de test seule, preuve tests-verts.
Grill 2026-10-07 (Director) : q11 autrement, #2140 passe en 1.3.13 (« quasiment prête ») ; la vérification du DSN de prod n'est plus un préalable. q12 A, nouvelle issue : mesurer sur la pile de test de la release si le jeton d'invitation part chez GA4/Reddit par le referrer des pages d'auth ; s'il y est, balise « no-referrer » sur les pages d'auth (~3 lignes et un test, chemin auth : fusion à la main) ; sinon un test fige l'absence de fuite ; serveur web non touché ; étape 1. q13 A, nouvelle issue : le log des erreurs de validation 422 ne porte plus la valeur soumise (type, emplacement, message seulement, ~4 lignes et un test), PR à part, étape 1, pas dans #2058. q14 B, #2067 retire la condition morte mais garde le test, renommé « place le curseur à la fin du brouillon au montage ».
Grill 2026-10-07 (Director) : q15 A, le test de caractérisation des deux entrées d'écriture de paragraphe est une PR de test seule, fusionnée avant la refonte #2055 (cas fournis par QA, test écrit par le builder de la refonte). q16 autrement (« le make ci complet se fait à la fin ») : aucun point d'étape make ci/e2e en cours de release, ni après la refonte ni après le nettoyage ; le parcours e2e Reprendre est lu au make ci final. q17 B, #2223 : un écran rouge du test de débordement corrigeable en 10 lignes d'app au plus, sans dépasser la taille d'une PR, est corrigé ici ; le reste devient une issue, exceptée dans le test. q18 B, un créneau de revue par étape, posé quand elle est verte, PR à fusionner à la main regroupées ; profondeur graduée (~290 min) : déplacements purs (#2043, #2044, #2045) validés sur preuve, prompts (#2184) lus aux seules lignes à supprimer ou remplacer ; ton temps va à la refonte, aux prompts, au panneau Entités, au comptage des pages vues. q19 B, contre la reco A, nouvelle issue : le second canal de fuite vers Sentry (données imbriquées à 4 niveaux ou plus, sérialisées en texte par le SDK avant le filtre, que #2140 ne ferme pas) est corrigé dans cette release, étape 1. q20 autrement (« une pièce = un chapitre ») : le « chapitre » de la question est le nœud de texte sous la pièce ; le comportement (repli ou remontée à sa pièce) est posé en ask, les tests de ce cas dans #2197 attendent sa réponse.
Grill 2026-10-07 (Director) : q21 A, aucune coupe : rien ne sort sur le volume ni sur le temps de revue, la release s'allonge, date ouverte ; #2043, #2044, #2045 ne sont plus « premières coupes » (q5) ; un rouge final (parcours Reprendre au make ci final) se corrige en avant. q22 A, contre la reco B : #2308 et #2309 restent dans 1.3.14, 1.3.13 ne bouge pas ; #2309 se construit une fois 1.3.13 (avec #2140) dans main, l'étape 1 ne se clôt qu'alors ; #2307 reste ici dans tous les cas. q23 B, contre la reco A : la description qu'on ne peut pas vider dans les réglages (l'éditeur se ferme sur un succès, l'ancienne description reste) entre, issue à ouvrir, cadrage propre (texte vide envoyé par le front, ou serveur qui distingue « absent » de « vide »), étape 5 juste après #2298.
Grill 2026-10-07 (Director) : q24 C, #2043 et #2044 affichent deux contrôles : ta règle avec une liste fermée d'exceptions (imports, en-têtes et héritages des morceaux, déclarations de types, fichier d'entrée qui ré-exporte), vérifiée par script, que tu lis ; et l'identité des méthodes (arbre syntaxique identique, même liste, aucun test touché), qui tient le builder. q25 A, la refonte #2055 couvre aussi la suppression (date d'activité mise à jour, 404 au lieu de 400, rien de visible) ; QA ajoute un cas de suppression au test de caractérisation. q26 B (vaut réponse à l'ask q20), un ancien pointeur Reprendre posé sur le texte d'une pièce remonte à cette pièce, héros et carte, dans #2197. q27 B, #2162 : seuls les visiteurs que la langue peut rediriger attendent la vérification, la vue porte l'adresse finale (/en/pricing) ; les autres comptent comme aujourd'hui ; la vue part même sans redirection ; rupture inchangée. q28 B, #2043, #2045, #2245 se construisent pendant l'attente de 1.3.13. q29 autrement (« Sentry est déjà en prod ») : les fuites de #2309 courent ; couper aussi variables locales et corps de requête, posé en ask. q30 C (« arrête avec ton registre, j'ai 5 utilisateurs en prod au max ») : pas d'extension de l'entrée du registre au canal du referrer, ni de pas de plus au contrôle GA4 ; pas d'entrée ni de purge pour Sentry. q31 B, QA lance une fois, sur la tête de la release à la fin de l'étape 4, les tests d'écran que ni ci-fast ni les builders ne lancent (#2223, #2225, #2234, #2226), hors des trois essais.
Grill 2026-10-07 (Director) : q32 B, la PR « toucher » de #2226 se fusionne sur la vidéo simulée et les tests ; ton toucher sur iPhone rejoint tes vérifications après déploiement, un échec devient un correctif d'une release suivante. q33 autrement (« si tu m'apportes le bon niveau de preuve à chaque PR, ça devrait aller plus vite ») : chaque PR de la release ouvre sur la preuve adaptée à sa nature, suffisante pour décider : test seul (verdict QA rouge avant / vert après, tests existants intacts, commit), déplacement pur (les deux contrôles de q24), changement visible (vidéo ou captures avant/après), refactor (diff du test de caractérisation, seuls les écarts convenus bougent), doc (chaque affirmation cite path:line) ; tu ne lis le diff que si la preuve ne tranche pas ou si tu le demandes.
Grill 2026-10-07 (Director) : q10 B, #2226 : si le cadenas d'une posture verrouillée se comporte mal au toucher, le builder applique sans aller-retour le repli de Design (plus de cadenas, une ligne sous les pastilles qui explique le verrou : FR « Les focales indisponibles se déverrouillent quand les fondations sont solides. », EN "Unavailable focus stances unlock once the foundations are solid.") ; la PR dit lequel est livré. q29 B (vaut réponse à l'ask) : aucun texte d'écrivain chez Sentry ; #2309 coupe aussi variables locales et corps de requête (~2 lignes et un test) ; le diagnostic garde pile d'appels, messages et adresses.
Grill 2026-10-08 (Director) : q7 B, l'interrupteur « Afficher dans le texte » de #2016 reste où il est : première ligne du volet Entités, libellé visible, même place sur ordinateur et téléphone ; remplace « dans l'en-tête du volet » de la décision du 30/09 ; toute la ligne est cliquable (Design) ; reste le toast seulement si les soulignements étaient cachés (~5 lignes), avant #2045.
trace : `kind: bugfix` / `enabler`, pas de persona ni de north_star.
