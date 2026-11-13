"""catalog: the models the extension knows, each pinned: a repository, the commit of it, and each file's size and sha256 (pure).

The files are those faster-whisper reads from a model folder. Nothing is trusted that is not in this table: `fetch` checks every
file against it, and a model folder only exists once all of them did. To add a model, read its sizes and sha256 off the repository at
a commit and write them here."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Model:
    repo: str
    revision: str
    files: dict[str, tuple[int, str]]  # name -> (size in bytes, sha256)


_COMMON = {
    "tokenizer.json": (2203239, "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab"),
    "vocabulary.txt": (459861, "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913"),
}

MODELS = {
    "base": Model(
        "Systran/faster-whisper-base",
        "ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66",
        {
            "config.json": (2309, "56a6d8110d311f19c8f0471e562832c7527f146b567275bfca59fcf7c184da9a"),
            "model.bin": (145217532, "d01c3014881c9c6f3133c182f3d2887eb6ca1c789a7538c5c007196857a0a6a9"),
            **_COMMON,
        },
    ),
    "small": Model(
        "Systran/faster-whisper-small",
        "536b0662742c02347bc0e980a01041f333bce120",
        {
            "config.json": (2370, "b55496ac7940a7ae47d2c01eab40edfd8701feec1229d9cce3b40014383fb828"),
            "model.bin": (483546902, "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671"),
            **_COMMON,
        },
    ),
}


def url(model: Model, name: str) -> str:
    return f"https://huggingface.co/{model.repo}/resolve/{model.revision}/{name}"
