# ADR 0084 — La saisine : ce qui attend le Directeur est un objet à part, que la carte possède sans le connaître

**Statut** : proposé (2026-11-21). Le Directeur : « Pour ce qui est du protocole d'échange avec le directeur, je me demande même si ça
appartient vraiment à la carte. On pourrait par exemple avoir des objets de type demande verdict qui appartiennent à la carte, mais que la
carte ne connaît pas totalement ? », puis ses arbitrages, rapportés décision par décision. Deuxième extraction qui allège Card avant son
remaniement (ADR 0065), après le chantier (ADR 0083) ; suit le modèle de l'artefact (ADR 0060). Amende les ADR 0021 (la décision), 0022
(la ligne qui attend), 0023 (D15, D16 : *asks*, *awaits*, la décision due), 0025 (le questionnaire, le DAG et ses boîtes) et 0065 (D6).

## Le contexte

Ce que Card appelle son protocole avec le Directeur mêle deux familles qui vont en sens contraire :

- **de l'agent au Directeur, en attente d'une réponse** : la décision qu'un type de carte déclare (calculée : *due* tant que ses pièces
  manquent, *attendue* quand elles sont fraîches, jamais ouverte par personne), les questions d'un questionnaire (un artefact), les boîtes
  d'un DAG (un artefact, envoyées une à une), et la ligne d'un genre que le Directeur répond ;
- **du Directeur à l'agent, sans réponse attendue** : la demande d'artefacts (ADR 0044), le commentaire sur une capture, le commentaire de
  revue (ADR 0053), le message (`tell`).

La première famille a quatre formes, quatre manières d'être « ouverte », quatre lectures pour dire ce qui attend le Directeur (`decide`,
`answer`, `waiting`, `awaiting`, `boxes.py`, une bonne part de `journal.py`) ; c'est le cœur de ce que Card ne devrait pas savoir.

## Les décisions

**D1. La saisine est un module, Saisine, qui ne nomme aucune brique.** Une **saisine** (*referral*) est ce par quoi un agent demande au
Directeur de trancher, pour un owner qu'elle connaît comme une clé opaque (`card:12`) : une ou plusieurs questions, ouverte jusqu'à ce
qu'il ait répondu à chacune. Ce qu'il choisit reste une **décision**. Un module (`debussy.referral`), comme Artefact et Journal : pas de
commande, de route ni de calque à lui ; il a sa table, que son store seul écrit, et à chaque événement (ouverte, tranchée, close) l'owner
écrit une ligne mince de son journal, dans la même transaction (le modèle de l'ADR 0060). La carte sait qu'elle a des saisines et
lesquelles sont ouvertes ; ce qu'elles demandent, leur forme et leurs règles sont au module. *Le Directeur : « Saisine ».*

**D2. Ce qu'une saisine porte.** Ses questions, chacune avec ses options (aucune : une question libre, répondue par une note), celle que
l'agent recommande et pourquoi, et l'option d'une question précédente qu'elle suit (`after` : posée seulement si cette option est choisie) ;
qui l'a ouverte ; le mot de ce qu'elle tranche, que l'owner donne sans que le module le lise (une décision que le board déclare, une
boîte d'un DAG) ; les artefacts sur lesquels elle porte, par leur place. Les bornes sont celles du questionnaire d'aujourd'hui.

**D3. Une saisine, une réponse par question ; tranchée, elle est close pour de bon.** Le Directeur répond à chaque question posée, seule
ou en lot ; la saisine est close quand la dernière l'est. Une réponse qui n'ouvre rien (une option qui n'est pas verte : « non », « à
revoir ») la ferme comme une autre : le handler corrige et en ouvre une nouvelle. Son histoire reste entière. *Le Directeur : « Close ;
le handler en rouvre une ».*

**D4. Le handler saisit, une fois ses pièces prêtes ; la décision due disparaît.** Le board déclare toujours quelles décisions une
étape demande, leurs options et lesquelles sont vertes ; il ne les ouvre pas. Le handler ouvre la saisine quand il a déposé ce sur quoi elle
porte. Il n'y a plus de décision *due* : sans pièces, pas de saisine ; une condition qui demande une décision verte n'est tenue qu'une
fois une saisine tranchée par une option verte. Le board juge après coup sur ce qui a été tranché (ADR 0065, D3). *Le Directeur : « Le
handler, pièces prêtes ».*

**D5. Une pièce redéposée pendant qu'elle est ouverte la rend périmée.** Le Directeur ne tranche pas sur une pièce qui n'est plus la
dernière : la saisine est close, sans décision, et le handler en ouvre une nouvelle sur la pièce nouvelle (D3, D4). C'est la règle de
fraîcheur d'aujourd'hui (une décision est fraîche quand elle suit le dernier dépôt de chacune de ses pièces), dite au moment où elle
casse.

**D6. Un questionnaire se tranche par une saisine à plusieurs questions.** *Le Directeur : « Une saisine pour tout ».* **À trancher :
le questionnaire reste-t-il un artefact ?** Le Directeur a d'abord répondu « Non, la saisine le remplace », puis : « Je ne suis pas
totalement certain pour la sortie du questionnaire d'artefact vers saisine ». Les deux voies :
- *(a) Il quitte Artefact.* La forme `questionnaire` disparaît ; le handler ouvre une saisine avec ses questions. Une seule chose ; mais
  le questionnaire perd ce qu'il tient d'être un artefact (ses versions, sa place dans les rayons de la carte, son contexte, ce qu'une
  demande ou une condition peut exiger d'un type déclaré), les types déclarés `form = "questionnaire"` des boards changent, et les
  questionnaires déposés sont migrés en saisines.
- *(b) Il reste un artefact, et son dépôt ouvre la saisine.* L'artefact est le document (son contexte, ses questions telles qu'écrites, ses
  versions, son rayon) ; la saisine est l'attente (les réponses). Une nouvelle version rend la saisine ouverte périmée (D5) et en ouvre une
  autre. C'est le partage que D8 fait pour le DAG : l'artefact garde le document, la saisine porte ce qui attend le Directeur. Aucune forme
  ni aucun fichier de board ne change.

**D7. Une ligne que le Directeur répond est une saisine d'une question libre.** Un genre de ligne que le type de carte déclare répondu
par le Directeur devient, quand l'agent l'écrit, une saisine d'une question sans options. Les lignes qu'une session répond restent des
lignes qui attendent. Tout ce qui attend le Directeur est donc une saisine : une seule définition de « À vous ». *Le Directeur : « Oui, une
question libre ».*

**D8. Une boîte envoyée d'un DAG est une saisine.** Le DAG reste un artefact : son graphe (les boîtes, leurs besoins, leur contexte) et
l'empreinte de chaque boîte. Le handler ouvre la saisine d'une boîte prête (ses besoins traités) ; la trancher, c'est l'envoyer : la boîte
est *traitée* quand sa saisine est close par une réponse à chaque question. Une boîte dont l'empreinte change est *rouverte* : une
nouvelle saisine. L'état d'une boîte se lit de ses saisines. *Le Directeur : « Oui : une boîte envoyée = une saisine ».*

**D9. Archiver la carte ferme ses saisines, sans suite.** Une saisine ouverte d'une carte archivée est close sans décision ; désarchivée,
la carte en rouvre une. *Le Directeur : « Close sans suite ».*

**D10. Ce que la carte en dit.** Son **activité** lit ses saisines ouvertes : *awaits* quand l'une tranche une décision que son board
déclare, *asks* pour les autres (un questionnaire, une question libre, une boîte), *asks* l'emportant comme aujourd'hui. Une carte en pause
garde ses saisines et sort de « À vous » (ADR 0059). Ce qui a été tranché est un fait que la carte donne à son board pour la juger.

**D11. Ce qui reste des lignes.** Ce que le Directeur adresse à un agent sans attendre de réponse ne devient pas une saisine : la demande
d'artefacts, le commentaire sur une capture, le commentaire de revue, le message. Ce sont des lignes du journal, comme aujourd'hui.

**D12. Le Directeur seul tranche.** Un agent ouvre une saisine, ne la tranche jamais : le verbe qui répond reste refusé à tout agent
(`card.DENIED`, ADR 0065, D6). Déclaré, jamais prouvé (ADR 0018).

## L'ordre des tranches

Chaque tranche est une pull request à part, sous les 800 lignes, contre `next`.

1. **Le module** : sa table, ouvrir, répondre, clore (tranchée, périmée, sans suite), ses vues ; et la décision qu'un board déclare
   ouverte par le handler et tranchée par le Directeur à travers lui (D1 à D5, D12). La décision due disparaît.
2. **Le questionnaire** se tranche par une saisine (D6, selon la voie retenue).
3. **La ligne que le Directeur répond** devient une saisine (D7) ; l'activité et « À vous » se lisent des seules saisines (D10).
4. **Les boîtes d'un DAG** (D8).
5. **L'archivage** ferme les saisines (D9) ; il peut venir avec la tranche 1.

## Les gardes

- Le module dans les couches de `lint-imports` (à côté de Session, comme Artefact), un contrat « Saisine ne nomme aucune brique », ses
  fichiers protégés ; un test qui lit ses mots, comme ceux d'Artefact et de Journal.
- Son interface comptée dans `INTERFACE` ; celle de Card baisse à chaque tranche.
- La migration des questionnaires : `schema.lock` et un test qui ouvre un ledger d'avant.
- `test_every_write_is_refused_to_the_handler_of_another_card_and_leaves_the_journal_as_it_was` couvre les nouveaux verbes de Card.

## Ce qui reste ouvert

- **Le verbe qui ouvre une saisine** pour le handler, et sa forme dans la CLI (`debussy card refer` ?), à fixer avec la tranche 1 ; le
  gabarit du handler (`card-handler`) le dit, pas le core (ADR 0017 A12).
- **La page d'une carte et le panneau « Trancher »** (ADR 0025, carte 78) lisent les saisines au lieu des décisions calculées : leur
  forme suit la tranche 1.

## Options écartées

- **Laisser le protocole dans Card.** Quatre formes pour une seule chose, et c'est ce que la carte ne doit pas savoir.
- **Une saisine que le board ouvre à l'entrée dans l'étape.** Garderait la décision due (une saisine ouverte sans ses pièces) et ferait
  du board l'auteur d'une demande qu'il juge ensuite.
- **Une saisine rouverte d'elle-même au redépôt d'une pièce.** Une saisine porterait plusieurs verdicts successifs ; l'histoire se lit
  mieux en saisines closes, une par verdict.
- **Une saisine par question d'un questionnaire.** Écartée par le Directeur : un questionnaire se tranche comme un tout.
