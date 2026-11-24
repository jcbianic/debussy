# ADR 0026 — A sub-session is a module of the Session brick, not a brick

**Status**: accepted (2026-11-08, the Director: « go pour le plan »). Design note: `docs/operating/session-dag.md`.
*Numbered 0015 until 2026-11-09 (0023 to 0025 were taken meanwhile), a number the instance's ADR carries too.*
*Amended by ADR 0016*: the links are made by the brick (`Tree.links`), not by each reader; the CLI and the console only show them.
*Amended on 2026-11-09* (the Director, plan #219: « Session prévient »): when a run of a sub-session ends (done, failed or lost; a run
stopped on purpose tells no one), the pass tells its owner which run, how it ended and the end of its result, in the sub-session's name (the end of its run is its
last word, and the message belongs to their link, not to a party of its own in the tree). A
session that delegated is woken to go on, rather than counting on the sub-session to report: an agent that forgets no longer stalls
what waits on it. It stays inside Session: an owner that is not a session (`card:12`) is told nothing.

To show a session's DAG (its sub-sessions, and word for word what a mother and her sub-session said to each other), we read what the
Session brick already records: a sub-session is a session whose owner is a session, the messages are its `messages`, the runs its
`runs`. So the tree is a private module of the brick (`session/tree.py`, pure) behind one more read, `Sessions.tree(key)`, and one
start option (`title`; `role` already exists); the CLI (`debussy session tree`), the gateway (`GET /sessions/{key}/tree`) and the console (a sequence
diagram in the session layer) only relay it.

**Considered options.** A brick of its own (ADR 0014 would allow it, above `debussy.session` in the import contracts) was rejected:
it would have no word, rule or memory of its own. A sub-session *is* a session; « the owner is fixed at creation » and « the sender is
derived » are rules of Session's `tell`, inside its transaction; a second brick would either double the ownership link or read
Session's tables in joins and couple itself to their schema, and delete it and nothing reappears but in Session.

**Consequences.** A link points to session **ids**, never names (names are freed by archiving and taken again): `v5` already keeps
the owner and the requester by id (`owner_ref`, `Caller.ref`); a message's sender joins them (`messages.sender_kind`, `sender_ref`);
names are resolved at read. The day delegation gets a life of its own (a contract: a brief, an expected deliverable,
an acceptance, a state apart from the runs; parties that are not sessions), that is a brick, most likely **Card**, which will read the
tree through `sessions.tree(...)` and lay its stages on it, as the former engine did. Session never knows the card.

## Amendement du 2026-11-23 (carte 131)

Une session dont la famille a pour racine un propriétaire d'une brique au-dessus (`<kind>:<ref>`, ni `director` ni `external`) ne crée
aucune session par son nom : `tell` lui refuse la création (`FREE_SESSION`, exit 3), écrit à la trace, rien n'est créé. Le Directeur,
ses sessions et leurs sous-sessions gardent `--create` ; l'adresse par propriétaire et rôle, celle d'Agent, n'est pas touchée. Session
ne dit pas comment déléguer : les instructions de l'agent le disent (`agent delegate`).
