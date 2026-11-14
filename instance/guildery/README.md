# Guildery

The instance of Debussy that works on **Inklyne** (`jcbianic/inklyne`), a writing application with an AI coach: it turns the
Director's intent into small, reviewable pull requests on the product, under a release train, and the merge stays the Director's.

Empty on purpose. What an instance is (what it configures, how it is declared, how it is carried by the core) is being redefined;
its files arrive with that definition. The former instance (constitution, norms, departments and their studies, contexts,
systemd units) is in the branch `legacy`, under `instance/guildery/`.

## What the core changes for an instance

The core declares no agent. An agent of this instance is a file of its repository, `agents/<id>.toml`; the core lists an agent only
when it has a file or is played by an assignment. Debussy carries templates (the Board Master, the Card orchestrator, `hr`, the Instance
Master…): pull the ones this instance needs with `debussy instance agents list`, then `debussy instance agents pull --id <template>`;
`diff` compares a file with its template, `check` reads again the commands its files cite. A post whose agent has no file is served by a
generic agent, and the instance's attention says which template to pull.
