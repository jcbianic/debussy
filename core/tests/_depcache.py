"""Cache des dépendances des tests lourds (venv Python de la passerelle, node_modules de la console v2), hors de l'arbre :
~/.cache/guildery-test/<nom>-<hash du lockfile>, réutilisé entre runs et entre worktrees. Un verrou (flock) sérialise deux runs concurrents ;
un dossier n'est publié (fichier .ready) qu'une fois complet, donc un run interrompu ne laisse jamais un cache à moitié rempli."""
import contextlib
import fcntl
import hashlib
import os
import shutil
from pathlib import Path


def cache_root():
    base = os.environ.get("GUILDERY_TEST_CACHE") or os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "guildery-test")
    os.makedirs(base, exist_ok=True)
    return Path(base)


def digest(*files, extra=""):
    h = hashlib.sha256(extra.encode())
    for f in files:
        h.update(Path(f).read_bytes())
    return h.hexdigest()[:16]


@contextlib.contextmanager
def locked(name):
    with open(cache_root() / (name + ".lock"), "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def ensure(name, key, build):
    """Chemin du cache <name>-<key> ; build(path) le remplit au premier besoin (sous verrou). Une exception de build ne publie rien."""
    path = cache_root() / ("%s-%s" % (name, key))
    ready = path / ".ready"
    if ready.exists():
        return path
    with locked(name + "-" + key):
        if ready.exists():
            return path
        shutil.rmtree(path, ignore_errors=True)
        try:
            path.mkdir(parents=True)
            build(path)
        except BaseException:
            shutil.rmtree(path, ignore_errors=True)
            raise
        ready.write_text("ok\n")
    return path
