"""fetch: the job that downloads a model, `python -m debussy_voice.fetch <model> <models folder>`; the queue runs it (ADR 0052, 0057).

Every file of the catalog is streamed to `<folder>/<model>.part/`, its size and sha256 checked against the catalog, and only when all
match is the folder renamed to `<folder>/<model>`: a partial or a wrong file is never a model. It prints its progress (the queue's
output), exits 0 once the model is there (also when it already was), 1 on any failure, and leaves nothing behind but what it removes."""

from __future__ import annotations

import hashlib
import shutil
import sys
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager
from pathlib import Path
from typing import IO

from debussy_voice import catalog

Opener = Callable[[str], AbstractContextManager[IO[bytes]]]


def _open(address: str) -> AbstractContextManager[IO[bytes]]:
    from urllib.request import urlopen  # the one place the extension reaches the network, on the Director's ask

    return urlopen(address, timeout=60)  # type: ignore[no-any-return]


def _chunks(source: IO[bytes]) -> Iterator[bytes]:
    while chunk := source.read(1 << 20):
        yield chunk


def fetch(name: str, folder: Path, opener: Opener | None = None) -> None:
    """Fetch the model `name` into `folder`, or raise `ValueError` (in French) saying what failed; nothing partial is left."""
    model, opener = catalog.MODELS[name], opener or _open
    done, part = folder / name, folder / f"{name}.part"
    if done.is_dir():
        print(f"le modèle {name} est déjà là", flush=True)
        return
    shutil.rmtree(part, ignore_errors=True)
    part.mkdir(parents=True)
    try:
        for file, (size, digest) in model.files.items():
            print(f"{file} ({size / 1e6:.1f} Mo)", flush=True)
            sha, got = hashlib.sha256(), 0
            with opener(catalog.url(model, file)) as source, (part / file).open("wb") as out:
                for chunk in _chunks(source):
                    sha.update(chunk)
                    got += len(chunk)
                    out.write(chunk)
            if got != size or sha.hexdigest() != digest:
                raise ValueError(f"{file} : la somme de contrôle ne correspond pas, le fichier est refusé")
        part.rename(done)
    finally:
        shutil.rmtree(part, ignore_errors=True)
    print(f"le modèle {name} est installé", flush=True)


def main(argv: list[str]) -> int:
    name, folder = argv
    try:
        fetch(name, Path(folder))
    except (ValueError, OSError) as error:
        print(f"échec : {error}", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
