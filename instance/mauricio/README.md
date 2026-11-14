# Mauricio

The instance of Debussy that works on **Libon Tempo** (`libon/Libon-Tempo`): it builds a card's branch and opens its pull request
onto `staging`, with no release train; merging and promoting to `main` stay the Director's.

Empty on purpose. What an instance is (what it configures, how it is declared, how it is carried by the core) is being redefined;
its files arrive with that definition. The former instance (its Tempo context, departments, prompts, logo) is in the branch `legacy`,
under `instance/mauricio/`.

## What the core changes for an instance

The core declares no agent. An agent of this instance is a file of its repository, `agents/<id>.toml`; the core lists an agent only
when it has a file or is played by an assignment. Debussy carries templates (the Board Master, the Card orchestrator, `hr`, the Instance
Master…): pull the ones this instance needs with `debussy instance agents list`, then `debussy instance agents pull --id <template>`;
`diff` compares a file with its template, `check` reads again the commands its files cite. A post whose agent has no file is served by a
generic agent, and the instance's attention says which template to pull.
