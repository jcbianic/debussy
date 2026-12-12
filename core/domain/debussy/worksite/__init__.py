"""The module Chantier (ADR 0083): where an owner works, apart from every other. A module of the domain, not a brick: it has no command,
no route and no screen of its own, and it names no brick: its owner is a key it is given, its repositories ids and paths it is told.

    sites = Worksites(root, pulls=gh.pull)       # `root`: where each owner has its folder
    sites.bench("12")                            # the owner's bench, `<benches>/12`, made now, in no repository; empty: none
    sites.open("12", ["", "api"])                # the owner's folder and its work folders, made now (`Place`); None: none could be
    sites.changes("work-12", [("", clone)])      # what a branch changed in each clone (`Changes`)
    sites.home("12")                             # the owner's folder, `<root>/12`, resolved and not made; empty with no root or at an atelier
    sites.tree(path)                             # what git says of a tree now
    sites.clone(path, drawn)                     # the shape of a clone (its trunk, its branches, the worktrees `drawn` names), no fetch, no lock
    sites.releases(clone, "owner/name")          # the release of each merged pull request: the first tag of the clone that holds its merge commit
    sites.pull(url, fresh)                       # the state of a pull request, kept a minute by the module Git, anew if `fresh`
    sites.clear("12")                            # the owner's folder gone, but the work folders whose work is not pushed: those kept, by path
    sites.serve("12", "app", run, cwd)           # a server launched on a work folder (`Server`), its port the OS's; `server` reads it, `stop` ends it
    sites.keys()                                 # the keys that have a folder or a bench here: what a counter of owners stays above
    sites.once("12", run, 120)                   # a command run to its end in the key's bench, ended past its delay (`Ran`)
    sites.servers()                              # the servers that live, with their key; `sweep(now)` judges every record and says what moved

    sites = Worksites(root, where=…, runners=runners)   # a key at an atelier: `open` and `clear` write the orders `site.open` and `site.clear`
    SitePerformer(folder)                        # the atelier's half: it performs those orders on `<folder>/sites`, with the same code, and clones nothing

    sites.changes("12", asked)                   # a key at an atelier is read on the seat's copy of its repository, never on a clone

Behind it: model.py (`Place`, `Changes`, `Server`, `Record`, `judge`: pure), service.py (`Worksites`, on the disk and the module Git), copies.py
(`Copies`, the seat's whole copies of the repositories it reads, `<root>/<owner>/<name>`, fetched at most once a minute) and performer.py (`SitePerformer`, the atelier's half of the orders `site.*`)."""

from debussy.worksite.model import Changes, Ran, Server
from debussy.worksite.performer import SitePerformer
from debussy.worksite.service import Worksites

__all__ = ["Changes", "Ran", "Server", "SitePerformer", "Worksites"]
