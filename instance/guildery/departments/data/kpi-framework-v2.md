# Cadre KPI v2 : l'étoile polaire `weekly-active-writers`

2026-10-07 · Data · conversation `dept-data-20261007-001004`. Remplace la définition v1
`activation-2nd-session` (`instance/guildery/departments/data/instrumentation-plan.md` §1 et annexe), qui n'a
jamais été exécutée sur la prod.

Révision 2026-10-09 (Data, #2310) : les séances `discarded` sont exclues (§1, 2a, 2b, §3,
§4, §6), comme le produit les exclut. Aucune rupture de série : aucune requête v2 n'a encore
tourné sur la prod.

## 0. Décisions du Directeur (2026-10-07, console)

1. « Actif » = **a écrit** : une séance qualifiante. Lire le coach ou faire un exercice
   sans écrire ne compte pas.
2. Étoile polaire = **écrivains actifs hebdo**, avec un seuil d'**au moins 5 min
   d'écriture** dans la semaine. Indicateurs secondaires : écrivains ayant écrit
   **≥ 3 jours** dans la semaine, **minutes actives totales** par semaine.
3. Semaines et jours à l'**heure de Paris**.
4. La tâche couvre la mise à jour de la doc et de toutes les références à l'étoile
   polaire (§5), et le cadrage d'une évolution du tableau de bord admin (§6).

## 1. Définitions

| Terme | Définition opérationnelle (v2) |
|---|---|
| Écrivain | Compte `auth.user` avec `is_admin = false` et `deleted_at IS NULL`. |
| Séance qualifiante | Ligne `sessions.session` **hors statut `discarded`** qui passe le prédicat du produit `Session.has_activity_expr()` (`backend/app/api/sessions/models.py:210-227`) : mots tapés (`words_written − words_pasted`) > 0, ou mots supprimés > 0, ou paragraphes supprimés/édités/déplacés > 0. Le collé seul et les séances vides sont exclus. `discarded` (enum `sessions.session_status_enum`, migration `6ef6e0e928b0`) couvre « Ignorer la session », choisi par l'écrivain (« ne compteront pas dans vos engagements »), et la séance vide ignorée d'office (< 60 s, ni mot tapé ni churn : `sessions/services.py:662`, `sessions/classification.py:61`). Le produit l'exclut des engagements, des bilans et des jours de pratique (`commitments/repositories.py:32`, `digests/repositories.py:72`, `gamification/repositories_practice.py:82`) : l'étoile polaire ne compte pas ce que l'écrivain a retiré lui-même. Exclusion ajoutée le 2026-10-09 (#2310) ; le reste est inchangé depuis la v1. Aucune condition sur `ended_at` (voir *Limites connues*). |
| Minutes actives | `writing_duration_seconds` de la séance : le produit crédite le temps entre deux activités, plafonné à 5 min par écart (`sessions/services.py:450-463`, `WRITING_DURATION_GRACE_SECONDS`, `models.py:302`). Ce n'est pas `ended_at − started_at`. |
| Semaine | Semaine ISO, du lundi 00:00 au dimanche 24:00, **heure de Paris**. Une séance compte dans la semaine où elle **commence**. |
| Jour d'écriture | Date calendaire (heure de Paris) avec ≥ 1 séance qualifiante. |
| **Étoile polaire `weekly-active-writers`** | Nombre d'écrivains dont les séances qualifiantes de la semaine totalisent **≥ 5 min actives (300 s)**. Le seuil est un **cumul sur la semaine** et non une séance ≥ 5 min : un écrivain qui écrit 2 × 3 min est actif. Ce choix rend l'indicateur insensible au découpage des séances par le produit (pause, reprise). |
| Secondaire 1 : `active_3plus_days` | Parmi les écrivains actifs, ceux qui ont écrit **≥ 3 jours** dans la semaine. C'est un sous-ensemble de l'étoile polaire, qu'il qualifie : il mesure l'habitude, pas un afflux ponctuel. |
| Secondaire 2 : `minutes_total` | Minutes actives totales de la semaine, sur **toutes** les séances qualifiantes des écrivains (y compris ceux sous le seuil). |
| Intensité (par écrivain actif) | Minutes actives : médiane, min et max ; séances médianes ; jours d'écriture médians. Par séance d'un écrivain actif : durée active médiane. |
| Contrôle : `wrote_any` | Écrivains avec ≥ 1 séance qualifiante dans la semaine. L'écart `wrote_any − active_writers` = ceux qui ont écrit moins de 5 min : il montre ce que le seuil écarte. |
| Entrée : activation | Indicateur d'entrée conservé (l'ancienne étoile polaire) : par semaine d'inscription, inscrits mûrs, « a écrit ≤ 7 j », « 2e jour d'écriture ≤ 7 j », « 3e ≤ 30 j ». Les jours sont désormais comptés à l'heure de Paris (v1 : UTC). |

### Règles de publication (intégrité des métriques)

- On ne publie que des **semaines complètes**. La semaine en cours sort avec `complete = f`
  et ne se cite pas.
- **Effectifs bruts**, jamais un pourcentage seul. Les médianes sont toujours accompagnées
  du nombre d'écrivains et du min/max : avec 3 utilisateurs, une médiane désigne une seule
  personne.
- Tout chiffre cité donne sa requête (v2, ci-dessous) et sa date d'exécution.
- Une étiquette `north_star: weekly-active-writers` sans chiffre se lit « non mesurée ».

### Limites connues

- Les minutes actives dépendent du crédit de 5 min par écart. Des séances anciennes ont
  pu être surcréditées : l'admin dispose d'une liste de « séances suspectes » et d'une
  correction (`admin/services.py:559-`, `admin_sessions_repository.py:75-135`). Un
  recalcul massif serait donc une **rupture de série**, à consigner (§4).
- Un brouillon anonyme réclamé à l'inscription (`sessions/services.py:1050-1078`) compte
  dans la semaine où il a été écrit.
- Une séance à cheval sur deux semaines compte entièrement dans la semaine où elle commence.
- Comptes purgés après le délai de suppression : leurs séances disparaissent (cascade), ce
  qui produit un léger biais de survie sur les semaines anciennes.
- Une séance non close (`ended_at IS NULL`) compte si elle passe le prédicat, alors que le
  produit ne la compte dans les engagements, les bilans et les jours de pratique qu'une fois
  close (`commitments/repositories.py:31`, `digests/repositories.py:71`,
  `gamification/repositories_practice.py:81`). Sur une semaine complète, l'écart se limite
  aux séances restées ouvertes ; il n'est pas mesuré. Le calcul de #2310 suit 2a : pas de
  filtre sur `ended_at`.

## 2. Requêtes v2

Le Directeur les exécute sur la prod (ask 6de092c19b = A : pas de rôle ni de tunnel pour
Data). Elles sont en lecture seule et ne renvoient que des agrégats, jamais d'identifiant.
Il colle les deux tableaux dans la conversation ; Data les archive dans
`instance/guildery/departments/data/north-star-baseline.md` avec la date d'exécution.

### 2a. Étoile polaire et intensité, 12 dernières semaines

```sql
BEGIN READ ONLY;
SET LOCAL TIME ZONE 'Europe/Paris';  -- semaines ISO (lundi 00:00) et jours à l'heure de Paris
WITH writers AS (                    -- hors admin et comptes supprimés
  SELECT id FROM auth."user" WHERE NOT is_admin AND deleted_at IS NULL
),
weeks AS (                           -- les 12 dernières semaines, la courante incluse
  SELECT generate_series(date_trunc('week', now()) - interval '11 weeks',
                         date_trunc('week', now()), interval '1 week') AS week_start
),
qs AS (                              -- séances qualifiantes : hors discarded, Session.has_activity_expr()
  SELECT s.user_id, s.started_at, date_trunc('week', s.started_at) AS week_start,
         GREATEST(COALESCE(s.writing_duration_seconds, 0), 0) AS secs
  FROM sessions.session s JOIN writers w ON w.id = s.user_id
  WHERE s.started_at >= (SELECT min(week_start) FROM weeks)
    AND s.status <> 'discarded'        -- « Ignorer la session » ou séance vide ignorée d'office
    AND ( COALESCE(s.words_written, 0) - COALESCE(s.words_pasted, 0) > 0
       OR COALESCE(s.words_deleted, 0) > 0
       OR COALESCE(s.paragraphs_deleted, 0) + COALESCE(s.paragraphs_edited, 0)
          + COALESCE(s.paragraphs_moved, 0) > 0 )
),
ww AS (                              -- un écrivain × une semaine
  SELECT user_id, week_start, COUNT(*) AS sessions,
         COUNT(DISTINCT started_at::date) AS days, SUM(secs) AS secs
  FROM qs GROUP BY 1, 2
),
act AS (SELECT * FROM ww WHERE secs >= 300),   -- actif : >= 5 min d'écriture dans la semaine
act_sessions AS (
  SELECT q.week_start, q.secs FROM qs q JOIN act a USING (user_id, week_start)
)
SELECT wk.week_start::date                              AS week,
       wk.week_start + interval '1 week' <= now()       AS complete,
       a.active_writers,                                -- étoile polaire
       w.wrote_any,
       a.active_3plus_days,
       w.minutes_total,
       a.minutes_p50, a.minutes_min, a.minutes_max,
       a.sessions_p50, a.days_p50,
       x.session_minutes_p50
FROM weeks wk
LEFT JOIN LATERAL (
  SELECT COUNT(*)                                                     AS active_writers,
         COUNT(*) FILTER (WHERE days >= 3)                            AS active_3plus_days,
         ROUND((percentile_cont(0.5) WITHIN GROUP (ORDER BY secs) / 60)::numeric, 1) AS minutes_p50,
         ROUND(MIN(secs) / 60.0, 1)                                   AS minutes_min,
         ROUND(MAX(secs) / 60.0, 1)                                   AS minutes_max,
         percentile_cont(0.5) WITHIN GROUP (ORDER BY sessions)        AS sessions_p50,
         percentile_cont(0.5) WITHIN GROUP (ORDER BY days)            AS days_p50
  FROM act WHERE act.week_start = wk.week_start) a ON true
LEFT JOIN LATERAL (
  SELECT COUNT(*) AS wrote_any, ROUND(COALESCE(SUM(secs), 0) / 60.0) AS minutes_total
  FROM ww WHERE ww.week_start = wk.week_start) w ON true
LEFT JOIN LATERAL (
  SELECT ROUND((percentile_cont(0.5) WITHIN GROUP (ORDER BY secs) / 60)::numeric, 1) AS session_minutes_p50
  FROM act_sessions s WHERE s.week_start = wk.week_start) x ON true
ORDER BY 1;
ROLLBACK;
```

### 2b. Activation (indicateur d'entrée), jours à l'heure de Paris

```sql
BEGIN READ ONLY;
SET LOCAL TIME ZONE 'Europe/Paris';  -- cohortes et « passages » à l'heure de Paris
WITH cohort AS (
  SELECT id, created_at AT TIME ZONE 'UTC' AS signup_at,   -- created_at : naïf, en UTC (core/db.py:57)
         date_trunc('week', created_at AT TIME ZONE 'UTC')::date AS cohort_week
  FROM auth."user" WHERE NOT is_admin AND deleted_at IS NULL
),
active_days AS (                     -- un « passage » = un jour (Paris) avec >= 1 séance qualifiante
  SELECT c.id, s.started_at::date AS d, MIN(s.started_at) AS first_at
  FROM cohort c JOIN sessions.session s ON s.user_id = c.id
  WHERE s.started_at >= c.signup_at AND s.started_at < c.signup_at + interval '30 days'
    AND s.status <> 'discarded'        -- « Ignorer la session » ou séance vide ignorée d'office
    AND ( COALESCE(s.words_written, 0) - COALESCE(s.words_pasted, 0) > 0
       OR COALESCE(s.words_deleted, 0) > 0
       OR COALESCE(s.paragraphs_deleted, 0) + COALESCE(s.paragraphs_edited, 0)
          + COALESCE(s.paragraphs_moved, 0) > 0 )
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

## 3. Vérification (2026-10-07, Data)

- **Logique** : vérifiée sur deux bases jetables du Postgres de la pile locale (port 5334),
  supprimées ensuite.
  - 2a, semaine du 2026-09-28. Huit comptes synthétiques : 3 jours × 10 min ; 4 min
    seul ; 2 × 3 min le même jour ; collé seul ; admin ; supprimé ; lundi 00:30 Paris
    (encore dimanche en UTC) + dimanche 23:30 Paris ; révision seule de 8 min.
    Attendu et obtenu : `active_writers` 4, `wrote_any` 5, `active_3plus_days` 1,
    `minutes_total` 54, minutes 7.0 (6.0 à 30.0), séances 1.5, jours 1, durée de séance
    8.0. La séance de dimanche 23:30 Paris tombe bien dans la semaine du 2026-09-21
    (1 actif, 15 min).
  - 2b : cohorte de 3 inscrits mûrs (2e jour ≤ 7 j ; 23:30 puis 00:30 Paris, le même
    jour en UTC ; collé seul) + admin + immature. Attendu et obtenu : 3 / 2 / 2. La v1
    (UTC) aurait donné 3 / 2 / 1.
- **Schéma** : les deux requêtes s'exécutent sur `live_1_4_0` (données de pile, pas la
  prod).
- **Non exécutées sur la prod.**
- **Révision du 2026-10-09** (`s.status <> 'discarded'` dans 2a et 2b) : **non revérifiée**
  sur une base jetable. La valeur `'discarded'` existe dans l'enum
  `sessions.session_status_enum` (migration `6ef6e0e928b0`, l. 46) : une faute de frappe
  ferait échouer la requête (valeur d'enum invalide) au lieu de fausser le chiffre. Les
  attendus ci-dessus ne contiennent aucune séance ignorée.

## 4. Registre des ruptures de mesure

| Date | Série | Rupture | Effet |
|---|---|---|---|
| 2026-10-07 | Étoile polaire | `activation-2nd-session` (v1, UTC) → `weekly-active-writers` (v2, Paris), décision du Directeur | **Aucune rupture de série** : la v1 n'a jamais été exécutée sur la prod (pas de `north-star-baseline.md`, aucun résultat reçu depuis le déploiement de 1.3.11 le 2026-10-04). La première exécution de la v2 sert de baseline. |
| 2026-10-07 | Activation (entrée) | Jours UTC → jours Paris | Même remarque : pas de série antérieure. |
| 2026-10-09 | Étoile polaire, activation, q19 (requête 2) | Séances `discarded` exclues (#2310, aligné sur le produit) | **Aucune rupture de série** : aucune requête v2 ni q19 n'a encore tourné sur la prod (pas de `north-star-baseline.md`). La première exécution porte déjà la règle. |
| 2026-10-18 | Activation (entrée), 2b | `created_at` (naïf, en UTC, `core/db.py:57`) était lu comme une heure de Paris : inscription avancée de 1 à 2 h, fenêtres de 7 et 30 j décalées d'autant, semaine de cohorte prise en UTC. Corrigé : `created_at AT TIME ZONE 'UTC'`. | **Aucune rupture de série** : 2b n'a pas encore tourné sur la prod (pas de `north-star-baseline.md`). |

## 5. Références à mettre à jour

L'identifiant `activation-2nd-session` devient `weekly-active-writers`. Règle de
transition : une trace existante qui porte encore l'ancien identifiant se lit comme
le nouveau ; les traces nouvelles portent le nouveau.

### Guildery (gouverneur : worktree, puis `bin/land` ; aucun chemin protégé)

| Fichier | Ligne(s) | Changement |
|---|---|---|
| `README.md` | 50-51 | « North star: weekly active writers (≥ 5 min of writing in the ISO week, Paris time); secondary: writers on ≥ 3 days, total active minutes; entry: 2nd writing day ≤ 7 d after signup. » |
| `README.md` | 78 | `north_star: weekly-active-writers` |
| `instance/guildery/departments/README.md` | 26 | retirer « (PostHog) » (écarté, plan d'instrumentation §3) |
| `instance/guildery/departments/README.md` | 63 | exemple : « @data how many weekly active writers last week? » ; « reads omp/PostHog » → « runs the north-star SQL » |
| `instance/guildery/departments/data/charter.md` | 4, 11, 13-14, 22 | étoile polaire `weekly-active-writers` (≥ 5 min/semaine, Paris) et ses secondaires ; l'activation J+7 devient l'indicateur d'entrée ; l'exemple « quelle activation à 7 jours » devient « combien d'écrivains actifs la semaine dernière » ; « requête v1 » → « requête v2 (`instance/guildery/departments/data/kpi-framework-v2.md`) » |
| `instance/guildery/departments/product/charter.md` | 4, 31 | mission « au service de l'étoile polaire : les écrivains actifs chaque semaine (≥ 5 min d'écriture), et ceux qui écrivent ≥ 3 jours » ; KPI « Mouvement de l'étoile polaire : écrivains actifs hebdo, ≥ 3 jours, minutes actives ; mesurée par Data (requête v2), sinon « non mesurée » » |
| `instance/guildery/departments/product/roadmap.md` | 8-10, 16-17, 28, 30, 39, 45 | « 2e session » → écrivains actifs hebdo. Ligne 39 : « Toute feature nomme son persona et son effet sur les écrivains actifs hebdo (ou sur l'activation, pour une feature de première semaine) ». Ligne 45 : « pas de campagne payante élargie sans mesure des écrivains actifs » (toujours une proposition à ratifier). Fichier de Product : il le réécrit. |
| `instance/guildery/norms/L2-priorities.md` | 17-18, 34-35, 44-45, 73, 117-118 | `activation-2nd-session` → `weekly-active-writers`. Une ligne datée en tête : « 2026-10-07 (Director) : north_star `activation-2nd-session` → `weekly-active-writers` ; définition `instance/guildery/departments/data/kpi-framework-v2.md` ». La parenthèse de la ligne 18 devient « (the resume card brings a writer back to write this week) ». |
| `docs/operating/ecosystem.md` | 45-46 | « Product analytics (north star: weekly active writers) : first-party SQL; posthog set aside (third party, consent, undercount) » |
| `instance/guildery/departments/data/instrumentation-plan.md` | en tête, §1, §5 l. 86, résumé l. 135 | bandeau : « §1 et annexe remplacés par `instance/guildery/departments/data/kpi-framework-v2.md` (2026-10-07) » ; le reste du plan (approche SQL d'abord, KPI voisins) tient |
| `docs/adr/0010-north-star-weekly-active-writers.md` | nouveau | la décision du Directeur (§0), le pourquoi (l'intensité de l'écriture plutôt qu'un seul retour à J+7), le lien vers ce document |

Inchangés, car génériques ou historiques : `instance/guildery/constitution.md:27`, `instance/guildery/norms/L5-quality.md:12`
(champ `north_star` du bloc de trace), `instance/guildery/norms/L5-quality.md:215,241` (procès-verbaux de
comités), `docs/operating/alignment.md`, `docs/operating/postures.md`, `core/prompts/shaper.md:40`,
`instance/guildery/departments/roster.json`, `docs/adr/0001`, `0006`, journaux et comptes rendus.
`instance/guildery/departments/data/1.4.0-q19-requetes-releve.md` reste aligné : sa requête 2 porte le même
prédicat de séance qualifiante, `discarded` exclu depuis le 2026-10-09.

### Inklyne (gouverneur : une PR de doc, relue par le Directeur)

| Cible | Changement |
|---|---|
| `.debussy/strategy/vision.md` § North Star (l. 52-64) | « The number of writers who write in Inklyne each week (≥ 5 min of active writing in the ISO week, Paris time) », avec : secondaires (≥ 3 writing days, total active minutes), indicateur d'entrée (2nd writing day ≤ 7 d after signup, 3rd ≤ 30 d), lien vers la définition. Le paragraphe « upstream of quality or revenue » reste ; la phrase « a writer who never comes back a second time… » devient l'argument de l'indicateur d'entrée. |
| Issues ouvertes #1986, #1987, #1988, #2204 et PR ouvertes #1997, #2172 | ligne de trace `north_star: activation-2nd-session` → `north_star: weekly-active-writers` (cette ligne seulement, le reste du corps intact) |

Aucune autre occurrence dans le code ou la doc d'inklyne (`git grep` sur `main`, le
2026-10-07 : les « second session » restants sont des sessions techniques, sans rapport).

## 6. Cadrage : tableau de bord admin « Étoile polaire »

Texte de l'issue à créer (inklyne, label `dept:data`) :

> **Admin : suivre l'étoile polaire (écrivains actifs hebdo) sur le tableau de bord**
>
> **Pourquoi.** Le Directeur a redéfini l'étoile polaire le 2026-10-07 : nombre
> d'écrivains avec ≥ 5 min d'écriture active dans la semaine ISO, heure de Paris
> (définition et SQL de référence : Guildery `instance/guildery/departments/data/kpi-framework-v2.md`).
> Aujourd'hui, on ne la lit qu'en lançant une requête à la main sur la prod. La carte
> « Écriture » de `/admin/dashboard` ne la donne pas : elle compte tout utilisateur qui
> a **démarré** une séance sur 7 jours glissants en UTC, admins et séances vides compris
> (`admin_engagement_repository.py:47-77`).
>
> **Quoi.**
> 1. Backend : `GET /admin/north-star` (admin seulement), qui renvoie
>    `{timezone, min_active_minutes, weeks: [...]}` pour les 12 dernières semaines (la
>    courante incluse, `complete: false`). Chaque semaine porte : `week_start`,
>    `complete`, `active_writers`, `wrote_any`, `active_3plus_days`, `minutes_total`,
>    `minutes_p50/min/max`, `sessions_p50`, `days_p50`, `session_minutes_p50`. Le calcul
>    se fait dans `AdminEngagementRepository`, selon sa convention (lignes lues en SQL,
>    regroupées en Python pour rester portable SQLite/Postgres) :
>    `Session.has_activity_expr()`, écrivains non admin et non supprimés, semaines
>    `zoneinfo("Europe/Paris")` par `started_at`, seuil 300 s cumulés sur
>    `writing_duration_seconds`. Les constantes (seuil, fuseau, 12 semaines) sont en
>    un seul endroit.
> 2. Frontend : une section « Étoile polaire » en tête de `/admin/dashboard`.
>    - Le chiffre de la **dernière semaine complète** et celui de la précédente, en
>      effectifs bruts, sans pourcentage.
>    - Une courbe ou des barres sur 12 semaines, la semaine en cours marquée « en cours ».
>    - Un tableau : ≥ 3 jours, minutes totales, minutes par écrivain actif (médiane,
>      min–max), séances médianes, durée médiane de séance, `wrote_any`.
>    - Sous le titre, la définition en une ligne.
>    - EN/FR. Le graphique a son équivalent en tableau (a11y).
>
> **Hors périmètre.** L'activation par cohorte (requête manuelle, plus tard si besoin),
> tout nouvel événement ou table : aucune collecte nouvelle, seulement des agrégats de
> données déjà stockées, visibles des seuls admins.
>
> **Critères d'acceptation.**
> - Tests backend sur les cas de la vérification Data, avec les mêmes attendus :
>   - 3 jours × 10 min ;
>   - 4 min seul, qui n'est pas actif ;
>   - 2 × 3 min le même jour, qui est actif ;
>   - collé seul, admin et supprimé, exclus ;
>   - lundi 00:30 Paris, dans la semaine de Paris et pas celle d'UTC ;
>   - révision seule ;
>   - le résultat : 4 / 5 / 1 / 54 min / médiane 7.0 (6.0 à 30.0).
> - Sur une même base, la dernière semaine complète de l'endpoint égale la sortie de la
>   requête de référence 2a. Le Directeur le constate une fois sur la prod après le
>   déploiement.
> - La carte « Écriture » existante reste, avec un libellé qui la distingue
>   (« ont ouvert une séance »), pour que deux chiffres « hebdo » différents ne se
>   confondent pas.
>
> **Trace.** `kind: enabler` · why : lire l'étoile polaire sans requête manuelle sur la
> prod · north_star : `weekly-active-writers` (la mesure, pas un effet).
>
> **Taille.** M, en deux PR : (1) endpoint, schéma et tests ; (2) section front, i18n et
> libellé de la carte existante. Chacune sous 200 lignes de code d'app. Rien de visible
> pour les écrivains : sa place dans une release est à Product.

**Révision du 2026-10-09 (#2310).** Le calcul ajoute `Session.status != SessionStatus.discarded`
(§1), et seulement ce filtre-là : ni `ended_at IS NOT NULL` ni mots tapés > 0, que 2a n'a pas.
Cas de test à ajouter : un écrivain dont la seule séance, de 10 min, est `discarded` n'est
ni actif ni dans `wrote_any`. Les attendus ci-dessus ne changent pas.
