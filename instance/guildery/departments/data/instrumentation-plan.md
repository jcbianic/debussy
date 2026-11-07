> **Remplacé le 2026-10-07 :** §1 et l'annexe (définition `activation-2nd-session`, requête v1) sont remplacés par `instance/guildery/departments/data/kpi-framework-v2.md` (étoile polaire `weekly-active-writers`). Le reste du plan (approche SQL d'abord, KPI voisins) tient.

# Data & Analytics — Plan d'instrumentation (ask 6bf0438acb)

2026-10-02 · Data · recherche + proposition, aucun code produit, aucun commit.
Base : checkout `inklyne` (`main`, lecture seule) + `bridge/meetings/2026-10-02/committee-1849.md`.

## 0. Ce qui a changé depuis le comité

- **#1965 est déjà fusionnée** (19:39Z, `release/1.3.10` → `main`). La baseline n'est donc plus une condition de fusion.
- **Le vrai « avant/après » est le déploiement en prod**, pas la fusion : `infra/scripts/ship.sh` tague puis déploie, et le dernier tag est `v1.3.9` [INFÉRENCE : prod = v1.3.9]. La baseline reste faisable, et sans course, parce qu'elle se calcule sur des données déjà en base (§5).
- **Exposition : 3 utilisateurs actifs.** Aucune mesure ne détectera un effet de 1.3.10 de façon significative avant des mois. La baseline sera descriptive (effectifs, pas de pourcentages seuls).

## 1. Définition de `activation-2nd-session` (remplacée par `weekly-active-writers`, v2)

Source : `inklyne/.debussy/strategy/vision.md` § North Star — « revenir faire un 2e exercice guidé ou une 2e session d'écriture **≤ 7 j après l'inscription**, un 3e ≤ 30 j ».

| Terme | Définition opérationnelle proposée (v1) |
|---|---|
| Population | Comptes `auth.user` créés dans la cohorte (semaine ISO d'inscription), `is_admin = false`, `deleted_at IS NULL`. Cohorte « mûre » : inscrite depuis ≥ 7 j (≥ 30 j pour le 3e passage). |
| Session qualifiante | Ligne `sessions.session` avec frappe réelle ou travail d'édition : `words_written − words_pasted > 0` OU `words_deleted > 0` OU paragraphes supprimés/édités/déplacés > 0 (le prédicat `Session.has_activity_expr()` du produit). Écarte les sessions vides auto-abandonnées et le collé seul. |
| Passage | Un **jour calendaire UTC** avec ≥ 1 session qualifiante. Une session scindée en deux (pause, fin/reprise) ne compte donc qu'une fois. |
| **Étoile polaire** | Part des inscrits mûrs avec **≥ 2 passages dans les 7 j** après `created_at`. |
| Indicateurs associés | « A écrit ≤ 7 j » (≥ 1 passage) ; « 3e passage ≤ 30 j » (≥ 3 passages). Le premier isole la fuite avant tout (jamais commencé), le second la rétention. |

Limites assumées : fuseau UTC (les écrivains FR sont à +1/+2 h) ; un exercice guidé n'est compté que s'il a produit une session d'écriture [INFÉRENCE : l'exercice s'écrit dans l'éditeur, qui démarre la session à la frappe — `NodeEditor.client.vue:587-634`, à confirmer sur un compte de test] ; lire un retour du coach ou ouvrir la carte « reprendre » sans écrire ne compte pas.

## 2. Ce que le produit stocke déjà

| Besoin | Source en base | État |
|---|---|---|
| Date d'inscription | `auth.user.created_at` | ✅ |
| Exclure admin / supprimés | `auth.user.is_admin`, `deleted_at` | ✅ (comptes purgés après le délai : disparus, `sessions` en cascade → léger biais de survie) |
| Sessions d'écriture datées | `sessions.session` (`started_at`, `ended_at`, mots, paragraphes) ; démarrage automatique à la frappe ; sessions vides **gardées** en `discarded`, donc filtrables | ✅ |
| Lectures du coach | `ai_usage.ai_usage_log` (`feature_type = prima_lectio_analysis`, `created_at`), `coach_analysis` | ✅ (pas dans la définition v1) |
| Exercices guidés | `training.training_exercise` : `status` + `created_at/updated_at` seulement, pas de date de fin | ⚠️ pas de date fiable |
| Connexions | `auth.refresh_token` (`family_created_at` = login ; `created_at` = aussi rotations) | ⚠️ sens ambigu, nettoyage possible |
| Clic sur la carte « reprendre » (P-01), temps par écran, canal d'acquisition | rien | ❌ |
| Événements métier | bus `app/core/events.py` (`UserSignedUp`, `SessionCompleted`, `TrainingExerciseSubmitted`, `PrimaLectioAnalysisCompleted`…), **non persisté** (pas d'outbox) | ⚠️ point d'ancrage idéal |
| Pistes existantes | `/admin/engagement` et `/admin/feature-adoption` : utilisateurs distincts par fenêtre glissante, **sans cohorte d'inscription, sans filtre sessions vides ni admin** | ❌ ne répondent pas |
| Tiers | GA4 + pixel Reddit : pages publiques seulement (`APP_ONLY_ROUTE_REGEX` exclut `/app`), derrière bannière de consentement ; Sentry (erreurs) ; `/telemetry/client-events` → logs | ❌ aveugles dans l'app |

**Trous réels** : pas de date d'exercice, pas d'événement « reprise », pas de canal d'acquisition (`referred_by_user_id` seul), pas d'horodatage de release en base, pas d'accès prod pour Data (aucun DSN dans `guildery.conf` ; les DB `live_*` du port 5334 sont des données de stack, pas de prod).

## 3. Comparaison des approches

| | A. SQL sur tables existantes | B. Table `product_event` maison | C. PostHog + consentement | D. Autres |
|---|---|---|---|---|
| Vie privée | Aucun nouveau traitement ; sortie = effectifs agrégés, jamais d'id | Nouveau traitement 1re partie, `user_id` en cascade (comme `sessions`), liste blanche de noms, aucun texte libre ; **Security valide** | Id utilisateur chez un tiers, sous-traitant à ajouter à `/privacy`, bannière à étendre ; contredit #2009 (retirer les tiers des routes sensibles) | Logs/Sentry : rétention floue, risque de fuite ; Plausible/Umami : sans compte, pas de rétention |
| Coût | 0 € infra | 0 € infra, ~1 table | Offre gratuite cloud [À VÉRIFIER], surtout CSP + consentement + page vie privée | — |
| Effort | **S** : 1 requête (validée, annexe) | **M** : migration + abonnés au bus + purge + tests, 1 PR ≤ 400 l. | **L** : SDK, consentement dans `/app`, CSP, privacy, DPA | Snapshot hebdo auto = S (si accès prod) |
| Fiabilité | Exhaustif, **rétroactif**, immunisé contre bloqueurs | Exhaustif dès le déploiement, pas rétroactif | **Sous-compte** : seuls les consentants, bloqueurs de pub ; biaise l'étoile polaire | Faible |
| Répond à la définition v1 ? | Oui | Oui, + reprise / écrans | Oui, partiellement | Non |

Lecture : une étoile polaire doit être **exhaustive**, donc 1re partie et sans consentement (elle dérive de données déjà conservées pour le service). PostHog n'ajoute rien à 3 utilisateurs et coûte un tiers.

## 4. Autres KPI non mesurés

| KPI (dépt) | Source existante | Instrumentation minimale | Taille | Bon marché ? |
|---|---|---|---|---|
| Tokens / release, tokens / run (Ops, AIR) | `runtime/sessions/*.json` (`cost_usd`, modèle, rôle, dates) ; `runtime/logs/*.json` (`usage` en tokens) | Champ `release:` par session (déjà demandé à AIR) + script d'agrégation | S | **Oui** |
| Minutes du Directeur (Ops) | 149 fichiers horodatés `bridge/inbox/processed`, journal « Director answered » | Proxy : regrouper les horodatages (écart > 10 min = nouvelle séquence) par release. Étiqueté « proxy », pas « minutes mesurées » | S | **Oui** |
| Uptime, MTTR, taux de succès de déploiement (DevOps) | rien (CI distante ne prouve rien ; `health-check.sh` manuel) | Timer systemd : `curl /health` prod chaque minute → CSV ; MTTR = durée des séries d'échecs ; ligne de registre ajoutée par `ship.sh` (version, durée, ok/ko) | S + S (le 2e touche le dépôt produit) | **Oui** (la sonde dépend de l'hôte Guildery : suffisant en v1) |
| Temps de revue par écran (Design) | GitHub : label `pr:ready-for-review` → approbation/fusion, via `gh` | Délai écoulé par PR d'écran + tours de revue. Minutes réelles du Directeur : non mesurables | S | **Oui** (proxy) |
| Activation depuis l'acquisition (Marketing) | rien (`referred_by_user_id` seul ; attribution Reddit sous consentement, non stockée sur le compte) | Part de parrainés par SQL (gratuit). Un `signup_channel` (enum grossier) demande migration + front + Security | M | **Non**, et sans objet tant que #2006/#2007 bloquent la dépense ; à faire après #2009 |
| Signaux de la console (intégrité, Data) | `bin/console:559` `events(limit=200)` | Correctif déjà confié au gouverneur ; Data ajoute un contrôle console-vs-journal complet | S | **Oui** |
| Temps par écran côté écrivain (si c'est le sens voulu) | rien | `screen_view` + durée dans `product_event` (§3-B) | M | Non |

Ambiguïté à lever : « temps par écran » est lu ici comme le KPI Design du roster (temps de revue). Si Design veut le temps passé par l'écrivain, c'est la ligne la plus chère.

## 5. Recommandation

**Pas de PostHog. Étape 1 = A (SQL), étape 2 = proxys gratuits, étape 3 = B seulement si une question résiste au SQL.**

| Étape | Contenu | Taille |
|---|---|---|
| 1. Baseline étoile polaire | Exécuter la requête de l'annexe sur la prod en lecture seule ; archiver les 6 colonnes agrégées dans `instance/guildery/departments/data/north-star-baseline.md` avec leur date d'exécution ; noter la date de déploiement D de 1.3.10 (publication de la release GitHub) | **S** : ~½ j Data + ~10 min Directeur (accès) |
| 2. KPI bon marché | Tokens/release, proxy minutes Directeur, sonde `/health`, délais de revue, contrôle console | S chacun, en lot ~1 j |
| 3. `product_event` | Seulement : clic carte « reprendre » (P-01), `screen_view`, date d'exercice. Table minimale, noms en liste blanche, cascade à la suppression de compte, abonnés au bus existant | **M** (1 PR ≤ 400 l.), après l'audit Security ; à inscrire dans une mineure, pas dans le patch 1.3.11 « fiabilité » |

**Baseline avant #1965 ? Plus la bonne question.** #1965 est fusionnée ; la baseline reste faisable parce que les cohortes inscrites avant D sont déjà en base. Conditions :
1. L'accès prod en lecture (ask ci-dessous).
2. Consigner D ; les inscrits de [D − 7 j, D] chevauchent le changement et sont exclus de l'« avant ».
3. Exposition minuscule : publier effectifs bruts (ex. « 1 sur 3 »), jamais un % seul ; cohortes agrégées, pas de lignes par compte dans `bridge/`.
4. Effet de 1.3.10 lisible au plus tôt D + 7 j (passage 2), D + 30 j (passage 3).
5. Ce que la requête ne voit pas : l'usage de la carte « reprendre » (étape 3).

Norme : toute revendication `north_star:` cite la requête v2 (`instance/guildery/departments/data/kpi-framework-v2.md`) comme source, sinon « non mesurée » (comité, norme Data).

## 6. Décision réelle restante — proposition d'ask (à ne pas inscrire sans le Directeur)

> **Accès lecture seule à la base de prod pour mesurer l'étoile polaire**
> Data n'a aucun accès à la prod ; la baseline et la mesure suivie en dépendent. Les données restent chez nous, aucun tiers.
> - **A) Le Directeur lance la requête à la main** (`BEGIN READ ONLY` sur le VPS) et colle les 6 colonnes agrégées dans l'inbox. ~10 min, baseline tout de suite, refait à la demande. *Recommandé.*
> - **B) Rôle Postgres lecture seule** (colonnes de `auth.user` et `sessions.session` nécessaires) + tunnel, pour un job hebdomadaire Guildery. Automatique, mais un secret de plus à garder hors md et une surface d'accès prod : S–M côté DevOps, après 1.3.11.
> - Écarté : restaurer un dump (`database.sh dump-remote`) sur l'hôte Guildery. Il contient e-mails et noms, contre la règle de vie privée.

## Annexe — requête v1 (validée)

Syntaxe et schéma vérifiés en lecture seule sur `live_1_3_11` et `live_1_4_0` (données de stack, 0 cohorte mûre). Logique vérifiée sur une base jetable avec 6 comptes synthétiques (2e passage le même jour, à J+10, collé seul, admin, immature) : 3 / 1 / 1 attendus, obtenus. Base jetable supprimée. **Non exécutée sur la prod.**

```sql
BEGIN READ ONLY;
WITH cohort AS (
  SELECT id, created_at AS signup_at, date_trunc('week', created_at)::date AS cohort_week
  FROM auth."user" WHERE NOT is_admin AND deleted_at IS NULL
),
active_days AS (            -- un « passage » = un jour UTC avec >= 1 session qualifiante
  SELECT c.id, (s.started_at AT TIME ZONE 'UTC')::date AS d, MIN(s.started_at) AS first_at
  FROM cohort c JOIN sessions.session s ON s.user_id = c.id
  WHERE s.started_at >= c.signup_at AND s.started_at < c.signup_at + interval '30 days'
    AND ( COALESCE(s.words_written,0) - COALESCE(s.words_pasted,0) > 0
       OR COALESCE(s.words_deleted,0) > 0
       OR COALESCE(s.paragraphs_deleted,0) + COALESCE(s.paragraphs_edited,0)
          + COALESCE(s.paragraphs_moved,0) > 0 )
  GROUP BY c.id, 2
),
per_user AS (
  SELECT c.id, c.cohort_week, c.signup_at,
         COUNT(a.d) FILTER (WHERE a.first_at < c.signup_at + interval '7 days') AS days_7d,
         COUNT(a.d) AS days_30d
  FROM cohort c LEFT JOIN active_days a ON a.id = c.id
  GROUP BY c.id, c.cohort_week, c.signup_at
)
SELECT cohort_week,
  COUNT(*) FILTER (WHERE signup_at <= now() - interval '7 days')                    AS signups_mature_7d,
  COUNT(*) FILTER (WHERE signup_at <= now() - interval '7 days' AND days_7d >= 1)   AS wrote_7d,
  COUNT(*) FILTER (WHERE signup_at <= now() - interval '7 days' AND days_7d >= 2)   AS second_pass_7d,
  COUNT(*) FILTER (WHERE signup_at <= now() - interval '30 days')                   AS signups_mature_30d,
  COUNT(*) FILTER (WHERE signup_at <= now() - interval '30 days' AND days_30d >= 3) AS third_pass_30d
FROM per_user GROUP BY 1 ORDER BY 1;
ROLLBACK;
```

## Résumé

1. **Définition** (v1, remplacée le 2026-10-07 par `instance/guildery/departments/data/kpi-framework-v2.md`) : étoile polaire = part des inscrits mûrs (hors admin/supprimés) avec ≥ 2 jours UTC d'écriture qualifiante dans les 7 j ; 3e passage ≤ 30 j en indicateur associé. La v2 : écrivains actifs hebdo, ≥ 5 min d'écriture dans la semaine ISO (Paris) ; l'activation devient l'indicateur d'entrée.
2. **Le produit stocke déjà l'essentiel** (`auth.user.created_at`, `sessions.session`) ; les trous sont la reprise (P-01), la date d'exercice, le canal d'acquisition, l'accès prod pour Data.
3. **Approche** : SQL d'abord (S, exhaustif, rétroactif, sans tiers) ; table `product_event` maison (M) seulement si le SQL ne suffit pas ; PostHog écarté (tiers, consentement, sous-compte).
4. **KPI voisins** : tokens/release, proxy minutes Directeur, sonde `/health`/MTTR, délais de revue et contrôle console sont bon marché (S) ; l'activation depuis l'acquisition et le temps par écran écrivain ne le sont pas.
5. **Baseline** : #1965 est déjà fusionnée, mais 1.3.10 n'est pas déployée, donc une baseline reste faisable (S) dès qu'on a l'accès prod. Ask proposé : A, le Directeur lance la requête à la main. Avec 3 utilisateurs, elle sera descriptive, pas significative.
