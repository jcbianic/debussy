"""service: `Accounts`, the Claude Code account as Debussy acts on it from its edges. One object for the console, the gateway and the CLI.

    show()                  the account (`model.Account`), and the login under way, if any
    login(method, caller)   start a login: the address where the person signs in (`Login`); a login already under way is replaced
    code(code, caller)      the code that page gave, handed to the login under way: the account once Claude Code has taken it
    logout(caller)          log Claude Code out; refused while a session runs, since its next turn would fail

The login under way lives in this object, in the process that started it (the gateway for the console, the command for a terminal):
it is the `claude auth login` that waits for its code. Logging in and out is the Director's act: refused to a session (ADR 0018: a
guard against a mistake, not a boundary)."""

from __future__ import annotations

import threading
from collections.abc import Callable

from debussy.account.claude import Claude, Prompt
from debussy.account.model import Account, Login, Method, parse
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import invalid, not_found, refused
from debussy.session import Sessions


class Accounts:
    def __init__(self, claude: Claude, sessions: Sessions, *, clock: Callable[[], str]):
        self._claude, self._sessions, self._clock = claude, sessions, clock
        self._lock = threading.Lock()  # one login under way, handed its code once
        self._pending: tuple[Prompt, Login] | None = None

    def show(self) -> Account:
        with self._lock:
            login = self._settled()
        said = self._claude.status()
        return parse(said.code, said.out).model_copy(update={"login": login})

    def login(self, method: Method = "claudeai", caller: Caller = DIRECTOR) -> Login:
        director_only(caller, "connecte")
        with self._lock:
            self._drop()
            prompt = self._claude.login(method)
            self._pending = (prompt, Login(url=prompt.url, method=method, started_at=self._clock()))
            return self._pending[1]

    def code(self, code: str, caller: Caller = DIRECTOR) -> Account:
        """The login under way, ended with `code`. An empty code is enough when the login has ended on its own (the browser of this
        machine finished the sign-in); a code Claude Code refuses ends the login: start another."""
        director_only(caller, "connecte")
        with self._lock:
            if self._pending is None:
                raise not_found("NO_LOGIN", "aucune connexion en cours : lancez-en une")
            prompt = self._pending[0]
            said = prompt.ended()
            if said is None:
                if not code.strip():
                    raise invalid("EMPTY", "collez le code que la page de connexion affiche")
                said = prompt.answer(code.strip())
            self._pending = None
        if said.code != 0:
            raise invalid("CODE", f"Claude Code n'a pas pris le code ({said.last}) : relancez la connexion")
        return self.show()

    def logout(self, caller: Caller = DIRECTOR) -> Account:
        director_only(caller, "déconnecte")
        if running := self._sessions.list(limit=1).capacity.running:
            raise refused("RUNNING", f"{running} session(s) tournent : leur prochain tour échouerait ; attendez-les ou arrêtez-les")
        with self._lock:
            self._drop()
            said = self._claude.logout()
        if said.code != 0:
            raise not_found("CLAUDE", f"claude auth logout a échoué : {said.last}")
        return self.show()

    # ------------------------------------------------------------------------------------------------------------------ internals

    def _settled(self) -> Login | None:
        """The login under way; one that has ended on its own is forgotten (the account says how it went)."""
        if self._pending is not None and self._pending[0].ended() is not None:
            self._pending = None
        return self._pending[1] if self._pending else None

    def _drop(self) -> None:
        if self._pending is not None:
            self._pending[0].cancel()
            self._pending = None


def director_only(caller: Caller, verb: str) -> None:
    if caller.kind == "session":
        raise refused("DIRECTOR_ONLY", f"seul le Directeur {verb} Claude Code")
