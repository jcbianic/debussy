# ADR 0077 — La bibliothèque de skills de l'instance : tirer un skill à sa version, le faire sien, l'écrire

**Statut** : accepté (2026-11-20), amendé par l'ADR 0092. Le Directeur, sur le prototype de trois écrans : « les skills sont tirés dans l'instance dans un dossier
qui n'est pas directement lu par les agents », « skills.toml peut être commité et l'instance est capable de télécharger les refs ? donc
les skills en eux-mêmes ne sont pas commités ? Ce qui fonctionne sauf si on veut changer les skills téléchargés, ou en écrire en partant
de zéro », puis « la variante A, écris l'ADR et fais ce qu'il faut pour que ça marche ». **Amende** l'ADR 0066, D1 et D2 ; laisse D3 à D5
intacts (l'isolation, le `CLAUDE.md` rendu, l'usage lu des sessions).

## Le problème

Avec l'ADR 0066, brancher une bibliothèque met tous ses skills au catalogue, tels que sa copie les tient. « Mettre à jour » relit les
copies : la session suivante de chaque agent reçoit la nouvelle version, que personne n'a relue. `skills.toml` n'est pas commité : une
autre machine de la même instance ne sait pas ce qu'elle doit avoir. Un dossier peut être une bibliothèque, mais il n'existe que sur la
machine où il est. Et rien ne permet de changer un skill venu d'une bibliothèque, ni d'en écrire un.

## Les décisions

**D1. Tirer un skill, c'est l'inscrire à sa version dans `skills.toml`, commité.** Une bibliothèque branchée ne donne rien : elle montre
ce qu'elle contient. Le Directeur en *tire* les skills qu'il veut. Un skill tiré est une ligne de `skills.toml`, comme un lockfile :

    [[source]]
    source = "anthropics/skills"

    [[skill]]
    name = "pdf"
    source = "anthropics/skills"
    path = "skills/pdf"          # son dossier dans la bibliothèque
    version = "3f9c2e1…"         # le commit de la bibliothèque, entier

`skills.toml` est commité avec le dépôt de l'instance ; le skill lui-même ne l'est pas. Debussy le télécharge dans son runtime,
`<runtime>/skills/pulled/<nom>@<version>/`, au moment où il est tiré, puis à la première session qui en a besoin sur une machine qui ne
l'a pas encore. Aucun agent ne lit ce dossier (ADR 0066, D3) : Debussy y prend les skills installés sur un agent pour assembler son
plugin. Seul un skill tiré ou écrit dans l'instance (D3) s'installe sur un agent ; installer un skill d'une bibliothèque le tire d'abord.

**D2. Mettre à jour, c'est relire puis choisir.** « Vérifier » relit les copies des bibliothèques. Un skill tiré a une *mise à jour*
quand son dossier diffère, dans la copie relue, de celui de sa version. Le Directeur la lit (le diff de son dossier, les agents qui
l'ont) et l'applique : sa ligne passe à la nouvelle version, ses agents l'ont à leur prochaine affectation, celles en cours gardent la
leur. Rien ne s'applique seul.

**D3. Un skill de l'instance vit dans `skills/`, commité.** Le dossier `skills/` du dépôt de l'instance (à côté de `agents/`) tient les
skills qu'elle possède : ceux écrits là, et ceux *faits siens*. Faire sien un skill tiré le copie dans `skills/<nom>/` ; sa ligne garde
`own = true` et sa provenance (`source`, `path`, `version`) : Debussy ne le télécharge plus et ne le met plus à jour, mais dit quand sa
bibliothèque a bougé depuis, et ce qui a changé, sans rien appliquer. Ce dossier n'est pas `.claude/skills` : Claude Code ne le lit pas,
seul Debussy le lit (ADR 0066, D3).

**D4. Un dossier n'est plus une bibliothèque.** Une bibliothèque est un dépôt Git : elle se télécharge partout où l'instance tourne. Un
dossier n'existe que sur une machine : ses skills vont dans `skills/`. Un dossier encore branché dans `skills.toml` est dit, sans
skill, et se débranche.

**D5. Les écrans : une page Skills de l'instance** (variante A du prototype). Dans Opération, la page Skills a trois onglets :
*Catalogue* (chaque skill des bibliothèques et de `skills/`, son état, ses agents), *Bibliothèques* (brancher, vérifier, débrancher),
*Mises à jour*. Un skill a sa page : son `SKILL.md`, ses fichiers, les agents qui l'ont (cocher installe), sa version et sa mise à jour,
« Faire sien », et l'édition du `SKILL.md` d'un skill de l'instance. L'onglet Skills d'un agent garde ce qu'il a installé et son usage.

**D6 (amendé les 2026-11-21 et 2026-11-23). Une bibliothèque peut se limiter à un dossier de son dépôt.** Un dépôt range souvent ses skills par
catégorie (`skills/engineering`, `skills/writing`) ; le Directeur n'en veut qu'une. Il écrit `owner/repo/<dossier>`, ou colle l'adresse
GitHub du dossier (`https://github.com/owner/repo/tree/<branche>/<dossier>`), que Debussy écrit sous la forme courte dans `skills.toml`.
Seuls les `SKILL.md` sous ce dossier sont au catalogue ; le `path` d'un skill tiré reste celui du dépôt. Une copie suit la branche par
défaut du dépôt et elle seule : une adresse qui en nomme une autre est refusée (BRANCH), comme un dossier que le dépôt ne tient pas
(NO_SUCH_FOLDER). Un dossier et son dépôt entier sont deux bibliothèques, une copie chacune. Une autre branche, et un dossier d'un dépôt
qui n'est pas sur GitHub, attendront leur besoin.

*Amendement du 2026-11-23.* Un dossier caché se branche (`owner/repo/.claude`) : Claude Code range ses skills dans `.claude/skills`. Le chemin
`.`, `..`, une partie vide et `.git` (quelle que soit la casse) restent refusés (BAD_SOURCE). Quand un même nom de skill existe sous un chemin
caché et sous un chemin visible, le chemin visible l'emporte (`skills/x` avant `.claude/skills/x`) ; entre deux bibliothèques, la première
branchée gagne, comme avant. Un lien symbolique qui sort de la copie n'est pas un dossier de la bibliothèque (NO_SUCH_FOLDER, rien n'est gardé,
ou le problème affiché d'une source déjà branchée) ; un lien qui reste dans la copie est suivi. Ce contrôle est un seul (`Upstream`), pour l'ajout,
la lecture et le compte du catalogue.

## Ce que ça change

- Les verbes de la bibliothèque (`Assignments.skills`) : `pull`, `upgrade` (appliquer une mise à jour), `own` (faire sien), `write`
  (écrire un skill), `edit`, `drop` (retirer un skill tiré, supprimer un skill de l'instance, refusé tant qu'un agent l'a installé),
  à côté de ceux de l'ADR 0066. Les commandes : `debussy skills pull|upgrade|own|write|drop`.
- Le module Git (ADR 0063) gagne ce qu'aucun agent ne peut faire à la place de Debussy : la version d'un dossier dans une copie
  (`revision`), un commit récupéré (`fetch`), un dossier extrait à une version (`export`), le diff d'un dossier entre deux versions
  (`changes`).
- Les skills installés avant cet ADR, qui ne sont ni tirés ni dans `skills/`, sont dits « plus au catalogue » sur l'onglet de l'agent :
  le Directeur les tire (`debussy skills pull --skill <nom>`), et ses sessions les retrouvent.

## Écarté

- **Commiter les skills tirés.** Le dépôt de l'instance porterait des copies qu'il ne maintient pas ; `skills.toml` suffit à les
  retrouver, comme un lockfile.
- **Des mises à jour appliquées d'office.** Le prototype le proposait par bibliothèque ; rien ne le demande encore, et ce serait revenir
  au problème.
- **Ignorer une version.** Une mise à jour qu'on ne veut pas reste dite ; on l'ignorera quand le besoin se montrera.

## Les risques

- Une bibliothèque qui réécrit son historique ou disparaît : le commit d'un skill tiré ne se récupère plus. Sur une machine qui l'a déjà,
  la copie reste ; sur une autre, la session part sans ce skill, et la page dit le problème. Le remède : tirer une autre version, ou
  faire sien le skill là où il est encore.
