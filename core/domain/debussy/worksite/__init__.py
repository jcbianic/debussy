"""The module Chantier (ADR 0083): where an owner works, apart from every other. A module of the domain, not a brick: it has no command,
no route and no screen of its own, and it names no brick: its owner is a key it is given, its repositories ids and paths it is told.

    sites = Worksites(root, pulls=gh.pull)       # `root`: where each owner has its folder
    sites.open("12", ["", "api"])                # the owner's folder and its work folders, made now (`Place`); None: none could be
    sites.changes("work-12", [("", clone)])      # what a branch changed in each clone (`Changes`)
    sites.tree(path)                             # what git says of a tree now
    sites.pull(url, fresh)                       # the state of a pull request, kept a minute by the module Git, anew if `fresh`
    sites.clear("12")                            # the owner's folder gone

Behind it: model.py (`Place`, `Changes`, pure), service.py (`Worksites`, on the disk and the module Git)."""

from debussy.worksite.model import Changes
from debussy.worksite.service import Worksites

__all__ = ["Changes", "Worksites"]
