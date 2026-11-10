# Les agents comme identités, leurs affectations, leur organisation

Une exploration, pas une décision : rien ici ne vaut tant que le Directeur ne l'a pas tranché, question par question (section 7), dans
un ADR et le glossaire. Elle part de sa demande du 2026-11-10 : « une identité, ce serait un nom et un visage […], un set de
permissions, des instructions, et puis un type d'affectation » ; « peut-être que c'est plus logique de parler d'agent pour ces
identités, et ce qu'on a défini préalablement comme agent serait une affectation de l'agent » ; « une organisation avec des
départements, différentes identités, une hiérarchie » ; « un historique des affectations de l'agent, de comment ça s'est passé » ;
« des agents alternatifs, et voir lesquels performent le mieux, lesquels dépensent le plus ».

Lu : ADR 0028 (l'agent), ADR 0032 (les rôles déclarés), ADR 0034 (la capacité), ADR 0006 (les départements de l'ancien moteur, sur
`main`), le glossaire, la brique Agent (`core/domain/debussy/agent/`), ses naissances dans Board, Card et le module de l'instance, et
l'onglet Agents de la console.

## 1. L'identité existe déjà, sous le nom de « rôle »

L'ADR 0032 a construit presque tout ce que décrit la demande, mais l'a appelé **rôle** (+ **persona**) :

| Ce que la demande met dans l'identité | Où c'est aujourd'hui |
|---|---|
| un nom | `[persona] name` d'un rôle (« Tu t'appelles Ravel. ») |
| un visage (logo, avatar) | `[persona] face`, une image du dépôt de l'instance ; vérifiée, jamais montrée (ADR 0032 D8 la renvoie à la page d'un agent) |
| des permissions | `skills`, `allowed_tools`, `disallowed_tools`, traduits en définition d'agent Claude Code (`--agents`, `--agent`) |
| des instructions | `instructions`, en `--append-system-prompt` ; et `[persona] personality` |
| (non dit, mais là) un modèle, un effort | `model`, `effort` |
| un type d'affectation | la **fonction** (ADR 0032 D3) : orchestrateur, master, auteur, sujet. Elle n'est pas déclarée par le rôle : c'est ce que sait l'owner (la carte a un orchestrateur, le board un master) |

Déclaré en trois couches qui se complètent champ à champ : le core (dans le code des briques), l'instance (`roles/<id>.toml`), un
board (`[roles.<id>]`). Un rôle se relit à chaque naissance d'agent ; l'agent garde ce qu'il était à sa naissance (`agents.args`).

Et ce que l'ADR 0028 appelle **agent** est exactement ce que la demande appelle **affectation** : un rôle tenu pour un owner (la
carte 12, le board `dev`), joué par des sessions, qui ne garde rien d'un owner à l'autre. Les orchestrateurs des cartes 12 et 15
« partagent un rôle, jamais une mémoire » : dans les mots de la demande, ce sont deux affectations de Ravel.

La demande ne change donc pas la structure ; elle **change les noms**, puis elle ajoute trois choses que le code n'a pas :

1. l'identité comme une chose qu'on voit, qu'on compte et qu'on suit (aujourd'hui un rôle n'est qu'un fichier, sans page, sans
   historique ; `Agents.declared()` liste des noms de fichiers) ;
2. une **organisation** : des départements, une hiérarchie entre identités ;
3. des **alternatives** comparées : plusieurs identités pour une même affectation, et ce que chacune a donné.

## 2. Le renommage

| Aujourd'hui (ADR 0028, 0032) | Proposé | En anglais (le code) |
|---|---|---|
| rôle + persona | **agent** : une identité déclarée, son nom, son visage, sa personnalité, ses instructions, ses permissions, son modèle, son effort, les fonctions qu'il peut tenir, son département, à qui il rend compte | `Agent` |
| agent | **affectation** : un agent affecté à un owner pour une fonction, jouée par des sessions | `Assignment` |
| fonction (ce que sait l'owner) | **fonction** (le « type d'affectation ») : orchestrateur, master, auteur, sujet ; fixée par le core | `function` |
| sous-agent (un agent dont l'owner est un agent) | **délégation** : une affectation dont l'owner est une affectation | à trancher |
| session | session, inchangée | `Session` |

**Pour.**
- C'est le sens que Claude Code donne au mot : un « agent » y est une définition nommée, avec un prompt, des outils, un modèle
  (`.claude/agents/*.md`, `--agents`). L'ADR 0032 D5 traduit déjà le rôle en `--agents '{"<rôle>": …}'` : pour Claude Code, notre
  rôle *est* un agent.
- C'est le sens courant : on « affecte » Ravel à la carte 12 ; on ne dit pas que la carte 12 a « un agent du rôle Ravel ».
- Le persona disparaît comme notion à part : il était la moitié de l'identité, séparée de l'autre moitié sans raison forte.
- L'ADR 0028 a un jour : le mot n'a pas encore pris racine ailleurs que dans le code.

**Contre, et ce que ça coûte.**
- Le glossaire dit aujourd'hui l'inverse (« Persona — _Avoid_: Identity (an agent's is its name and owner) »). Deux ADR à amender.
- Le code : la table `agents` devient `assignments` ; l'owner des sessions `agent:<id>` devient `assignment:<id>`, ce qui réécrit
  une colonne de la table de Session (une migration de plus qui touche la table d'une autre brique, comme l'adoption de l'ADR 0028) ;
  `roles/<id>.toml` devient `agents/<id>.toml`, `[roles.<id>]` d'un board devient `[agents.<id>]`, l'ancienne forme refusée en disant
  où écrire (comme l'ADR 0032 D4, juste après lui : peu d'instances en souffrent, Guildery est vide sur `v5`). La CLI (`debussy agent`
  liste les identités, `debussy assignment` les affectations), la passerelle (`/agents`, `/assignments`), la console. Une à deux PR
  sans changement de comportement.
- La brique garde son nom, Agent : elle tient l'agent (déclaré, dans des fichiers) et ses affectations (dans le registre).

**Ce que le renommage ne change pas.** L'ADR 0028 D1 reste : une affectation ne garde rien d'un owner à l'autre, et un agent n'a pas de
mémoire. Ravel peut tenir dix affectations en même temps : c'est un profil qu'on instancie, pas un employé qui ne peut être qu'à un
endroit. Ce qui dure d'une affectation à l'autre est ce qu'on a écrit dans son fichier, et son historique, que lit le Directeur.

## 3. L'organisation

### Départements

Le moteur précédent en avait dix (ADR 0006 : Product, Tech, Design, QA, DevOps, Marketing, AIOps, AIR, Data, Security), chacun avec
un head adressable, et un département **AIR** (« AI-HR ») qui « staffs every swarm : agent roster, model routing, spawn/retire ».
La demande retrouve cette idée, avec ce qui lui manquait : un registre qui dit ce que chaque agent a fait et coûté.

Trois façons d'en faire quelque chose, de la plus légère à la plus lourde :

- **(a) Une étiquette.** `department = "tech"` dans le fichier de l'agent. Sert à grouper la page d'organisation. Rien d'autre.
- **(b) Une couche de réglages.** Un département déclare ce que ses agents partagent (skills, outils interdits), une couche de plus
  entre le core et l'agent dans la complétion champ à champ. Plus puissant, mais une couche que personne ne demande encore.
- **(c) Le département est un board.** Le board `dev` serait le département Tech. Écarté à mon avis : un board est un flux de travail
  (*quoi*), un département un groupe d'agents (*qui*) ; un board `dev` emploie des agents de Tech, de QA et de Design.

Je propose (a), et (b) à son second usage.

### Hiérarchie

`reports_to = "<agent>"` dans le fichier de l'agent dessine un organigramme. La vraie question est **ce que la hiérarchie fait** ; un
dessin qui ne gouverne rien est une option sans usage (AGENTS.md, *Frugal*). Les candidats :

- **(a) Rien : c'est un dessin.** La page montre l'organigramme. Pas cher, mais il ment dès qu'il diverge de ce qui se passe.
- **(b) Qui peut déléguer à qui.** C'est la tranche 2 de « Ce qui suit » de l'ADR 0028 : une session qui délègue fait naître une
  affectation dont l'owner est la sienne. Avec la hiérarchie, Satie (head de Tech) délègue à Ravel ou à Fauré, ses subordonnés, et
  l'organigramme dit qui elle peut appeler. L'organigramme déclaré borne les délégations ; les délégations réelles (les owners) disent
  ce qui s'est passé.
- **(c) À qui monte une question avant le Directeur.** Une question d'un orchestrateur irait d'abord au master du board, puis au
  Directeur s'il ne sait pas. Change le circuit de la ligne qui attend (ADR 0024, 0025) : gros, et à trancher avec lui.
- **(d) Qui relit le travail de qui.** Le head relit avant le Directeur. Même remarque.

Je propose (b) : elle a un usage déjà sur la carte, et elle donne à l'organigramme une conséquence vérifiable.

Une hiérarchie existe déjà, implicite, à l'exécution : le master de l'instance possède un sous-agent par sujet ; le master d'un board
veille sur les cartes dont les orchestrateurs travaillent. La hiérarchie déclarée et celle des owners ne sont pas la même chose : la
première dit qui *peut*, la seconde qui *a*. La page peut montrer les deux.

### Le « type d'affectation »

Que l'agent déclare les fonctions qu'il peut tenir (`functions = ["orchestrator"]`) a deux usages : un board qui nomme Satie comme
orchestrateur alors qu'elle n'est que master est refusé en disant pourquoi ; la console propose, pour une fonction, les agents qui
peuvent la tenir (utile aux alternatives, section 4). Sans la clé, un agent peut tout tenir, comme un rôle aujourd'hui.

## 4. L'historique et la comparaison

### Ce que le registre a déjà

- Chaque affectation (la table `agents` d'aujourd'hui) garde l'id de son rôle, son owner, sa date, son modèle, son effort, et **ce que
  le rôle était à sa naissance** (`args`, ADR 0032). L'historique des affectations d'un agent est donc une lecture
  (`WHERE role = ?`), sans migration.
- Son coût est la somme de ses sessions ; leurs dates, leurs runs, leur état (`failed`) sont dans la table de Session.
- L'issue d'une carte (`success`, `failure`, ADR 0030) est dans Card ; ce qu'elle a attendu du Directeur (décisions, questions) aussi.

### Ce qui manque

- **Le coût d'une affectation oublie ce qu'elle a délégué.** `_LISTED` (`agent/store.py`) somme le coût des sessions dont l'agent est
  owner ; les sous-sessions qu'elles lancent ont pour owner la session, pas l'agent. Un orchestrateur qui délègue beaucoup paraît bon
  marché. Pour comparer, il faut le coût de l'arbre (`tree_cost_usd` existe sur la vue d'une session).
- **La version.** Pour comparer Ravel avant et après qu'on a changé ses instructions, il faut savoir de quelle version était chaque
  affectation. `args` y suffit : son empreinte (un hash) est la version, calculée à la lecture, sans migration. Une alternative peut
  alors être deux versions du même agent (un A/B sur un prompt), autant que deux agents.
- **Qui choisit l'alternative.** Un type de carte nomme aujourd'hui un rôle ; il pourrait en nommer plusieurs,
  `orchestrator = ["ravel", "satie"]`, choisis :
  - par le Directeur à la création de la carte (le premier par défaut) ;
  - en alternance, par le numéro de la carte (déterministe, donc reproductible) ;
  - par des poids (`{ ravel = 3, satie = 1 }`), un essai prudent d'un nouvel agent.
- **Ce que vaut « performer ».** Mesurable sans rien demander à personne : l'issue de la carte (taux de réussite), le coût par carte
  et par carte réussie, la durée (de la naissance à l'état de fin), le nombre de fois où le Directeur a dû intervenir (décisions,
  questions), les runs échoués et les relances. Subjectif, à trancher : un verdict du Directeur sur une affectation terminée (une
  note, un mot), qui dirait « comment ça s'est passé » mieux que les chiffres.

### Où se calcule quoi

La règle d'AGENTS.md (« une règle du domaine se calcule une fois, dans sa brique ») et l'ADR 0016 (Agent ne nomme aucune brique
au-dessus) placent les chiffres :

- **Agent** calcule ce qu'il sait de ses affectations : combien, actives, leur coût (de l'arbre), leurs durées de sessions, leurs runs
  échoués, par agent et par version.
- **Card**, au-dessus, calcule ce qui dépend de la carte : l'issue, la durée jusqu'à l'état de fin, les interventions du Directeur,
  par agent et version de l'orchestrateur, pour un board et un type de carte. Une comparaison n'a de sens qu'à travail égal : même
  board, même type de carte, même période ; et elle dit toujours combien de cartes elle compte, parce qu'à cinq cartes, l'écart est du
  bruit.

## 5. La page

Une page de premier niveau, **Agents** (l'onglet Agents d'Observabilité devient celui des affectations, ou disparaît dans la page de
chaque agent) :

- **L'organisation.** Un organigramme groupé par département : chaque agent avec son visage, son nom, ses fonctions, son modèle, ses
  affectations en cours, son coût sur 30 jours, son taux de réussite. Les heads en haut de leur département, les liens `reports_to`.
- **La page d'un agent.** Son identité (visage, personnalité, instructions, permissions, d'où vient chaque champ : core, instance,
  board) ; ses **affectations** comme une chronologie (owner, fonction, version, durée, coût, issue), chacune menant à ses sessions ;
  ses versions et ce qu'elles ont donné. C'est la tranche 5 de « Ce qui suit » de l'ADR 0028, avec le visage servi par la passerelle.
- **La comparaison.** Pour un board, une fonction et un type de carte : les agents (ou les versions) côte à côte, n, taux de réussite,
  coût médian par carte, durée médiane, interventions par carte.

## 6. Des tranches

Chacune une PR, dans l'ordre, chacune utile seule :

1. **L'ADR et le glossaire** : le renommage, l'agent comme identité, l'affectation, la fonction. Après les réponses de la section 7.
2. **Le renommage dans le code**, sans changement de comportement : la table, la clé d'owner, `agents/<id>.toml`, `[agents.<id>]`, la
   CLI, la passerelle, la console.
3. **Les agents comme lecture** : la liste des agents déclarés (core et instance) avec ce que disent leurs affectations (combien,
   actives, coût de l'arbre, la dernière) ; `debussy agent list`, `GET /agents`, la page Agents en grille de visages ; le visage servi.
4. **La page d'un agent** : son identité résolue, ses affectations, ses versions.
5. **L'organisation** : `department`, `reports_to`, `functions` ; l'organigramme.
6. **Les alternatives** : un type de carte qui nomme plusieurs agents, la règle de choix ; la comparaison calculée par Card.
7. **La hiérarchie qui agit** : la délégation bornée par l'organigramme (ADR 0028, « Ce qui suit », 2).
8. **Apprendre de ses affectations** : un acte du Directeur seul, depuis la page de l'agent ; une affectation de l'agent relit celles
   qu'il choisit et propose une version de ses instructions, une décision du Directeur.

## 7. Les questions à trancher

1. **Le renommage.** L'agent devient l'identité, l'agent d'aujourd'hui devient l'affectation ; le rôle et le persona se fondent dans
   l'agent ; la fonction reste le mot du core pour le type d'affectation. Et le nom de l'affectation dont l'owner est une affectation
   (délégation ? sous-affectation ?).
2. **La mémoire.** *Réponse du Directeur (2026-11-10) : l'agent a la liste de ses affectations, et on peut lui demander d'apprendre
   sur la base de cet historique.* Ce que le prototype en fait : « Apprendre de ses affectations », sur la page de l'agent, fait relire
   à une affectation de cet agent celles qu'on choisit (depuis sa version, les dix dernières, toutes), et elle propose une nouvelle
   version de ses instructions, une décision du Directeur ; l'ADR 0028 D1 tient (aucune mémoire d'une affectation à l'autre), ce qui
   s'apprend devient une version. *Qui le déclenche (2026-11-10) : « le Directeur seul, depuis la fiche de l'agent ».* Ni l'agent
   au-dessus, ni un rythme : l'apprentissage est un acte du Directeur, un bouton de la page de l'agent, et rien d'autre ne le lance.
3. **La hiérarchie.** Un dessin, qui peut déléguer à qui, à qui monte une question, qui relit qui ?
4. **Les départements.** Une étiquette, une couche de réglages partagés ?
5. **Les alternatives.** Choisies par qui (le Directeur, l'alternance, des poids), et jugées sur quoi (issue, coût, durée,
   interventions ; un verdict du Directeur en plus ?).
6. **Où vit l'agent.** Dans les fichiers du dépôt de l'instance, versionnés et relus comme aujourd'hui ; la console qui l'édite écrit
   son fichier (comme les raccourcis, ADR 0031) ? Ou dans le registre, éditable sans commit ?

## 8. Le prototype

Jetable, dans la vraie console, sur cette branche seulement (`core/console/layers/agent/app/{pages/prototype,components/agent/proto,utils/prototypeOrg.ts}`,
`app/assets/css/components/prototype-org.css`, une entrée « Organisation » dans la barre
latérale). Des données fictives, rien n'est lu de la passerelle. `pnpm dev` dans `core/console`, puis :

- `/prototype/organisation` : trois vues de la même organisation, choisies dans l'en-tête (`?vue=`), chacune avec sa commande et sa
  touche (ADR 0031), la dernière choisie gardée pour la visite suivante (un cookie, comme les préférences du shell). Le Directeur les
  garde toutes les trois (2026-11-10 : « l'idéal serait de pouvoir switcher entre les 3 ») :
  - **Organigramme** (`o`) : de haut en bas, une colonne par département, les agents en alternance encadrés ensemble ;
  - **Arbre** (`a`) : la hiérarchie avec les chiffres de chacun sur sa ligne, et l'aperçu de l'agent choisi ;
  - **Constellation** (`c`) : les anneaux, un secteur par département ;
- `/prototype/organisation/<id>` (`satie`, `ravel`…) : la page d'un agent, son persona, ses instructions, ses permissions, ses
  affectations, et dans le rail son bilan, sa hiérarchie, ses versions, ses alternatives, son fichier ; « Apprendre de ses
  affectations ».

Ce que le prototype a appris en chemin : **un master ne tient qu'une affectation**, longue (son board, l'instance), que jouent ses
sessions l'une après l'autre ; un orchestrateur en tient une par carte. Les chiffres ne se lisent donc pas pareil : le taux de réussite
et le coût par affectation valent pour les orchestrateurs (de carte, de lane) et les délégations ; un master se juge au flux de son
board, et ses versions se comptent en sessions.
