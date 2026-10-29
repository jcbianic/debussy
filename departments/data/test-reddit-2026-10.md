# Test Reddit payant (annonces EN), octobre 2026 : relevé J0, J+3, J+7

2026-10-18 · Data · fil `gov-data`. Demandé par le gouverneur pour Marketing (ask 8e8d6cedb8 :
annonces EN plafonnées, J0 le 18 ou le 19/10, J+3 coupe de l'accroche la plus faible, J+7 arrêt
ou élargissement). L'application ne garde aucune UTM : la lecture combine l'Events Manager de
Reddit (par accroche) et cet avant/après (total). Le Directeur lance la requête lui-même sur la
prod (L5, aucune session de Data). Elle est en lecture seule et ne renvoie que des dates et des
comptes.

## 1. Ce qu'elle compte

- **Écrivain, séance qualifiante, jour d'écriture** : cadre v2 (`kpi-framework-v2.md` §1),
  séances `discarded` exclues.
- **Inscription** : `auth."user".created_at`, naïf et en UTC (`core/db.py:57`). La requête le
  convertit (`AT TIME ZONE 'UTC'`) avant d'en prendre le jour de Paris.
- **EN** : `auth.user_profile.language = 'en'`, la langue actuelle du profil. Un compte sans
  profil compte dans « autres ».
- **Activation** (cadre v2, 2b) : `en_ecrit_7j` = au moins 1 jour d'écriture, `en_actives_7j` =
  au moins **2 jours d'écriture** (Paris), comptés sur les séances qui commencent dans
  [inscription, inscription + 7 j[. Une journée d'inscription est mûre à J+8 de cette journée,
  avant : `NULL`.
- **Étape précoce** : `en_ecrit_24h` = au moins une séance qualifiante dans
  [inscription, inscription + 24 h[. Mûre à J+2 de la journée.
- **`en_brouillon`** : inscrits EN arrivés avec un brouillon anonyme réclamé. Celui-ci garde son
  `started_at` d'avant l'inscription (`api/local/services.py:234`) et reste hors des fenêtres
  ci-dessus, comme dans 2b. Si les annonces font monter cette colonne, l'écriture et l'activation
  du test sont sous-comptées d'autant.

## 2. Base et effet jour de semaine

- **Base** : J−28 à J−1, quatre semaines pleines, lues dans la même requête (aucun relevé
  antérieur de la prod n'existe).
- **Jour de semaine** : une période du test de k jours (J0 à J0+k−1) se compare aux 4 périodes
  qui portent les mêmes jours de semaine (J−7, J−14, J−21, J−28 et les jours suivants). Le cycle
  de la semaine s'annule donc. Le tableau par jour (`isodow`, 1 = lundi) montre chaque jour face
  à ses 4 homologues.
- **Contrôle** : `inscrits_autres` (non-EN). Des annonces EN ne devraient pas le faire monter.
  S'il monte aussi, l'écart vient d'ailleurs (presse, publication organique, release).

## 3. Signal

Un signal, c'est un compte du test qu'une base inchangée ne produirait qu'une fois sur 20 au plus.
Test exact unilatéral à 5 % : sous « rien n'a changé », chacun des inscrits des 5 périodes (le
test et les 4 de la base) tombe dans le test avec une chance sur 5. La requête calcule le
**seuil**, et `signal = test ≥ seuil`. Exemples (base = total des 4 périodes) : base 0 → seuil 2 ;
4 → 5 ; 20 → 11 ; 100 → 36.

- **J0** (avant ou pendant le premier jour) : relevé de la base seule, sans verdict (`jours` = 0).
  À vérifier : b1 à b4 sans pic.
- **J+3** (lecture le jour J+3) : `inscrits_en` sur J0 à J+2 (3 jours) et `en_ecrit_24h` sur J0
  à J+1. La coupe de l'accroche la plus faible se lit dans l'Events Manager de Reddit : nous
  n'avons aucune attribution par accroche.
- **J+7** : `inscrits_en` sur J0 à J+6 et `en_ecrit_24h` sur J0 à J+5, avec `inscrits_autres`
  sans signal. Volume sans écriture = signal sur `inscrits_en` sans signal sur `en_ecrit_24h`.
- **Activation** (`en_actives_7j`) : pas mûre à J+7. Son verdict tombe à **J+14** (J0 à J+6),
  même requête.

Pas de signal ne veut pas dire pas d'effet : à ces effectifs, seul un écart franc se voit.

## 4. Requête (psql, lecture seule)

Corriger `j0` sur la première ligne avant de la lancer. Elle renvoie trois tableaux : la date
d'exécution, le détail par jour, puis le verdict.

```sql
\set j0 '2026-10-19'
BEGIN READ ONLY;
SET LOCAL TIME ZONE 'Europe/Paris';   -- jours à l'heure de Paris

-- 0. Date d'exécution et jour de lecture (j_lecture = 3 à J+3)
SELECT now()::timestamptz(0) AS executee_le, :'j0'::date AS j0, current_date - :'j0'::date AS j_lecture;

-- 1. Par jour d'inscription, de J−28 à hier (journées complètes)
WITH p AS (SELECT :'j0'::date AS j0, current_date AS today),
signups AS (                         -- écrivains (cadre v2) inscrits de J−28 à hier
  SELECT u.id, u.created_at AT TIME ZONE 'UTC' AS signup_at,   -- created_at : naïf, en UTC
         (u.created_at AT TIME ZONE 'UTC')::date AS d,          -- jour d'inscription, Paris
         COALESCE(pr.language = 'en', false) AS en
  FROM auth."user" u
  LEFT JOIN auth.user_profile pr ON pr.user_id = u.id
  CROSS JOIN p
  WHERE NOT u.is_admin AND u.deleted_at IS NULL
    AND u.created_at AT TIME ZONE 'UTC' >= (p.j0 - 28)::timestamptz
    AND u.created_at AT TIME ZONE 'UTC' <  p.today::timestamptz
),
qs AS (                              -- séances qualifiantes (cadre v2)
  SELECT s.user_id, s.started_at
  FROM sessions.session s JOIN signups g ON g.id = s.user_id
  WHERE s.status <> 'discarded'
    AND ( COALESCE(s.words_written, 0) - COALESCE(s.words_pasted, 0) > 0
       OR COALESCE(s.words_deleted, 0) > 0
       OR COALESCE(s.paragraphs_deleted, 0) + COALESCE(s.paragraphs_edited, 0)
          + COALESCE(s.paragraphs_moved, 0) > 0 )
),
per_user AS (                        -- un inscrit : écriture après l'inscription
  SELECT g.d, g.en,
         COUNT(q.started_at) FILTER (WHERE q.started_at >= g.signup_at
                AND q.started_at < g.signup_at + interval '24 hours') > 0 AS wrote_24h,
         COUNT(DISTINCT q.started_at::date) FILTER (WHERE q.started_at >= g.signup_at
                AND q.started_at < g.signup_at + interval '7 days') AS days_7d,
         COUNT(q.started_at) FILTER (WHERE q.started_at < g.signup_at) > 0 AS draft_before
  FROM signups g LEFT JOIN qs q ON q.user_id = g.id
  GROUP BY g.id, g.d, g.en
)
SELECT p.j0 + j AS jour, j, extract(isodow FROM p.j0 + j)::int AS isodow,
       COUNT(u.d)                                                    AS inscrits,
       CASE WHEN p.j0 + j + 8 <= p.today
            THEN COUNT(u.d) FILTER (WHERE u.days_7d >= 2) END         AS actives_7j,
       COUNT(u.d) FILTER (WHERE u.en)                                AS inscrits_en,
       CASE WHEN p.j0 + j + 2 <= p.today
            THEN COUNT(u.d) FILTER (WHERE u.en AND u.wrote_24h) END   AS en_ecrit_24h,
       CASE WHEN p.j0 + j + 8 <= p.today
            THEN COUNT(u.d) FILTER (WHERE u.en AND u.days_7d >= 1) END AS en_ecrit_7j,
       CASE WHEN p.j0 + j + 8 <= p.today
            THEN COUNT(u.d) FILTER (WHERE u.en AND u.days_7d >= 2) END AS en_actives_7j,
       COUNT(u.d) FILTER (WHERE u.en AND u.draft_before)             AS en_brouillon
FROM p CROSS JOIN generate_series(-28, p.today - 1 - p.j0) AS j
LEFT JOIN per_user u ON u.d = p.j0 + j
GROUP BY p.j0, p.today, j
ORDER BY j;

-- 2. Verdict : les k jours mûrs du test (k ≤ 7) contre les 4 mêmes périodes de la base
WITH p AS (SELECT :'j0'::date AS j0, current_date AS today),
signups AS (
  SELECT u.id, u.created_at AT TIME ZONE 'UTC' AS signup_at,
         (u.created_at AT TIME ZONE 'UTC')::date AS d,
         COALESCE(pr.language = 'en', false) AS en
  FROM auth."user" u
  LEFT JOIN auth.user_profile pr ON pr.user_id = u.id
  CROSS JOIN p
  WHERE NOT u.is_admin AND u.deleted_at IS NULL
    AND u.created_at AT TIME ZONE 'UTC' >= (p.j0 - 28)::timestamptz
    AND u.created_at AT TIME ZONE 'UTC' <  p.today::timestamptz
),
qs AS (
  SELECT s.user_id, s.started_at
  FROM sessions.session s JOIN signups g ON g.id = s.user_id
  WHERE s.status <> 'discarded'
    AND ( COALESCE(s.words_written, 0) - COALESCE(s.words_pasted, 0) > 0
       OR COALESCE(s.words_deleted, 0) > 0
       OR COALESCE(s.paragraphs_deleted, 0) + COALESCE(s.paragraphs_edited, 0)
          + COALESCE(s.paragraphs_moved, 0) > 0 )
),
per_user AS (
  SELECT g.d, g.en,
         COUNT(q.started_at) FILTER (WHERE q.started_at >= g.signup_at
                AND q.started_at < g.signup_at + interval '24 hours') > 0 AS wrote_24h,
         COUNT(DISTINCT q.started_at::date) FILTER (WHERE q.started_at >= g.signup_at
                AND q.started_at < g.signup_at + interval '7 days') AS days_7d
  FROM signups g LEFT JOIN qs q ON q.user_id = g.id
  GROUP BY g.id, g.d, g.en
),
series(serie, lag) AS (              -- lag : jours avant qu'une journée d'inscription soit mûre
  VALUES ('1 inscrits_en', 1), ('2 inscrits_autres', 1), ('3 en_ecrit_24h', 2), ('4 en_actives_7j', 8)
),
obs AS (                             -- un inscrit compté dans une série, jour relatif à J0
  SELECT u.d - p.j0 AS j, x.serie
  FROM per_user u CROSS JOIN p
  CROSS JOIN LATERAL (VALUES ('1 inscrits_en', u.en), ('2 inscrits_autres', NOT u.en),
                             ('3 en_ecrit_24h', u.en AND u.wrote_24h),
                             ('4 en_actives_7j', u.en AND u.days_7d >= 2)) AS x(serie, hit)
  WHERE x.hit
),
cmp AS (
  SELECT s.serie, k.k,
         COUNT(o.j) FILTER (WHERE o.j BETWEEN 0   AND k.k - 1)  AS test,
         COUNT(o.j) FILTER (WHERE o.j BETWEEN -7  AND k.k - 8)  AS b1,
         COUNT(o.j) FILTER (WHERE o.j BETWEEN -14 AND k.k - 15) AS b2,
         COUNT(o.j) FILTER (WHERE o.j BETWEEN -21 AND k.k - 22) AS b3,
         COUNT(o.j) FILTER (WHERE o.j BETWEEN -28 AND k.k - 29) AS b4
  FROM series s CROSS JOIN p
  CROSS JOIN LATERAL (SELECT LEAST(GREATEST(p.today - s.lag - p.j0 + 1, 0), 7) AS k) k
  LEFT JOIN obs o ON o.serie = s.serie
  GROUP BY s.serie, k.k
),
lf AS (                              -- ln(n!)
  SELECT n, SUM(ln(GREATEST(n, 1)::float8)) OVER (ORDER BY n) AS l
  FROM generate_series(0, (SELECT 2 * MAX(b1 + b2 + b3 + b4) + 10 FROM cmp)) AS n
),
grid AS (                            -- P(Bin(t + S, 1/5) >= t) : t au test, S à la base
  SELECT c.serie, t,
         SUM(exp(GREATEST(fn.l - fi.l - fr.l + i * ln(0.2::float8)
                          + (t + c.s - i) * ln(0.8::float8), -700))) AS tail
  FROM (SELECT serie, b1 + b2 + b3 + b4 AS s FROM cmp) c
  CROSS JOIN generate_series(0, c.s + 10) AS t
  CROSS JOIN generate_series(t, t + c.s) AS i
  JOIN lf fn ON fn.n = t + c.s
  JOIN lf fi ON fi.n = i
  JOIN lf fr ON fr.n = t + c.s - i
  GROUP BY c.serie, t
),
thr AS (SELECT serie, MIN(t) AS seuil FROM grid WHERE tail <= 0.05 GROUP BY serie)
SELECT c.serie, c.k AS jours,
       CASE WHEN c.k > 0 THEN p.j0 END AS du, CASE WHEN c.k > 0 THEN p.j0 + c.k - 1 END AS au,
       c.test, c.b1, c.b2, c.b3, c.b4, c.b1 + c.b2 + c.b3 + c.b4 AS base, h.seuil,
       CASE WHEN c.k > 0 THEN c.test >= h.seuil END AS signal
FROM cmp c JOIN thr h USING (serie) CROSS JOIN p
ORDER BY c.serie;
ROLLBACK;
```

## 5. Limites

- **Aucune UTM** : tout écart EN du test est attribué aux annonces, une publication organique
  EN comprise. Le contrôle non-EN ne repère que ce qui touche aussi les francophones.
- **Langue** : celle du profil au moment du relevé, pas celle de l'inscription.
- **Brouillon anonyme** : non compté dans l'écriture ni l'activation (voir `en_brouillon`).
- **Lectures multiples** (J+3, J+7, J+14, 4 séries) : un faux signal reste possible, une fois
  sur 10 environ sur l'ensemble.
- **Comptes supprimés** exclus, au test comme à la base.

## 6. Vérification

2026-10-18, sur le Postgres de la pile locale (port 5334), jamais sur la prod.

- **Logique** : base jetable (`data_scratch_reddit`, supprimée ensuite) réduite aux colonnes
  lues, 20 comptes synthétiques, relevés à J+3 (J0 = 15/10) puis à J+14 (J0 = 04/10). Cas :
  inscription à 00:30 Paris (22:30 UTC la veille) ; admin ; compte supprimé ; FR ; sans profil ;
  brouillon réclamé (séance avant l'inscription) ; séance `discarded` ; collé seul ; inscription
  du jour (exclue) ; J−29 (exclu) ; 2e jour d'écriture sous 7 j. Attendu et obtenu à J+3 :
  `inscrits_en` 6 contre 1/0/1/2 (base 4, seuil 5, signal) ; `inscrits_autres` 2 contre 2/1/0/0
  (seuil 4, pas de signal) ; `en_ecrit_24h` sur 2 jours, 2 contre 1/0/1/0 (seuil 4) ;
  `en_actives_7j` sur 0 jour, verdict vide ; l'inscrit de 00:30 tombe le 15 ; `en_brouillon` 1
  le 16. À J+14 : `inscrits_en` 7 contre 2/0/1/2 (seuil 5, signal), `en_actives_7j` 1 contre
  0/0/1/0 (seuil 3, pas de signal).
- **Seuils** : ceux de la requête sont égaux au calcul binomial exact refait hors SQL pour une
  base de 0 à 5 (2, 3, 4, 4, 5, 5).
- **Schéma** : exécutée telle quelle sur `live_1_4_4` (données de pile : 47 écrivains, tous
  inscrits le 17/10), avec J0 = 19/10 puis 04/10 : sans erreur, 1,2 s.
- **Non exécutée sur la prod.**
