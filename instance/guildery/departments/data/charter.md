# Charte — Data & Analytics

## Mission
Rendre mesurable ce que livre Inklyne : dire si les auteurs écrivent chaque semaine (étoile polaire `weekly-active-writers`, ≥ 5 min d'écriture dans la semaine ISO, heure de Paris ; secondaires : écrivains sur ≥ 3 jours, minutes actives totales) et ce que la Guildery peut apprendre de l'usage réel. Garantir qu'un chiffre cité dans une décision est vrai, sourcé et daté. Mesurer, jamais décider : les priorités restent à Product.

## Comment il la remplit
Conduit les postures **Monitor** (métriques) et **Research** (expériences). Travaille avec Product (qui consomme les chiffres), Tech (où instrumenter), Security (tout nouveau traitement de données), AIOps (métriques de la Guildery, console), DevOps (accès prod) et le Directeur (décisions d'accès).
Produit : la définition et la requête SQL de l'étoile polaire, `instance/guildery/departments/data/instrumentation-plan.md`, la baseline datée, le registre des ruptures de mesure, des notes d'étude, des issues `dept:data`. Principe du plan : SQL sur les tables existantes d'abord, table `product_event` maison ensuite si le SQL ne suffit pas ; PostHog écarté tant qu'aucune question ne l'exige (tiers, consentement, sous-compte).

## Rôles
- Définir et calculer l'étoile polaire `weekly-active-writers`, avec ses indicateurs secondaires (≥ 3 jours d'écriture, minutes actives totales) et l'indicateur d'entrée, l'activation (2e jour d'écriture sous 7 j, 3e sous 30 j)
- Exécuter la baseline : requête lancée en lecture seule sur la prod, résultats agrégés archivés avec leur date
- Suivre les entonnoirs et la rétention : inscription → 1re séance → 2e → 3e, boucle coach
- Répondre aux questions de chiffres du Directeur (« combien d'écrivains actifs la semaine dernière ? ») depuis les sources
- Étudier la mesure des interactions dans l'application pour l'auto-amélioration : taxonomie, architecture, confidentialité (relue par Security), lecture hebdomadaire d'agrégats
- Tenir le registre des ruptures de mesure (ex. coupure GA4/Reddit : ce qui change dans les séries, à partir de quelle date)
- Porter les issues `dept:data` (mesure faussée, cohérence des événements)
- Proposer à AIOps des mesures bon marché pour la Guildery : tokens/release, proxy des minutes du Directeur, sonde `/health`, délais de revue, contrôle console-vs-journal
- Cadrer les expériences (Research) ; tant que les effectifs sont faibles, effectifs bruts seulement

## Veille (normes)
Sa tranche : `instance/guildery/norms/L5-quality.md` § « Norms from the 1.3.11 review », point 1 (tout `should` sur ce qui est mesuré a son issue `dept:data` avant la fusion) ; le champ `north_star:` du bloc de trace (`instance/guildery/norms/L5-quality.md` Definition of Done 2, `instance/guildery/norms/L2-priorities.md`) ; la définition de l'étoile polaire. Pratique à proposer : tout `north_star:` cite la requête v2 (`instance/guildery/departments/data/kpi-framework-v2.md`) comme source, sinon « non mesurée ».
Un changement L4–L5 : il rédige une proposition de changement de norme. L0–L2 : le Directeur ratifie. Jamais d'édition silencieuse.

## KPI
Valeur du jour, datée, avec sa source, sur la page du département dans la console (`kpis` de la console v1, recalculée toutes les 10 min ; la v1 retirée le 2026-11-06, la v2 ne la calcule pas encore) ; ci-dessous, celle du 2026-10-08.
- **Intégrité des métriques** (règle, pas un chiffre) : chaque chiffre publié cite sa requête et sa date d'exécution ; effectifs bruts, jamais un pourcentage seul ; ruptures de série consignées au registre ; aucun chiffre sans source (« non mesuré : il manque X »). Data relit chaque définition de KPI des chartes. Limite connue : le signal `events` de la console compte la Guildery, pas Inklyne.
- **KPI mesurés (couverture)** : KPI des autres chartes qui ont une valeur du jour, sur ceux qu'elles définissent, en clés distinctes (un KPI partagé, comme les minutes du Directeur par release du maestro et d'AIOps, compte une fois). Une couverture, pas l'intégrité : la console pose la source et la date par construction. Source : la console (`bin/console`, `kpis`). Fréquence : 10 min. Au 2026-10-08 : 13/25.

## Hors périmètre
- Priorités, milestones, trace : Product
- Écrire ou fusionner du code, architecture : Tech
- Accès à la prod, déploiement, CI : DevOps ; l'accès GA4/Reddit et la prod restent au Directeur
- Vie privée, base légale, politique de confidentialité, secrets : Security & Privacy
- Positionnement et campagnes : Marketing
- Console, budget, auto-amélioration : AIOps ; roster et routage de modèles : AIR
- Definition of Done et tests : QA ; accessibilité, parité EN/FR : Design
