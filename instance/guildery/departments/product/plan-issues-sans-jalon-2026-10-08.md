# Plan des issues sans jalon — inklyne, 2026-10-08

Product, à la demande du Director (fil dept-product-20261008-203140). 226 issues ouvertes sans jalon au 2026-10-08 20:40 Paris ; chacune est rangée une fois ci-dessous. Taille : S/M/L d'après `effort:*`.

Rien n'a bougé sur GitHub : un jalon ne se pose qu'au cadrage de sa release (L2). Ce plan est la proposition ; ta réponse dit comment l'appliquer.

Jalons ouverts : 1.3.14 (gelée, 46 ouvertes), 1.3.15 (cadrage en cours, 14), 1.4.0 (15, grill). 1.3.10 à 1.3.13 : 0 ouverte, à clore.

Renumérotation (Director 2026-10-12) : le relevé « 1.4.0 » est devenu 1.5.0 ; « Première semaine », ex-1.5.0, devient 1.6.0 ; 1.4.0 est le rebranding. Le texte ci-dessous suit les nouveaux numéros ; la ligne ci-dessus garde ceux du 2026-10-08.

## 1. Déjà livrées, à fermer (29)
Livrées par le lot auto du 2026-10-05, dans main depuis le 7 octobre (PR #2208). La fusion du lot n'a pas fermé leurs issues. Rien à planifier : à fermer (gouverneur).

- #2171 (?) test(frontend): speed up the slowest vitest files, third pass
- #2170 (?) test(frontend): order-dependent tests in frontend/tests/components
- #2154 (?) test(backend): order-dependent tests in backend/tests/circles
- #2151 (?) test(frontend): order-dependent tests in frontend/tests/sessions
- #2141 (?) test(backend): order-dependent tests in backend/tests/projects
- #2138 (?) test(backend): cover the reachable core gaps with behaviour tests
- #2135 (?) test(backend): cover the reachable api/writer_profile gaps with behaviour tests
- #2133 (?) test(backend): cover the reachable api/import_export gaps with behaviour tests
- #2131 (?) test(backend): cover the reachable api/digests gaps with behaviour tests
- #2129 (?) test(backend): cover the reachable api/sharing gaps with behaviour tests
- #2127 (?) test(backend): raise coverage of api/annotations with behaviour tests
- #2124 (?) test(backend): raise coverage of api/projects with behaviour tests
- #2121 (?) test(backend): raise coverage of api/reviews with behaviour tests
- #2119 (?) test(backend): raise coverage of api/stories with behaviour tests
- #2115 (?) test(backend): raise coverage of api/circles with behaviour tests
- #2113 (?) test(backend): raise coverage of api/notifications with behaviour tests
- #2111 (?) test(frontend): speed up the slowest vitest files (2nd pass)
- #2109 (?) test(frontend): order-dependent tests in frontend/tests/pages
- #2107 (?) test(backend): raise coverage of api/sessions with behaviour tests
- #2104 (?) test(backend): cut the slowest pytest files, second pass
- #2102 (?) test(components): remove order dependence between frontend/tests/components specs
- #2100 (?) test(backend): raise coverage of api/gamification with behaviour tests
- #2094 (?) test(frontend): cut the slowest vitest files without dropping assertions (auto)
- #2091 (?) test(commitments): raise backend coverage of api/commitments (auto)
- #2089 (?) test(vitest): carry the #2039 worker-reuse reset onto the auto branch
- #2086 (?) test(frontend): order-dependent tests in frontend/tests/composables
- #2083 (?) test(backend): cut the slowest pytest tests without dropping assertions (auto)
- #2080 (?) test(reminders): raise backend coverage of api/reminders (auto)
- #1148 (S) test(screens-mock): consolidate duplicated collectionProject/storyList fixtures into scenarios/

## 2. Dans le lot auto en cours, auto/2026-10-12 (27)
Lot de livraison, sans jalon par construction : elles partent avec le lot.

- #2338 (?) auto: frontend-coverage — monter la couverture d'un septième module du frontend
- #2336 (?) auto: factoriser les composants du frontend et retirer le code mort (5e passe)
- #2334 (?) auto backend-layers : retirer une arête interdite de backend/.importlinter par inversion (5e passe)
- #2332 (?) auto: test-factorisation (3) — autant de tests avec moins de lignes
- #2329 (?) test(flake): trouver et corriger la cause d'un test instable de ci-fast (routine auto flake) — PR #2331 ouverte, chemin protégé : ta fusion
- #2328 (?) auto(free-test-issue): fermer une issue de test hors release (départ : #1544)
- #2326 (?) auto(yarn-test-wallclock): temps horloge de yarn test, transformation, setup et queue de l'ordonnancement — rouverte (ask 5fa078daba A), attend une machine calme
- #2324 (?) auto: frontend-coverage — monter la couverture d'un sixième module du frontend
- #2320 (?) auto: factoriser les composants du frontend et retirer le code mort (4e passe)
- #2319 (?) auto: factoriser les composants du frontend et retirer le code mort (4e passe) — pas de PR, 4e passe en file
- #2316 (?) auto backend-layers : retirer une arête interdite de backend/.importlinter par inversion
- #2313 (?) auto: factoriser les composants du frontend (fusions de doublons) et retirer le code mort, 3e passe
- #2303 (?) auto: faire respecter les couches du backend (3) — une autre arête de .importlinter
- #2301 (?) auto: factoriser les composants du frontend (fusions de doublons) et retirer le code mort, 2e passe
- #2299 (?) auto: faire respecter les couches du backend (2) — une autre arête de .importlinter
- #2290 (?) auto: factoriser les composants du frontend et retirer le code mort
- #2289 (?) auto: faire respecter les couches du backend (moins d'arêtes tolérées dans .importlinter)
- #2286 (?) auto: frontend-coverage — monter la couverture d'un cinquième module du frontend
- #2283 (?) auto: frontend-coverage — monter la couverture d'un quatrième module du frontend
- #2281 (?) auto: test-factorisation (2) — autant de tests avec moins de lignes
- #2278 (?) auto: frontend-coverage — monter la couverture d'un troisième module du frontend
- #2275 (?) auto: frontend-coverage — monter la couverture d'un autre module du frontend
- #2273 (?) auto: yarn-test-wallclock — réduire le temps horloge de yarn test
- #2271 (?) auto: frontend-coverage — monter la couverture d'un module du frontend
- #2247 (?) auto: test-factorisation — autant de tests avec moins de lignes
- #2097 (?) test(backend): order-dependent tests in backend/tests/api
- #1544 (S) chore(e2e): fix the stale "wizard initial-content step" screens spec — fermée par la PR #2330 du lot

## 3. Lot deps suivant (2)
Les montées de version retirées du lot deps/2026-10 : le prochain lot deps les reprend, pas une release.

- #2193 (?) chore(deps): @tiptap 3.30.6 → 3.31.4 and @nuxt/ui 4.11.0 → 4.11.2 withdrawn — tiptap 3.31.4 skips input rules — retirée du lot deps/2026-10 (règles de saisie sautées)
- #2191 (?) chore(deps): sqlmodel 0.0.42 → 0.0.47 withdrawn — datetime fields become UTC-aware — retirée du lot deps/2026-10 (53 échecs, dates UTC)

## 4. Piste DevOps, hors release (8)
Infra et déploiement sur main, hors jalon (règle L2 pour #1405).

- #2294 (L) chore(ship): build and push prod images on the Guildery host (ghcr, Scaleway Secret Manager), deploy stays the Director's — PR #2295
- #2181 (?) chore(infra): make deploy asks only one yes/no gate before the VPS (tag-driven version, committed notes) — PR #2185
- #1966 (S) fix(infra): stop recreating the prod db container on every deploy — PR #1967
- #1842 (?) 🔴 main post-merge checks failing — géré par le bot post-merge, se ferme seul au prochain vert
- #1727 (M) chore(infra): external uptime monitor on /health/ready and bounded, deploy-surviving production logs — guide UptimeRobot donné le 2026-10-08, attend tes sondes
- #1405 (M) chore(infra): drill de restauration depuis la copie offsite (backups en service) — L2 : piste DevOps hors release
- #1201 (S) infra(render): staging Postgres free-tier expires from inactivity — deployment breaks even after env vars are fixed — staging Render : à vérifier, peut-être caduque
- #939 (S) fix(deploy): réparer le déploiement staging Render (render.yaml désynchronisé des variables prod requises) — staging Render : à vérifier, peut-être caduque

## 5. Piste Marketing, hors release (4)
Rien de payant avant le rebranding (1.4.0) en prod (Director 2026-10-12), tenu : la pub payante part le 18 ou le 19/10 (Director 2026-10-17, ask 8e8d6cedb8), avant 1.6.0 ; q20 C (attendre « Première semaine ») ne tient plus. #2007, #1791 et #1792 : la liste de lancement de Marketing (ce qui est au Director avant la première dépense).

- #2006 (S) docs(marketing): Reddit ad headline research — AI that never writes for you + proof of authorship — PR #2007
- #1792 (S) chore(legal): legal review of Reddit Ads disclosures in CGU/CGV/privacy/legal pages — sans porteur
- #1791 (S) chore(marketing): verify Reddit CAPI/Pixel integration against a live Reddit Ads account
- #1568 (S) content: add hero illustration to write-your-memoir article

## 6. Après 1.5.0 : correctif 1.5.x (2)
Leur code n'est que dans 1.5.0 (ex-1.4.0) ; elles ne peuvent pas entrer dans un patch 1.3.x / 1.4.x.

- #2206 (?) Journey : la ligne « mots saisis » du propriétaire et celle du relevé public peuvent diverger (sessions écartées) — code de 1.5.0, absent de main
- #2199 (S) fix(sharing): useJourneyRecord.loadPreview lets an older response land after a newer call — code de 1.5.0, absent de main

## 7. Patch suivant 1.3.15 : vieux bugs (10)
Règle « bugs puis refactors » (L2). Hors de la direction de 1.3.15 (suites des releases récentes) : je ne l'étire pas. Patch à part, à cadrer quand 1.3.15 est partie.

- #1985 (S) fix(dx): useSoftPaywall.reader-tier.spec.ts fails on release/1.3.12 (loadCurrentProfile is not a function) — vue sur release/1.3.12 (livrée) : à vérifier, sans doute caduque
- #1886 (S) fix(core): advisory-lock UNSUPPORTED outcome swallows transient Postgres errors, not just non-Postgres engines
- #1810 (S) Writer-profile sources list silently truncates past 100 projects
- #1809 (S) Append-only toggle stays stranded on the failed value when its PATCH fails
- #1798 (S) fix(gamification): le badge WORDS_10000 compte les mots collés
- #1769 (M) fix(editor): project a multi-paragraph reader comment onto the live-editor margin without truncating it
- #1692 (S) Lower checkOutdatedBuildInterval so stale clients notice a release sooner
- #1667 (S) fix(coach): reading-stance state races and fragile stance reads
- #1222 (S) enhance(sessions): tick() discards real activity on a rejected story_id; snapshot guard is bind-time-only
- #870 (S) a11y: allow pinch-zoom on the app shell (meta-viewport zoom-lock) — a11y, petite

## 8. Une décision d'abord (9)
Pas planifiables tant qu'elles ne sont pas tranchées (par toi, ou par Product quand c'est à lui).

- #2137 (?) import_export: empty heading becomes an empty story on unattended import; archived node exports its active children — attend ta décision sur deux comportements
- #1603 (S) Revoir le seuil d'inactivité de 5 min : réfléchir n'est pas être inactif — touche la définition de l'étoile polaire (≥ 5 min d'écriture) : avec Data
- #1518 (S) investigation(stories): should accept_extracted_scenes honour the maturation lock?
- #1447 (S) Decide: Node.shareable vs live-membership reads before owner-created shares
- #1416 (M) docs(projects): trancher le vocabulaire « pièce » — nœud de pièce ou nœud de contenu ?
- #1341 (S) investigate: rethink the sidebar "More" disclosure's flat 6-item grouping
- #1145 (S) product(sharing): consider masking pending-invitee email on the always-visible rail card
- #1018 (S) Session nature: user override at review time
- #998 (S) Decide whether dropped stories count in the projects-card story total

## 9a. 1.6.0 « Première semaine » (A1) : le noyau (5)
Direction validée le 2026-10-08 (L2 § v1.6.0, ex-1.5.0). Jalon créé à son cadrage, après 1.5.0.

- #1849 (S) feat(training): give the home page an entry point for a visitor with no project underway
- #1848 (M) feat(coach): let an anonymous /write session sample one Prima Lectio reading — PR #1869 ancienne, à reprendre ou refaire
- #1186 (M) feat(training): relay the Atelier promise — landing CTA into the catalog, Home continue-card, onboarding first step
- #1183 (M) enhance(training): catalog legibility — durations, outcomes, skills on cards, tier legend, suggested-next feeds the featured slot
- #1574 (M) enhance(training): revisiter les hypothèses de la Machine à contes — portée des exercices, critères progressifs, univers partagé, orientation

## 9b. 1.6.0 : candidats au cadrage (14)
Atelier et retour dans la semaine ; le cadrage en garde ce qui sert le visiteur → 1er exercice → retour.

- #1773 (M) feat(training): waitlist signup on beta training tracks
- #1771 (M) feat(training): add "Continue on my manuscript" — reset a training run in place without losing the manuscript
- #1564 (S) chore(training,articles): follow-ups from #1561 — stale beta-gate copy, nav discoverability, memoir article SEO
- #1369 (M) feat(training): auto-enroll and beta-gate UX for training tracks arriving from article CTAs
- #1316 (M) feat(training): reprendre un run abandonné (abandoned → active)
- #1185 (M) feat(training): graduation celebration — journey recap, badge surfacing, completion as an event
- #1182 (M) feat(training): assembled-story read view for continuous runs; drop "next piece" from the run recueil
- #1181 (M) feat(training): one-tap review request via AgentTask instead of copy-prompt
- #877 (M) design(onboarding): redesign the onboarding page
- #856 (L) spike(journal): opt-in bridge from weekly goal to commitments
- #855 (S) feat(journal): reminders widget on the collection dashboard
- #699 (S) [training] Let writers quit / delete a training run
- #421 (L) journal: unifier streak, objectif hebdo et commitments — inclut le KPI de séries (ex-#255) et le rappel de protection (ex-#217)
- #303 (S) feat(dashboard): journal companion CTA when no journal project exists

## 9c. Atelier, après 1.6.0 (4)
Gros ou hors du chemin du nouveau venu.

- #1722 (M) Training forks: offer the untaken branch as an optional extra instead of a permanent exclusion
- #1295 (M) enhance(training): 4 cas de scénario pour op-ed et dialogue — la cérémonie sur les standalone restants
- #1187 (L) feat(training): classroom for dynamic runs — atlas and beats over agent-authored paths
- #981 (L) enhance(training): author entity blocks so every scenario seeds a starter world

## 10a. Mineure « Boucle coach » (A2) : le noyau (3)
Ce qui fait écrire plusieurs jours par semaine (feuille de route, horizon « Ensuite »), selon ce que la mesure montre.

- #1439 (M) feat(coach): historique des lectures navigable — accéder aux lettres passées et visualiser l'évolution
- #1438 (M) feat(coach): la worklist accumule — les points notés survivent aux lectures, vue de tous les points non traités
- #1100 (L) feat(coach): user-fillable writing worklist (author your own to-dos, not just triage AI suggestions)

## 10b. Boucle coach : candidats (22)

- #2015 (?) feat(coach): observation pins: address top strengths server-side, unpin reserved to the writer
- #1984 (M) feat(projects): Resume should target the last-written chapter, not just the story
- #1977 (L) feat(sharing): readers suggest light corrections the writer reviews and applies — grill 1.3.11 q20 : mineure « boucle coach »
- #1633 (L) feat(coach): stance-differentiated action UI — per-scene/character/style editing workflow (reading stances phase 2)
- #1575 (S) enhance(reviews): passer au relecteur le cadre de l'exercice — scénario, position dans la piste, portée du mouvement
- #1519 (M) enhancement(stories): standing marker-replacement warning on every scenes accept
- #1517 (S) enhancement(ai_coach): offer the tier-3 similarity fallback to the annotations staleness ladder
- #1516 (S) feat(stories): report the clean accept path's silently-dropped scenes too
- #1515 (M) feat(stories): one-click re-run analysis entry point from the Scenes tab
- #1514 (M) agent_tasks: user-facing completion notification
- #1440 (S) feat(coach): fixer le rung à la première lecture via un modal obligatoire
- #1351 (S) enhance(coach): analysis-source ne sert toujours pas la lecture précédente au chemin MCP
- #1336 (M) feat(coach): marquer une note comme contexte de relecture — distinct de l'épinglage d'affichage — grill 1.3.11 q20 : mineure « boucle coach »
- #1291 (M) feat(coach): transformer une entrée de worklist en intention
- #1227 (L) feat(annotations): Phase 3 — project Prima Lectio action items onto the text
- #1001 (M) coach: retire useFramework's seed/movement registry and personalize guide copy per reading profile
- #947 (M) Interactive intent-refinement agent-task kind (chapter-by-chapter)
- #842 (L) agent_tasks: claim (in_progress) + user-facing completion notification
- #734 (L) Prima lectio: dedicated non-fiction dimension schema for essay types
- #723 (S) Server-side citation grounding for submitted reviews (anti-fabrication)
- #721 (M) Dedicated global AI-tasks view (inbox)
- #616 (S) coach: prompt trial users to subscribe when global credits are exhausted

## 11. Suite du relevé et certification (A4), après 1.5.0 en prod (9)
Hors 1.5.0 (L2) ; certification hors carte tant que la mesure n'existe pas.

- #2291 (L) refactor(stories): give every scene and beat marker a stable id (migration), so a scene survives the loss of its anchor paragraph — migration, sortie de 1.5.0 au grill q2 : une mineure
- #1918 (L) feat(sharing): public Writing Journey record with a text check
- #1914 (S) feat(sharing): publish a Writing Journey record under a new link
- #1912 (M) feat(sharing): mark the excerpt's language on the public Writing Journey record
- #1029 (L) feat(certification): Phase 4 — cadence screening (DPIA-gated) + C2PA interop
- #1028 (M) feat(certification): Phase 3 — public excerpt verification (fingerprint matching)
- #1027 (L) feat(certification): Phase 2 — signed certificate issuance + public registry
- #1026 (L) feat(certification): Phase 1 — certified writing mode + session↔paragraph attribution
- #958 (M) sessions: visibility-aware public session detail (shared links for non-owners)

## 12. Dette : réserve du solde P3 (41)
Pas de release à elles : chaque cadrage en tire avec Tech au moins autant que sa revue en ouvre (règle de dette neutre, L2), dans les zones qu'il touche, les plus anciennes d'abord.

- #2106 (S) perf(backend): lazy-import pydantic_ai/anthropic so app.main imports faster per process
- #2085 (M) refactor(backend): build the FastAPI app through a factory so tests stop reloading app.main
- #2056 (?) refactor(analytics): one table of public pages with flags, instead of four hand-kept lists — candidat Tech pour le solde P3 de 1.5.0
- #2021 (?) test(e2e): shared buildReadingPayload for the reading fixtures
- #1929 (S) test(backend): raise coverage headroom from 97.43% to ≥ 97.50% (next targets after #1922)
- #1895 (S) test(auth): build the account-deletion test limiter from the production limit
- #1855 (M) chore(e2e-live): assert on testids instead of translated copy, and drop the remaining fixed sleeps
- #1854 (M) refactor(e2e-live): lift the copy-pasted arrangement code into shared helpers
- #1853 (M) refactor(training): consolidate the training e2e-live journeys into four files with shared helpers
- #1837 (S) feat(sharing): publish ManuscriptShareGranted on the email-invite-accept path too
- #1827 (M) chore(projects): typer repositories_node.py et le remettre dans le scope pyright (29 erreurs)
- #1825 (M) enhance(projects): flip GET /projects to owned-only by default, opt in to the shared-projects union
- #1768 (S) refactor(training): split frontend/app/pages/app/training/index.vue (crossed the 500-line advisory ceiling)
- #1756 (M) enhancement(training): make per-run volume on the Atelier list cheap to compute
- #1744 (S) Drop the three dead version-tracking columns (contract step, v1.3.5+) — migration (étape contrat), hors patch
- #1671 (S) investigation(dx): metrics ledger silently stopped gating tags — no v1.3.x row was ever frozen
- #1664 (M) refactor(circles): harden round-advance concurrency seams
- #1612 (M) refactor(emails): transactional email should not ride the request's post-commit drain
- #1606 (M) Bufferiser les compteurs cinétiques pendant qu'une session est en pause
- #1584 (M) refactor(journal): align entries on the piece abstraction, drop the year/month containers
- #1583 (épopée) refactor(sharing): adosser le partage au versionnage du manuscrit
- #1434 (M) chore(db): align the 29 naive-TIMESTAMP tables with the aware TimeStampMixin (follow-up to the test-parity fix)
- #1413 (M) refactor(frontend): consolidate the 8 hand-rolled window keydown listeners behind one shortcut registry
- #1372 (M) refactor(stories): serve progress_percentage from the backend, delete the five frontend computations — candidat Tech pour le solde P3 de 1.5.0
- #1313 (L) refactor(frontend): résorber la dérive de composition des templates — 24 fichiers .vue au-dessus du seuil
- #1296 (M) enhance(agent_tasks): généraliser la remise-par-tâche aux surfaces copy-prompt restantes
- #1271 (M) chore(agent-tasks): scope AgentTaskRead.briefing away from the browser
- #1239 (L) refactor: rename legacy document_id/document_title columns to node_id/node_title
- #1210 (S) test(sessions): add e2e-live coverage for cross-project session-start-with-story
- #1156 (L) refactor(projects): converge every project-scoped access decision onto one guard — priorité haute, sécurité : à tirer en premier
- #1136 (M) enhance(entities): make the network graph readable at scale — nodes pile on the frame, labels collide
- #871 (M) a11y: sweep off-surface `text-white` on semantic fills → `text-inverted` (dark-mode AA)
- #852 (L) Invert the 3 tolerated projects → sessions/training/stories upward imports
- #843 (M) Unify the six "Ask your coach" copy-prompt CTAs into one component
- #834 (L) chore(app-map): trier le couplage cross-domaine backend (32 services → repos étrangers, 85 repos → tables étrangères)
- #832 (M) chore(app-map): trier les 48 endpoints sans appel frontend + 8 appels API non résolus statiquement
- #787 (M) refactor(frontend): decompose `breadcrumbs` in useAppBreadcrumb — CCN 53, the repo's most complex function
- #672 (L) Unify notes & documents under a block-typed NodeParagraph model
- #670 (S) Notes search: move term highlighting to the backend (ts_headline)
- #669 (S) Notes search: substring/infix matching (move off tsvector FTS)
- #235 (S) design-system: replace dark:bg-{semantic}/{opacity} overrides with semantic tint utilities

## 13. Hors carte tant que la mesure n'existe pas (20)
Feuille de route : on y revient quand les écrivains actifs hebdo sont lisibles.

- #1817 (M) "Oublier ce projet" — purge scoped to one excluded project
- #1706 (M) feat(projects): read-only handling on the periphery pages a member can reach by URL (sessions, journal, journey, story notes)
- #1551 (M) feat(editor): support paragraph locking on touch/coarse pointers
- #1545 (L) feat(import): import several files at once, one chapter per file
- #1342 (S) feat(circles): surface pending circle invitations somewhere in mobile navigation
- #1306 (L) Cercles d'écriture : les retours de relecture doivent être ancrés, comme les retours lecteurs d'un partage
- #1237 (M) feat(circles): no way for an author to withdraw/remove a submitted circle submission
- #1229 (L) feat(circles): anchored comments on circle submissions (unify the snapshot primitive first)
- #1179 (M) feat(entities): timeLabel badges on the Events tab + gate timeline load on projectTypeHasTimeline (residual from #1168)
- #1178 (S) feat(entities): mini story-time axis on the event fiche's Chronology tab
- #1169 (L) feat(entities): model causality between events (directed cause → consequence links)
- #1158 (L) feat(projects): read-only project mode, and claimed projects in the project list
- #1019 (M) Anonymous sessions: capture churn + kinetic buckets for nature parity
- #996 (M) Story status: refinement axis + persisted per-scene status (deferred)
- #995 (M) Story status increment 2: anti-staleness (nudge + activity-driven spotlight)
- #983 (M) feat(entities): "Both" threads mode on the timeline with cross-filtering
- #960 (M) feat(entities): manage timeline eras from the app UI
- #946 (L) Server-side Matière derivation for non-Claude users
- #795 (L) feat(notes): workspace tabs/dock — keep multiple notes open beside the editor (increment C)
- #221 (M) Notification preferences: per-type in-app and push control

## 14. Essai (1)

- #2186 (?) Essai : écran de chargement modernisé (plume SVG tracée à l'encre, CSS seul) — essai voulu sans jalon : entre par un cadrage s'il te plaît

## 15. Épopées : jamais de jalon (16)
Elles regroupent ; leurs issues filles se planifient.

- #961 (épopée) EPIC: Matière — feeding & consolidating the story bible
- #904 (épopée) epic(dx): stabilize the pre-existing broken/quarantined test suite
- #901 (épopée) EPIC: Performance & Web Vitals
- #900 (épopée) EPIC: Stories & projects content model
- #899 (épopée) EPIC: AI coach, reviews & agent tasks
- #898 (épopée) EPIC: Notifications & reminders
- #897 (épopée) EPIC: Circles & sharing
- #896 (épopée) EPIC: Journal & engagement systems
- #894 (épopée) EPIC: Backend architecture & complexity debt
- #893 (épopée) EPIC: Notes system consolidation
- #892 (épopée) EPIC: Security hardening remediation
- #889 (épopée) chore(app-map): trier les diagnostics app-map — contrat, navigation, couplage backend
- #679 (épopée) [training] Writing Training — curriculum-driven practice with rubric review (epic)
- #246 (épopée) Recherche globale accessible depuis le header
- #239 (épopée) feat: Quality Stack — static analysis, inventory & review skills for backend and frontend
- #212 (épopée) Accessibility: platform-wide audit and fixes
