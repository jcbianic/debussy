"""errors: what a brick says when it does not do what it was asked. One exception, three kinds; the edges translate them.

    NOT_FOUND   nothing answers to that key, or it may not be started      CLI exit 1   HTTP 404
    INVALID     the request is malformed or contradicts the state          CLI exit 2   HTTP 422
    REFUSED     a hard gate refuses (PAUSE, a closed session)              CLI exit 3   HTTP 409

A brick raises `DomainError(kind, code, why)`: `code` is a stable word (`NOT_FOUND`, `EXISTS`, `PAUSE`…), `why` one line for a person.
The bricks never know about exit codes or HTTP statuses: the CLI and the gateway each map the kind in one place."""

from __future__ import annotations

from enum import StrEnum


class Kind(StrEnum):
    NOT_FOUND = "not_found"
    INVALID = "invalid"
    REFUSED = "refused"


class DomainError(Exception):
    def __init__(self, kind: Kind, code: str, why: str):
        super().__init__(why)
        self.kind, self.code, self.why = kind, code, why

    def __str__(self) -> str:
        return f"{self.code}: {self.why}"


def not_found(code: str, why: str) -> DomainError:
    return DomainError(Kind.NOT_FOUND, code, why)


def invalid(code: str, why: str) -> DomainError:
    return DomainError(Kind.INVALID, code, why)


def refused(code: str, why: str) -> DomainError:
    return DomainError(Kind.REFUSED, code, why)
