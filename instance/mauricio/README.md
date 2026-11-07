# Mauricio

A minimal instance of the engine (lot S3, « one repository, N instances »,
docs/operating/instances.md, Roots): a name, one department (the governor), no
routine, no product yet, and every optional module of the tick switched off.
No secret lives here.

Start it from the engine's checkout:

    GUILDERY_INSTANCE=mauricio bin/tick

guildery.conf then takes `instance/mauricio/` as INSTANCE_DIR. The state
(runtime/, memory/, bridge/) lives at the root of the home, git-ignored: one
home per running instance.

Its other departments and its product (repository, checkout, release
notes, routines) come later; add them here, never in the engine.
