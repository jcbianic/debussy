"""errors: what a brick says when it does not do what it was asked. One exception, three kinds; the edges translate them.

    NOT_FOUND   what the request names does not exist: a key nothing answers to (a session, a card, a     CLI exit 1   HTTP 404
                board, a file), or what it needs is not there (the instance, Debussy's checkout, an
                upstream that does not answer)
    INVALID     the request is malformed or incomplete: a missing option, a word out of its grammar, a    CLI exit 2   HTTP 422
                state its board does not declare, a definition that does not read (a board's TOML,
                debussy.toml); fixing what was written fixes it, whatever the state
    REFUSED     a well-formed request that the current state or the caller's rights forbid: a hard barrier   CLI exit 3   HTTP 409
                (PAUSE), a right (NOT_YOURS), a conflict with what is there (EXISTS, CREATING,
                HAS_SESSIONS, a move its board does not allow from where the card is); the same request
                may pass later, or for another caller

A held message is no error: exit 0.

A brick raises `DomainError(kind, code, why)`: `code` is a stable word (`NOT_FOUND`, `EXISTS`, `PAUSE`…), `why` one sentence for a person, its causes a line each.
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
