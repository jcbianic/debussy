"""service: `Accounts`, the Claude Code account as Debussy acts on it from its edges. One object for the console, the gateway and the CLI.

    show()                  the account (`model.Account`), the login under way, if any, and the account the instance expects
    expect(email, caller)   the account the instance expects Claude Code to be logged in to ("" none): a warning when it differs
    login(caller)           start a login: the address where the person signs in (`Login`); a login already under way is replaced
    code(code, caller)      the code that page gave, handed to the login under way: the account once Claude Code has taken it
    logout(caller)          log Claude Code out; refused while a session runs, since its next turn would fail
    quota()                 the quota as Debussy last read it (`model.Quota`), and the expected account against the one last seen:
                            the ledger alone, the console may read it again and again
    holds()                 what the pace holds back ("" nothing): the ledger alone, never the probe
    probe(force=False)      a person looks: a stale quota is read again by the probe, at most once per STALE_S (`force`: now)
    set_pace(mode, kind, caller)  the pace asked of the quota (`Quota.pacing`): the Director's
    history(period)         the quota over the period (24h, 7d, 30d), as the pass kept it (`model.QuotaHistory`)
    sample()                the engine's pass: Claude Code asked who is logged in, at most once per STALE_S and only when an account
                            is expected; the probe when the pace follows the target, the reading is stale and a message waits; the newest reading kept, one per slot of 5 minutes

The login under way lives in this object, in the process that started it (the gateway for the console, the command for a terminal):
it is the `claude auth login` that waits for its code. Logging in and out, and choosing the expected account, are the Director's acts:
refused to a session (ADR 0018: a guard against a mistake, not a boundary). Who Claude Code was seen logged in to is kept each time it
is asked (`show`, `probe`, or the pass when it is due), in the brick's table."""

from __future__ import annotations

import threading
from collections.abc import Callable

from debussy.account.claude import Claude, Prompt
from debussy.account.model import (
    LEVELS,
    MODES,
    PACE_KINDS,
    Account,
    Expected,
    Login,
    Quota,
    QuotaHistory,
    QuotaSampled,
    email_of,
    look_due,
    pacing_holds,
    parse,
    probe_due,
)
from debussy.account.quota import Quotas
from debussy.account.store import AccountStore
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.kernel.sqlite import Ledger
from debussy.session import Sessions


class Accounts:
    def __init__(self, ledger: Ledger, claude: Claude, sessions: Sessions, quotas: Quotas, *, clock: Callable[[], str]):
        self._store, self._lock = AccountStore(ledger), ledger.lock
        self._claude, self._sessions, self._quotas, self._clock = claude, sessions, quotas, clock
        self._logins = threading.Lock()  # one login under way, handed its code once
        self._pending: tuple[Prompt, Login] | None = None

    def show(self) -> Account:
        with self._logins:
            login = self._settled()
        said = self._claude.status()
        a = parse(said.code, said.out)
        return a.model_copy(update={"login": login, "expected": self._saw(a.email if a.logged_in else "")})

    def expect(self, email: str, caller: Caller = DIRECTOR) -> Account:
        """The account this instance expects Claude Code to be logged in to, by its email ("" none): the account as it now is."""
        director_only(caller, "choisit le compte attendu par")
        expected = email_of(email)
        with self._lock:
            self._store.expect(expected)
        return self.show()

    def login(self, caller: Caller = DIRECTOR) -> Login:
        director_only(caller, "connecte")
        with self._logins:
            self._drop()
            prompt = self._claude.login()
            self._pending = (prompt, Login(url=prompt.url, started_at=self._clock()))
            return self._pending[1]

    def code(self, code: str, caller: Caller = DIRECTOR) -> Account:
        """The login under way, ended with `code`. An empty code is enough when the login has ended on its own (the browser of this
        machine finished the sign-in); a code Claude Code refuses ends the login: start another."""
        director_only(caller, "connecte")
        with self._logins:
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
        if running := self._sessions.capacity().running:
            raise refused("RUNNING", f"{running} session(s) tournent : leur prochain tour échouerait ; attendez-les ou arrêtez-les")
        with self._logins:
            self._drop()
            said = self._claude.logout()
        if said.code != 0:
            raise not_found("CLAUDE", f"claude auth logout a échoué : {said.last}")
        return self.show()

    def quota(self) -> Quota:
        """The quota and the expected account against the one last seen, from the ledger alone: the console reads it again and again."""
        q = self._quotas.read()
        with self._lock:
            expected = self._store.expected()
            pacing = self._store.pacing()
        return q.model_copy(update={"expected": expected, "pacing": pacing.model_copy(update={"held": pacing_holds(pacing, q)})})

    def holds(self) -> str:
        """What the pace holds back, the reason ("" nothing): the ledger alone, never the probe, for the pass asks it every 2 s."""
        return self.quota().pacing.held

    def set_pace(self, mode: str, kind: str, caller: Caller = DIRECTOR) -> Quota:
        """The pace asked of the quota: `mode` (burn, target) on the window `kind` (five_hour, seven_day): the quota as it now is."""
        director_only(caller, "règle l'allure du quota de")
        if mode not in MODES or kind not in PACE_KINDS:
            raise invalid("PACING", f"l'allure va de {' à '.join(MODES)} sur {' ou '.join(PACE_KINDS)}, pas {mode!r} sur {kind!r}")
        with self._lock:
            self._store.pace(mode, kind, self._clock())
        return self.quota()

    def within(self, worst: str) -> bool:
        """Whether the quota's level is at worst `worst` (`ok`, `warn`…): a quota not known (`neutral`) is within any. What the boards'
        routines ask before they open a card (ADR 0041), handed by the composition root to the brick above."""
        levels: tuple[str, ...] = LEVELS
        return levels.index(self.quota().level) <= levels.index(worst)

    def probe(self, force: bool = False) -> Quota:
        self._quotas.probe(force)
        expected = self._looked()
        return self.quota().model_copy(update={"expected": expected})

    def history(self, period: str) -> QuotaHistory:
        return self._quotas.history(period)

    def sample(self) -> QuotaSampled:
        """The engine's pass: Claude Code asked who is logged in when it is due (`model.look_due`), and the newest reading kept."""
        self._looked()
        q = self.quota()
        if q.pacing.mode == "target" and probe_due(q, self._clock()) and self._sessions.capacity().waiting:
            self._quotas.probe()  # the pace judges a fresh reading: read it again, once per STALE_S, only for a message that waits
        return self._quotas.sample()

    # ------------------------------------------------------------------------------------------------------------------ internals

    def _settled(self) -> Login | None:
        """The login under way; one that has ended on its own is forgotten (the account says how it went)."""
        if self._pending is not None and self._pending[0].ended() is not None:
            self._pending = None
        return self._pending[1] if self._pending else None

    def _saw(self, email: str) -> Expected:
        """Who Claude Code was logged in to just now ("" nobody), kept: the expected account against it."""
        with self._lock:
            self._store.saw(email, self._clock())
            return self._store.expected()

    def _looked(self) -> Expected:
        """The expected account against the one last seen; Claude Code is asked again when it is due (`model.look_due`). When it
        does not answer, the last one seen stays, and it is asked again in STALE_S."""
        with self._lock:
            e = self._store.expected()
        if not look_due(e, self._clock()):
            return e
        try:
            said = self._claude.status()
            a = parse(said.code, said.out)
        except DomainError:
            return self._saw(e.seen)
        return self._saw(a.email if a.logged_in else "")

    def _drop(self) -> None:
        if self._pending is not None:
            self._pending[0].cancel()
            self._pending = None


def director_only(caller: Caller, verb: str) -> None:
    if caller.kind == "session":
        raise refused("DIRECTOR_ONLY", f"seul le Directeur {verb} Claude Code")
