"""cli: the entry points of the bin/ scripts that moved into services.

One module per command (`pr_size`, `release_merge`, ...): `main(argv, *, prs=None, home=None) -> int` parses
the arguments, calls the service and turns its answer into the script's messages and exit code. The
script in bin/ only puts `src/` on sys.path and calls it.
"""
