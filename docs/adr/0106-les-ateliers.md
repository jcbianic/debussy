# ADR 0106 — Les ateliers : le registre des lieux où tournent les runs

**Statut** : accepté (2026-11-30), le Directeur : Go du cadrage de la carte 248 ; livré par la pile T4.2a, T4.2b, T4.3a, T4.3b, T4.4. Amendé par la carte 300 (D1, D4, D8, D9 précisées ; D11 et D12 ajoutées). Cet ADR est écrit
avec la première tranche (le registre) et dit déjà ce que les suivantes tiendront. Il a pris le premier numéro libre sur `next` au moment
du commit : 0105 est réclamé par trois pull requests ouvertes (#1049, #1064, #1066). Amende l'ADR 0090 (le routeur), l'ADR 0049 (le
plafond du siège), l'ADR 0075 (le jeton de run) et l'ADR 0083, D3 (le clone par défaut). Amendé par la carte 348 (ce que le glossaire ne dit plus).

## Le contexte

Tout run tourne sur la machine du siège. Le handler d'une carte ne peut donc pas se servir de la machine, des dépôts ni du compte de son
Directeur. La carte 225 (T5) attend un registre d'ateliers sur `next`.

## Les décisions

**D1. Les noms suivent le glossaire.** `Runner` (atelier) et `Hub` (siège) ; `Start.runner`, `sessions.runner`, `debussy runner
join|serve|list`, la clé `runner:<id>`. Aucune classe `Runner` (collision avec `AgentRunner`), ni `Atelier`, `Gateway`, `Channel`,
`Executor`, `Worker`, `Handler`. « Canal » se dit **ordre** : *Channel* est le canal stable/nightly du runtime.
*Précisé par la carte 300 :* dans `runners`, `Order`, `Taken` (l'ordre et son secret), `Report` ; le port `Hub` (ce qu'un atelier demande à son siège), avec ses adaptateurs `HubInMemory` et `HubHttp` ; le port `Performer` (une famille d'ordres côté atelier) ; `serve(hub, performers, folder).turn()`. Dans Session, `Remote` (`session/remote.py`, la branche atelier de `Harnesses`) et `RunPerformer` (`session/performer.py`) ; dans Worksite, `SitePerformer`.

**D2. Un module sous les briques, `debussy.runners`.** Il prend une couche juste au-dessus du kernel et n'importe que lui. Il porte le
registre (cette tranche) et les ordres (T4.2b), parce qu'un ordre s'adresse à un atelier du registre et que prendre ses ordres vaut
battement. La table `runners` a pour colonnes `id`, `director`, `name`, `joined_at`, `seen_at`, `retired_at`, `protocol`, `ready` et
`token_hash` ; un Directeur n'a qu'un atelier vivant (index unique partiel).

**D3. Un seul routeur** (amende 0090). `Harnesses` route d'abord par atelier, puis par harnais ; sans `Remote`, un lancement pour un
atelier échoue en disant « pas encore joignable ».

**D4. Un atelier silencieux est une porte, `ABSENT`**, qui retient le message avec sa raison (les `hold_*`) ; ce n'est pas un run
`starting` qui ne finit pas. Un run déjà pris dont l'atelier se tait reste `running` jusqu'à T7 (*lost*).
*Précisé par la carte 300 :* un atelier est silencieux passé `HEARD_S` (90 s, trois battements de 25 s) ; la barrière `ABSENT` est la première des barrières souples et dit « silencieux depuis… ». Un ordre non pris dont l'atelier devient silencieux est annulé, `observe` rend `withdrawn`, le run échoue et ses messages attendent de nouveau. `Runners.order` refuse aussi `ABSENT` : la barrière et l'écriture ne sont pas sous le même verrou. Aucun ordre n'est écrit pour un atelier absent.

**D5. Le siège, c'est `''`** : l'id de sa ligne, `director = ''`, le travail partagé, inséré par la migration. `of(login)` rend l'atelier
vivant du Directeur, sinon `''`. Un Directeur dont l'atelier est silencieux ne retombe jamais sur le siège : aucune dépense ne passe sur
le compte du siège. Le plafond, les limites et le budget (amende 0049)
se comptent par atelier : les runs d'un atelier ne retiennent que lui (carte 225, T5a). *Amendé par la carte 225 : le budget comptait
d'abord tout ; il compte désormais les runs de l'atelier seul, et `DEBUSSY_CAP` ne vaut que pour le siège, un autre atelier prenant son
réglage, sinon 4.* Les réglages de `session_ceilings` sont une ligne par atelier (la clé `runner`), l'ancienne ligne unique devenant celle du
siège. Seul le Directeur d'un atelier règle le sien ; le siège, n'importe quel Directeur ; chaque réglage est signé sur sa propre ligne
(`set_by`, `set_at`), Session n'écrivant pas au Journal. Le quota du siège ne retient aucune session d'un atelier.

**D6. Une session ne change jamais d'atelier.** `Start.runner` est validé à la tell (`NOT_FOUND`, `RETIRED`), la relève et les
délégations le gardent. Hors du siège, un cwd est une clé `runtime:` : `local:` et `instance:` sont refusés.

**D7. `join`.** Depuis le dossier d'un atelier existant (id et jeton présentés), le jeton est renouvelé et l'id gardé ; depuis un autre
dossier, l'id est neuf et l'atelier précédent du Directeur est retiré. `PROTOCOL = 1` : un autre numéro est refusé (`PROTOCOL`, avec les
deux numéros). Seul le sha256 du jeton d'atelier est gardé.

**D8. Le jeton de run est frappé à la prise** (amende 0075). L'ordre ne le porte jamais et le ledger ne le garde jamais en clair.
*Précisé par la carte 300 :* `Runners.take` frappe le secret et ne garde que son sha256 (`taken_with`) ; une reprise en frappe un neuf et l'ancien ne prouve plus rien. `bearer` cherche par `runs.token_hash`, puis par `runners.taken_with`, et reste le seul vérificateur.

**D9. La porte** est une seconde écoute en TLS à certificat auto-signé et empreinte épinglée, vérifiée avant tout octet envoyé.
*Précisé par la carte 300 :* `[runners] listen` prend les refus de `[listen]` (ADR 0107) ; la porte ne sert que `/runners/*` (sauf `GET /runners`, qui est du Directeur) et `/cli`.

**D10. Un atelier se lit par son nom**, celui de la machine ; son id (un uuid) n'est jamais montré. Celui du siège se lit « siège ».

**D11. Le diff d'une carte à l'atelier se lit sur la copie du siège** (carte 300). `Worksites.changes` lit une clé d'atelier sur la copie
que garde le siège (`DiffSource.copied`) : le diff reste un diff. Le panneau dit « à l'atelier X » et depuis quand il a été lu ; sans tête
(rien de poussé), il dit « à l'atelier X : rien de poussé » plutôt qu'un diff vide, que personne ne prendrait pour un travail nul. Le serveur
de carte est refusé (`AT_RUNNER`) jusqu'à T6c.

**D12. Le lanceur d'un run d'atelier** (carte 300). `kernel/work.py` parle HTTPS épinglé : l'URL de la porte et l'empreinte sont ses
constantes, et il compare l'empreinte avant tout octet. `/cli` reçoit en plus `files` : le contenu de chaque mot d'`argv` qui nomme un
fichier régulier relatif sous le cwd du client, borné comme les fichiers joints. Le siège les recrée aux mêmes chemins relatifs dans un
dossier jetable et y lance la commande. Les verbes de la machine (`run`, `test`, `card artifact --run`) sont refusés depuis un run
d'atelier (exit 3, « pas encore à l'atelier : T5 »).

**Le sens de la connexion.** C'est toujours l'atelier qui appelle le siège : aucun port n'est ouvert chez le Directeur.

## Ce qui la ferait revenir

Un atelier joignable par le siège, ou une session qui change d'atelier.

## Amendement du 2026-12-04 (carte 348) : ce que le glossaire ne dit plus

Le glossaire garde ce que le mot est ; le détail qu'il portait vit ici.

- **Un ordre est donné dans l'ordre, pris une fois, fini une fois.** Le siège écrit les ordres d'un atelier ; `pending(after)` les rend dans
  l'ordre où ils ont été donnés, `take` ne prend un ordre qu'une fois (le secret de la prise est frappé alors, D8) et `report` ne le dit
  fini qu'une fois, après sa prise. La sortie d'un ordre est poussée par décalage (`push(order, offset, data)`) : une même poussée
  rejouée ne change rien, un trou est refusé (`runners/hub.py`, `runners/service.py`). Une clé, par laquelle celui qui l'a écrit le retrouve,
  et un corps opaque accompagnent le genre `<famille>.<verbe>`.
- **Le lanceur, côté siège.** Le lanceur reste le client de la passerelle de l'ADR 0075 (amendement de la carte 221) : chaque commande part
  avec son jeton de run, il n'ouvre jamais le ledger ; D12 dit ce qu'il devient dans un atelier.
