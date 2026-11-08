# Registre interne des violations de données (art. 33.5 RGPD)

Tenu par Security ; le gouverneur inscrit ce que Security transmet (Security n'a pas d'écriture ici). Une entrée par incident, datée. Pas de donnée personnelle.

## 2026-10-03 — URL à jeton envoyées à GA4 / Reddit (#1994)

Inscrit par le gouverneur à la demande de Security (décision Director q44 A, grill 1.3.11, 2026-10-02), avant l'échéance du 2026-10-04.

Date d'inscription : 2026-10-03. Porteur : Security. Décision : Director, 2026-10-02 (q44 A), pas de notification CNIL ; art. 33.5 RGPD : on documente quand même.
Fait : GA4 (01.analytics.client.ts) et le pixel Reddit (04.reddit-pixel.client.ts) suivent toute route qui n'est pas /app ou /admin (isLandingPage = !APP_ROUTE_REGEX). Les URL publiques à jeton (chemin + paramètres) et le titre de page leur étaient donc envoyés. Découvert via #1974 (2026-09-30), tracé #1994 (2026-10-01). Correctif : #2009 (liste blanche de routes marketing, drapeau ga-disable par route, page_location nettoyé, pas de PageVisit sur invite_token/redirect), pas encore fusionnée.
Conditions d'envoi (code lu) : GA4 : gtag.js n'est chargé qu'avec le consentement analytics_storage. Reddit : pixel.js n'est chargé qu'avec ad_storage, re-vérifié à chaque navigation. Sans consentement, rien ne part.
Depuis quand (au plus tôt, d'après l'historique git) : /oauth/consent 2026-06-16 ; /s/<jeton> 2026-07-17 (#982) ; /emails/unsubscribe 2026-09-05 (#1739) ; pixel Reddit 2026-09-10 (#1790) ; /journey/<jeton> depuis 1.3.10 (fusion 2026-10-02 19:39Z ; date de mise en production non vérifiée). Le nombre réel de lignes concernées est inconnu avant le contrôle GA4 q29 (b) du Director.
Ce que chaque jeton permet :
1. /s/<jeton> (jeton de partage, uuid4) : sans compte, titre, nom d'affichage de l'auteur, nombre de mots. Lire le texte demande un compte dont l'e-mail vérifié par Google égale l'e-mail invité ; une invitation déjà liée à un autre compte répond 409 ; un jeton révoqué est mort (une ré-invitation en émet un nouveau). Le jeton seul ne donne aucun accès au texte.
2. invite_token sur /auth/login|signup : jeton de parrainage ou de partage (même mécanisme que ci-dessus pour le partage) ; pour le parrainage, rattache une inscription à son parrain (effet exact non relu). Aucune session.
3. /emails/unsubscribe?token= : signé (HMAC), sans expiration, ne porte que l'identifiant utilisateur. Permet de désinscrire ce compte du digest hebdomadaire (clic de confirmation), rien d'autre : ni lecture, ni connexion.
4. /oauth/consent?request_id= : 32 octets aléatoires, valable 10 min, usage unique, affiche client, droits et hôte de redirection. Mort bien avant toute exploitation côté Google. [INFERENCE : chemin d'approbation (session requise, redirection liée au PKCE) non relu ici.]
5. /journey/<jeton> : lien du relevé public que l'auteur a choisi de publier ; contenu public par son consentement, titre déjà sur la page. Retirable par l'auteur.
Qui est concerné : les visiteurs ayant consenti (analytics et/ou publicité) qui ont ouvert l'un de ces liens ; surtout des lecteurs invités (1), des destinataires du digest (3), des auteurs ou lecteurs de relevés (5). Données : URL à jeton, titre de page. Pas de texte de manuscrit, pas d'identifiant de compte (hors le jeton 3, qui encode l'id utilisateur signé).
Destinataires : Google (GA4), Reddit : déjà déclarés comme destinataires de la mesure d'audience/publicité, d'après Product (non revérifié dans la politique de confidentialité).
Évaluation : aucun accès à un texte ni à un compte n'est ouvert par ces jetons ; les envois n'ont eu lieu qu'avec consentement ; les destinataires sont déjà déclarés ; le pire cas (3) est une désinscription non voulue du digest. Risque peu susceptible, donc pas de notification (art. 33.1). Aucune trace d'usage abusif, mais aucun moyen de l'observer chez Google/Reddit.
Mesures : #2009 ; contrôle GA4 q29 (a) historique, (b) page_location contenant /s/, invite_token, request_id, /emails/unsubscribe, par le Director ; si des lignes : purge GA4 seule par demande de suppression du Director, aucun jeton renouvelé (q46 A) ; mêmes recherches côté Reddit Events Manager (lecture seule, pas de purge connue).
À compléter par Security : résultat q29 (b) (nombre de lignes, période, date de purge). Réouverture si (a) est active ou si la purge échoue.

### Mise à jour 2026-10-04 (comité de pilotage 1.3.11)
- Correctifs fusionnés dans `release/1.3.11`, pas encore sur `main` (la release n'est pas livrée) : #2009 le 2026-10-03 15:12Z (liste blanche de routes, `ga-disable` par route, `page_location` nettoyé) ; #2074 le 2026-10-03 15:48Z (`<meta name="referrer" content="no-referrer">` sur `/s/<jeton>`, `/p/<jeton>`, `/emails/unsubscribe`, qui ferme la fuite par `document.referrer` / `dr=`).
- Toujours sans trace : q29 (a) et (b) (contrôle GA4 par le Director), case C (option « Modifications de page basées sur les événements d'historique du navigateur » décochée dans GA4, qui ferme aussi f4). Entrée art. 33.5 incomplète tant que le résultat de q29 (b) n'est pas consigné ici.
- Après le merge de 1.3.11 sur `main` : le gouverneur active secret scanning et alertes Dependabot sur `jcbianic/inklyne` (décision du Director, 2026-10-02 22:01).
- Contrôles d'après déploiement : `dr=` sans jeton quand on ouvre un lien depuis `/s/<jeton>` ; une seule page vue GA4 sur `/pricing` (f15, #2162).
