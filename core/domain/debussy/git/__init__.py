"""git: what Debussy still asks of git and GitHub itself, gathered in one module (not a brick: it names none, and has no table). The
rest, an agent does: it clones, branches, commits, pushes and opens its pull requests, and says what it declares (ADR 0063). Nothing else of the
core runs `git` or `gh` (`test_the_core_runs_git_only_in_its_module`), names a git command to an agent (`test_the_core_tells_no_agent_a_git_command`)
or composes the arguments of a verb it has (`test_the_core_composes_no_argument_of_a_verb_the_module_git_has`). Here:

    from debussy.git import Gh, branch_changes, locate
    Gh(gh).issues(repository, state, assignee, milestone, labels=…)   the issues of a repository on GitHub, read by `gh` (to arm a card from one);
                                             what `gh` said is kept 60 s in memory, `fresh=True` reads anew, an error is never kept
    Gh(gh).pull(url)                         the state, title, head and base of a pull request, or None (what a link deposited shows, and
                                             what a diff is read on, card 189)
    Issue, IssueProject, Pull, is_pull       what GitHub says, and whether an address is a pull request's
    pulled(url)                              the repository (`owner/name`, lower case) and number a pull request's address says, or None
    branch_changes(repo, head, base)         what a head changed against a base in a clone, the two refs asked as `Ref`s: files of numbered
                                             rows (`FilePatch`), its last commit, and for each ref what was found or where it was looked
                                             for (`BranchChanges`, never None: git that does not answer is `answered=False`)
    locate(files, path, side, line, end=None)  where a line (or a range of lines) of those files is: what a comment on the diff is made on
    head(repo, ref)                          the short id of a commit, or None when git cannot say
    history(repo, path, limit)                the last commits of one file, each with its diff; None with no repository (card 677)
    standing(root); forward(root)            the instance's root before it is aligned (its branch, what it lacks and has, the files modified and
                                              untracked), and its fast-forward alone to the remote's default branch (card 331, ADR 0064 D5)
    tags(url)                                Debussy's own versions: the tags its repository publishes
    clone(url, folder); update(folder)        a shallow copy of a repository, and that copy brought up to date (a library of skills);
                                              `clone(…, whole=True)`, every branch and no working tree: the seat's copy of a repository to read
    refresh(folder, prune, remote)            a copy's origin fetched (pruned, unless `prune=False`: a clone's; `remote=None`: the remote its branch
                                              follows), 30 s at most, under the repository's lock a push may share: whether it worked (cards 226, 250, 343)
    position(folder)                          where a folder stands against the branch it follows (`Position`): commit, branch, upstream, behind,
                                              ahead, the first five commits to pull, tracked files modified, last fetch, the command that pulls;
                                              one local read, no network, no lock, nothing moved; `answered=False` when there is no repository (card 343)
    review_payload(sha, body, placed, prefix)  the body of a review GitHub takes, `COMMENT`, its comments on their lines (card 545)
    READS                                     the Bash patterns a read-only agent may run (declared, not proven), which build.py hands to Agent
    tagged(repo)                              each commit a tag brings and the first tag that holds it, read by ranges (a card's release)
    revision(repo, ref); fetch(repo, commit)  the full id of a commit or of a folder at a commit, and an older commit had in a shallow copy
    export(repo, commit, path, folder)        a folder of a copy as it is at a commit, written elsewhere (a skill pulled, ADR 0077)
    changes(repo, old, new, path)             the diff of a folder between two commits, line by line (a skill's update)
    blob(repo, commit, path, limit)           a file of a copy as it is at a commit, its bytes, its size read first (an avatar pulled)
    file_at_tag(url, tag, path, cache, limit) a file of a remote repository at one of its tags, read through a partial copy in `cache` (notes)
    root(folder)                              the root of the tree a folder is in: where `debussy test` runs
    tree(root)                                what `debussy test` measures of that tree (`Tree`): its commit, whether it is dirty, its base, what
                                              it changed against it and the lines of each tracked file; None when git says nothing
    is_repository(root)                       whether a folder holds a repository of its own (a tree's root), which a work folder is asked before
                                              its work is looked for
    unpushed(root)                            whether the repository holds work no remote has beyond its HEAD: a commit of a local branch on no
                                              remote, a stash, a linked worktree (nested too) modified or on no remote; False when git says nothing
    claimed(refs, branches)                   every local branch some ref finds, a prefix finding them all (the branches a card's name owns)
    clone_tree(root, drawn)                   the shape of a clone (`Topology`: its trunk, its head and its local branches newest first, each a
                                              `Branched` with its commits ahead of and behind the trunk, its upstream and its worktree's path),
                                              read with no fetch and no lock; the root's worktree and those of the branches `drawn` names say
                                              their state (`WorktreeState`), the detached HEADs are listed (`Detached`): 2 + D processes, D the
                                              worktrees read; never None, git that does not answer is `answered=False`
    retire(root, folder, keep)                the one write into a Product (card 554, ADR 0063 D3 amended): the worktree at `folder` read now, removed with
                                              `git worktree remove` (never forced) when `keep(state)` is empty, else kept for that reason; `(why, said)`
    drift(root, commit)                       how far a worktree is from the commit deposited (`Drift`: its HEAD, the commits ahead of it, None
                                              when it is no ancestor, and the lines modified): a light read, no line counted; None when `root`
                                              is no worktree's root

    drafted(root, folder, branch), record(folder, paths, message), pending(folder, branch), published(folder, path), busy(folder), dirty(folder), removed(folder), publish(root, folder, branch, title, body, gh)
                                              the instance's draft (ADR 0063 D3 amended, card 331): see draft.py; what `publish` asks of GitHub is github.py's (`open_pull`, `merge_pull`)
    stamp(folder)                             where a worktree stands, by `stat` alone, no process (its HEAD, its branch's ref, the remote's
                                              default branch, the packed refs): what the gateway's mark holds of the draft, so that the console
                                              reads it again when it moves (ADR 0087)

Behind it: model.py (what GitHub says, pure), patch.py (a diff's text read, pure), review.py (a review's body, pure), github.py (`gh`), _process.py (the one launcher of
`git`), branch.py (a branch's changes), repository.py (a remote's tags, a commit, a checkout, a tree's root), tree.py (a tree's measure, and a clone's shape), topology.py (that shape's text read, pure), draft.py (the instance's draft: a worktree where the definition's writes wait, and their publication), align.py (the instance's root: what it stands on, and its fast-forward). Nothing else of the core runs `git` or `gh`, nor names a git command to
anyone: `test_the_core_runs_git_only_in_its_module` and `test_the_core_tells_no_agent_a_git_command` hold it, with no exceptions.

`reads.py`: what a read-only agent may run (card 42, ADR 0079), as the patterns Claude Code takes for a tool: the commands that
    read a repository, GitHub and Debussy, and none that writes.
"""

from debussy.git.align import Standing, forward, standing
from debussy.git.branch import BranchChanges, Ref, branch_changes, claimed
from debussy.git.draft import Published, armed, busy, dirty, drafted, pending, publish, published, record, removed, stamp
from debussy.git.github import GH, Gh
from debussy.git.model import Issue, IssueProject, Pull, is_pull, pulled
from debussy.git.patch import FilePatch, locate
from debussy.git.reads import READS
from debussy.git.repository import (
    blob,
    changes,
    clone,
    export,
    fetch,
    file_at_tag,
    head,
    history,
    refresh,
    revision,
    root,
    tagged,
    tags,
    update,
)
from debussy.git.review import review_payload
from debussy.git.topology import Branched, Topology, WorktreeState
from debussy.git.tree import Drift, Position, Tree, clone_tree, drift, is_repository, position, retire, tree, unpushed

__all__ = [
    "GH",
    "READS",
    "BranchChanges",
    "Branched",
    "Drift",
    "FilePatch",
    "Gh",
    "Issue",
    "IssueProject",
    "Position",
    "Published",
    "Pull",
    "Ref",
    "Standing",
    "Topology",
    "Tree",
    "WorktreeState",
    "armed",
    "blob",
    "branch_changes",
    "busy",
    "changes",
    "claimed",
    "clone",
    "clone_tree",
    "dirty",
    "drafted",
    "drift",
    "export",
    "fetch",
    "file_at_tag",
    "forward",
    "head",
    "history",
    "is_pull",
    "is_repository",
    "locate",
    "pending",
    "position",
    "publish",
    "published",
    "pulled",
    "record",
    "refresh",
    "removed",
    "retire",
    "review_payload",
    "revision",
    "root",
    "stamp",
    "standing",
    "tagged",
    "tags",
    "tree",
    "unpushed",
    "update",
]
