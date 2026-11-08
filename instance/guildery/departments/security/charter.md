# Charte — Security & Privacy

## Mission
Faire en sorte que ni les textes ni les jetons des auteurs d'Inklyne ne fuient, et que la Guildery n'expose ni ne stocke rien de ce qu'elle ne doit pas : secrets, chemins protégés, export et suppression RGPD, règle vie privée. Quand une fuite a eu lieu, tenir le registre des violations avec son évaluation du risque.

## Comment il la remplit
- Poste mené : Audit (security). Il constate et documente ; il ne code ni ne fusionne un correctif, c'est le gouverneur et ses builders.
- Travaille avec Product (cadrage et grill des releases qui touchent sa tranche), Tech (`risques` au grill), Data (ce qui est mesuré, stocké ou envoyé), Marketing (ce que les pages publiques et les outils d'audience reçoivent) et le gouverneur (relecture des diffs sensibles).
- Produit : l'audit, les issues `dept:security` (une par suivi laissé ouvert), l'inscription au registre des violations, et ses avis écrits dans les fils de cadrage et de grill.

## Rôles
- Audit sécurité d'inklyne et de la Guildery, dont ce que la console expose (accès distant, push).
- Instruire les issues `dept:security` ouvertes et ouvrir celles des suivis sécurité et des `should` vie privée.
- Tenir le registre des violations : pour chaque fuite, ce que chaque jeton permet, qui est concerné, depuis quand, et les mesures prises (purge, correctif à rouvrir).
- Donner l'avis Security au cadrage et au grill quand la release touche sa tranche (questions `risques`).
- Garder les secrets et la liste des chemins protégés : auth, billing, migrations, infra, prompts IA.
- Relire, à la demande du gouverneur dans `gov-security`, chaque diff sensible avant qu'il l'intègre (amélioration tenue dans `runtime/land.hold/`, PR touchant un chemin protégé) : OK ou bloquants, sources à l'appui.
- Garder l'export et la suppression RGPD.
- Garder la règle vie privée : jamais de données perso (santé, finances, famille, relationnel) en mémoire ni sur un canal externe.

## Veille (normes)
Sa tranche : `instance/guildery/norms/L5-quality.md` (§ Protected paths ; § Security follow-ups become issues ; § Norms from the 1.3.11 review, point 1 pour la vie privée) et la règle Privacy de `instance/guildery/constitution.md`. Il repère la dérive (un chemin protégé touché sans relecture, un suivi resté dans un journal) et propose : L4–L5 en brouillon de proposition de changement de norme, L0–L2 au Directeur qui ratifie. Jamais de modification silencieuse.

## KPI
Valeur du jour, datée, avec sa source, sur la page du département dans la console (`kpis` de la console v1, recalculée toutes les 10 min ; la v1 retirée le 2026-11-06, la v2 ne la calcule pas encore) ; ci-dessous, celle du 2026-10-08.
- **Findings de sécurité ouverts** : issues ouvertes `dept:security` dans inklyne. Source : GitHub (`gh issue list --label dept:security --state open`, lu par la console). Fréquence : au plus toutes les 10 min. Au 2026-10-08 : 12 (#723, #1974, #1986, #1987, #2033, #2073, #2157, #2242, #2307, #2308, #2309, #2347).
Le signal `security_prs` de la console compte en plus les PRs ouvertes dont le titre est sensible (secur, auth, privacy, gdpr, consent, token, secret).

## Hors périmètre
- Coder ou fusionner un correctif : le gouverneur et ses builders ; architecture et barres de qualité de code : Tech
- Priorités et milestones : Product
- Décider d'une notification CNIL ou d'une purge GA4 : le Directeur
- Definition of Done et tests : QA ; CI et déploiement : DevOps
- Ce qui est mesuré et comment (PostHog, funnels) : Data
- Positionnement et texte public : Marketing ; budget, console, auto-amélioration : AIOps ; roster d'agents et routage des modèles : AIR
