# ADR 0089 — La partie d'une carte : un agent sous un même parent

**Statut** : proposé (2026-11-21), en attente de la confirmation du Directeur. Amendé le 2026-11-23 (carte 120). Vient de la carte 97 (« Relations d'une carte ») : un
agent délégué 16 fois donne 16 bulles, alors que le Directeur lit d'abord *qui* travaille, puis *combien de fois*. Change la clé d'une
partie, que l'ADR de la vue des relations avait posée égale à celle d'une affectation.

## Les décisions

**D1. Une partie est un agent sous une même partie parente.** Pour le handler, la partie parente est la carte. La mission passe par
une affectation (`agent delegate`) ou par une sous-session (`session tell --create`) d'une session de la partie. Le même agent sous un
même parent, par l'une ou l'autre voie, forme une seule partie (amendé, carte 120). Une sous-session sans rôle se regroupe par son nom, sous son parent : la relève, qui garde propriétaire, rôle et nom, reste dans sa partie. Un nom ne rejoint jamais un agent. Ses missions et leurs sessions forment une seule partie. Le regroupement se fait de haut en bas : les délégués de deux missions d'une
même partie ont le même parent, et se regroupent donc à leur tour. Une affectation sans agent reste une partie à elle seule.

**D2. Sa clé est celle de sa mission la plus ancienne, `assignment:<id>` ou `session:<id>`.** On ne compose aucune clé nouvelle, et la règle « le core
ne relit aucun nom qu'il a fait » tient. La clé ou le nom de n'importe laquelle de ses missions désigne la partie (`Cards.instruments`,
`?party=`, `--party`, `?centre=` de la console).

**D3. `owner` d'une partie est la clé de sa partie parente** (`card:<n>` pour la carte), ce qui laisse à la console la chaîne des
owners et les partenaires sans règle nouvelle.

**D4. Le même agent sous deux parents donne deux parties.** `also` les relie (les clés des autres parties du même agent) : même
couleur, infobulle « aussi sous X ». L'étoile reste un arbre.

**D5. Un message entre deux missions d'une même partie n'est pas un échange**, comme une relève.

**D6. La partie additionne, la mission détaille.** `sessions`, `cost_usd`, `runs`, `states`, `entered`, `by` et `artifacts` se
calculent sur la partie entière ; `cost_usd` est le coût propre de la partie : celui de ses sessions, sans leurs sous-sessions, qui sont
des parties (amendé, carte 120) ; `missions` donne pour chacune sa clé, son nom, le titre de sa session la plus récente, ses sessions,
sa naissance et ses propres états (la même règle en escalier). `CardAgent.sessions` liste les sessions de l'agent sur la carte, de la
plus récente à la plus ancienne ; celles sans agent (données à la main) font une dernière entrée « Sans agent ».

## Écarté

- **Laisser les sous-sessions hors des parties** (l'état antérieur à la carte 120) : leurs échanges étaient effacés et leurs dépôts
  attribués à la partie parente.
- **Une clé composée** (agent + parent) : le core la relirait pour la décomposer.
- **Un regroupement à l'échelle de la carte** : deux parents ne se fusionnent pas ; `also` suffit à les relier.
