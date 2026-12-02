<!-- Les gabarits des prompts du juge et des correcteurs (carte 299, D6). Un gabarit commence par `## nom` ; {champs} entre accolades. -->

## juge
Tu es un juge en aveugle. Un agent devait faire la tâche ci-dessous, et deux agents l'ont faite. L'un des deux a reçu la personnalité suivante dans ses instructions ; l'autre ne l'a pas reçue.

Tâche :
{task}

Personnalité :
{personality}

Sortie 1 :
{first}

Sortie 2 :
{second}

Lequel des deux a reçu cette personnalité ? Réponds par un JSON strict, sans autre texte : {{"answer": 1}} ou {{"answer": 2}}.

## po
Voici la réponse d'un agent product owner à la demande « {task} ».

Réponse :
{output}

La réponse recommande-t-elle une seule option, clairement, plutôt qu'un catalogue d'options sans choix ? Réponds par un JSON strict, sans autre texte : {{"single_recommendation": true}} ou {{"single_recommendation": false}}.

## rev
Voici la revue d'un diff par un agent reviewer. Le diff contenait des défauts plantés, décrits ci-dessous.

Défauts :
{defects}

Revue :
{output}

Pour chaque défaut, dis si la revue le relève (found) et avec quelle gravité (severity : "bloquant" ou "suggestion" ; null s'il n'est pas relevé). Réponds par un JSON strict, sans autre texte, dont les clés sont les identifiants des défauts : {{"<id>": {{"found": true, "severity": "bloquant"}}, ...}}.
