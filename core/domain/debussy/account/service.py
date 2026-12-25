"""service: `Accounts`, the account of a harness's CLI as Debussy acts on it from its edges: Claude Code's and Mistral Vibe's. One object for
the console, the gateway and the CLI. Each verb takes the harness (`claude`, the default, or `vibe`) and goes to its provider (provider.py).

    show(harness)           the account (`model.Account`), the login under way, if any; Claude's also the account the instance expects
    check(harness)          the account and what trying it came to (`model.AccountCheck`: ok, why, when): the smallest run of the CLI, kept nowhere
    login(caller, harness)  start a login: where the person signs in (`Login`), and what it waits for (`wants`: a code, or Mistral's key);
                            a login already under way for the harness is replaced
    setup(caller, harness)  the CLI's own sign-in in the caller's terminal (Mistral Vibe's `--setup`), waited for: the account once the key is there;
                            INVALID NO_KEY when it is not. The gateway has no terminal: only the CLI calls it
    connect(name, caller)   the login of an MCP server: its address (`Login`, `wants` the `redirect` URL); `code(…, mcp=name)` ends it, `cancel(name)` stops it
    code(code, caller, harness)   what that login waited for (the code the page gave, or the key), handed to it: the account once taken
    logout(caller, harness) log the harness's CLI out; refused while a session of that harness runs, since its next turn would fail
    expect(email, caller)   the account the instance expects Claude Code to be logged in to ("" none): a warning when it differs
    quota()                 the quota as Debussy last read it (`model.Quota`), and the expected account against the one last seen:
                            the ledger alone, the console may read it again and again
    holds()                 what the quota (closed: ADR 0094) or the pace holds back ("" nothing): the ledger alone, never the probe
    probe(force=False)      a person looks: a stale quota is read again by the probe, at most once per STALE_S (`force`: now)
    set_pace(mode, kind, caller)  the pace asked of the quota (`Quota.pacing`): the Director's
    history(period)         the quota over the period (24h, 7d, 30d), as the pass kept it (`model.QuotaHistory`)
    providers()             the harnesses with an account, whether the instance added each and what the main one's CLI last said of its account
                            (`model.AccountProvider`): the ledger alone; a provider not added has no quota: `quota` is empty, `probe` and `sample`
                            measure and ask nothing, so `holds` and `within` let all pass
    add(harness, caller), remove(harness, caller)   the Director's; `remove` logs the provider out and forgets its probe (RUNNING while a
                            session of it runs). A ledger that had served before them counts every provider as added until the pass
                            adds those that are connected (the seed, card 463)
    found(harness)          what this machine already has for the harness (`Account` | `KeyAccount`; a key by its last characters), read on demand
    adopt(caller, harness)  use it: Claude Code's `auth login` (nothing copied; the browser concludes it), Mistral's key copied and tried
    sample()                the engine's pass: Claude Code asked who is logged in, at most once per STALE_S and only when an account
                            is expected; the probe when the pace follows the target, the reading is stale and a message waits, or when the
                            quota is closed with no end known and the reading is stale; the newest reading kept, one per slot of 5 minutes

A connection that succeeds (`code` but not an MCP server's, `setup`, a login that ended on its own and `show` saw) adds the provider and makes
the probe forget what it kept for the harness: a failure from before the login (card 463) must not be shown after it; the history stays.

`expect` and `sample` are Claude Code's alone (ADR 0020 D9, D12): Mistral's expected account is out of scope. `quota`, `probe` and `history`
take a `harness` (the main one's by default): Mistral Vibe's month is read from its billing, once per call (ADR 0020 D12, amended by card 286). The login under way lives in this object, in the process that started it (the gateway for the console, the command for a
terminal), one per harness. Logging in and out, and choosing the expected account, are the Director's acts: refused to a session
(ADR 0018: a guard against a mistake, not a boundary). Who Claude Code was seen logged in to, and all it said of the account, is kept each
time it is asked (`show`, `probe`, or the pass when it is due), in the brick's table. A secret (a code, a key) is held by the login and given to the provider:
it is in no view, no error and nothing kept."""

from __future__ import annotations

import json
import tempfile
import threading
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import asdict
from pathlib import Path

from debussy.account.model import (
    LEVELS,
    MODES,
    PACE_KINDS,
    Account,
    AccountCheck,
    AccountProvider,
    Expected,
    KeyAccount,
    Login,
    Quota,
    QuotaHistory,
    QuotaSampled,
    email_of,
    look_due,
    pacing_holds,
    probe_due,
    quota_holds,
)
from debussy.account.provider import Connect, Prompt, Provider, Setup, Status
from debussy.account.quota import Quotas
from debussy.account.store import AccountStore
from debussy.kernel import dotenv
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.kernel.sqlite import Ledger
from debussy.session import McpServer, Sessions

WAITS = {
    "key": "collez la clé de la console",
    "redirect": "collez l'adresse où la page de connexion a mené",
    "code": "collez le code que la page de connexion affiche",
}
LIVE = ("starting", "running")


class Accounts:
    def __init__(
        self,
        ledger: Ledger,
        providers: Sequence[Provider],
        sessions: Sessions,
        quotas: Mapping[str, Quotas],
        *,
        clock: Callable[[], str],
        server: Callable[[str], McpServer | None] = lambda name: None,
        env_local: Path | None = None,
    ):
        """`providers`: one per harness that has an account, each saying whose it is (`about`). The first is the instance's main account:
        the one of a verb that names no harness, the one the instance expects. `quotas`: those of the harnesses whose provider is a `Meter`."""
        self._store, self._lock = AccountStore(ledger), ledger.lock
        self._providers = {p.about.harness: p for p in providers}
        self._sessions, self._by_harness, self._clock = sessions, quotas, clock
        self._server, self._env_local = server, env_local
        self._main = providers[0].about.harness
        self._quotas = quotas[self._main]  # the main one's: what the expected account, the pace and the barriers are about
        self._names = {h.harness: h.name for h in sessions.harnesses()}
        self._logins = threading.Lock()  # one login under way per harness, handed its secret once
        self._cancelled: dict[str, int] = {}  # by `mcp:<server>`: the cancels so far, which a `connect` declaring meanwhile compares
        self._pending: dict[str, tuple[Prompt, Login]] = {}

    def show(self, harness: str = "") -> Account:
        harness, provider = self._provider(harness)
        with self._logins:
            login, signed_in = self._settled(harness)
        if signed_in:
            self._connected(harness)  # outside `_logins`: it waits for a probe under way
        status = provider.status()
        expected = self._saw(status.email if status.logged_in else "", status) if harness == self._main else Expected()
        return account_of(provider, status, login, expected)

    def found(self, harness: str = "") -> Account | KeyAccount:
        """What this machine already has for the harness, outside the instance, as an account (a key only by its last characters): read on
        demand, kept nowhere."""
        harness, provider = self._provider(harness)
        return account_of(provider, provider.machine(), None, Expected())

    def adopt(self, caller: Caller = DIRECTOR, harness: str = "") -> Account:
        """The connection found on this machine, used: a login that may end on its own (Claude Code's `auth login`: the browser concludes
        it, and `show` sees it; Vibe's key copied and tried, ended already). Nothing found: INVALID `NOTHING_FOUND`. A key refused is
        KEY_REFUSED, as a pasted one."""
        harness, provider = self._provider(harness)
        self._director_only(caller, "connecte", harness)
        if not provider.machine().logged_in:
            raise invalid(
                "NOTHING_FOUND", f"{self._name(harness)} n'a rien de connecté sur cette machine : connectez-vous ou collez le code"
            )
        with self._logins:
            self._drop(harness)
            prompt = provider.adopt()
            self._pending[harness] = (prompt, Login(url=prompt.url, started_at=self._clock(), wants=prompt.wants))
            ended = prompt.ended() is not None
        return self.code("", caller, harness) if ended else self.show(harness)

    def check(self, harness: str = "") -> AccountCheck:
        """The account, and the smallest run of its CLI, in an empty folder made for it and removed. Nothing is kept. A harness not
        logged in is not tried: it says so."""
        harness, provider = self._provider(harness)
        account = self.show(harness)
        if not account.logged_in:
            return AccountCheck(account=account, ok=False, why=provider.about.logged_out, at=self._clock())
        with tempfile.TemporaryDirectory(prefix="debussy-account-check-") as folder:
            tried = provider.probe(Path(folder))
        return AccountCheck(account=account, ok=tried.ok, why="" if tried.ok else tried.why, at=self._clock())

    def expect(self, email: str, caller: Caller = DIRECTOR) -> Account:
        """The account this instance expects Claude Code to be logged in to, by its email ("" none): the account as it now is."""
        self._director_only(caller, "choisit le compte attendu par", self._main)
        expected = email_of(email)
        with self._lock:
            self._store.expect(expected)
        return self.show()

    def providers(self) -> list[AccountProvider]:
        """The harnesses with an account, each with whether the instance has added it, and the main one's with what its CLI last said."""
        with self._lock:
            kept, expected = self._store.said(), self._store.expected()
        last = None
        if kept:
            with suppress(TypeError):  # kept by another version, in other words: as if it had not been asked
                last = account_of(self._providers[self._main], Status(**json.loads(kept)), None, expected)
        return [
            AccountProvider(harness=h, name=self._name(h), added=self._added(h), last=last if h == self._main else None)
            for h in self._providers
        ]

    def add(self, harness: str, caller: Caller = DIRECTOR) -> AccountProvider:
        """The provider added to the instance (already: nothing changes). The Director's."""
        harness, _ = self._provider(harness)
        self._director_only(caller, "ajoute", harness)
        self._seed()
        self._keep(harness)
        return AccountProvider(harness=harness, name=self._name(harness), added=True)

    def remove(self, harness: str, caller: Caller = DIRECTOR) -> None:
        """The provider taken off the instance: logged out, its probe forgotten, its row gone. RUNNING while a session of it runs."""
        harness, _ = self._provider(harness)
        self._director_only(caller, "retire", harness)
        if running := self._running(harness):
            raise refused("RUNNING", f"{running} session(s) tournent : leur prochain tour échouerait ; attendez-les ou arrêtez-les")
        self._seed()
        try:
            connected = self.show(harness).logged_in
        except DomainError:  # its CLI is absent or broken: nothing to log out of, the row goes all the same
            connected = False
        if connected:
            self.logout(caller, harness)
        if (quotas := self._by_harness.get(harness)) is not None:
            quotas.forget()
        with self._lock, self._store.transaction():
            if self._store.seed_due():  # the seed could not run: the others stay added, as they were, and the mark falls
                for other in self._providers:
                    if other != harness:
                        self._store.add(other, self._clock())
                self._store.seeded()
            self._store.remove(harness)

    def login(self, caller: Caller = DIRECTOR, harness: str = "") -> Login:
        harness, provider = self._provider(harness)
        self._director_only(caller, "connecte", harness)
        with self._logins:
            self._drop(harness)
            prompt = provider.login()
            login = Login(url=prompt.url, started_at=self._clock(), wants=prompt.wants)
            self._pending[harness] = (prompt, login)
            return login

    def connect(self, name: str, caller: Caller = DIRECTOR) -> Login:
        """The login of an MCP server, by its name: the remote server `mcp.toml` defines, declared to Claude Code first with exactly its name,
        url and headers, for the token is keyed by them (ADR 0098, M2b). A name `mcp.toml` does not define: NOT_FOUND `NO_SERVER`; a server
        that starts a command has no login: INVALID `LOCAL_SERVER`; a harness that logs in to no MCP server: INVALID `NO_CONNECT`. One login per
        server."""
        harness, provider = self._provider("")
        self._director_only(caller, "connecte un serveur MCP à", harness)
        if not isinstance(provider, Connect):
            raise invalid("NO_CONNECT", f"{self._name(harness)} ne connecte aucun serveur MCP")
        server = self._server(name)
        if server is None:
            raise not_found("NO_SERVER", f"{name} n'est défini dans aucun mcp.toml")
        if not server.url:
            raise invalid("LOCAL_SERVER", f"{name} lance une commande : il n'y a rien où se connecter")
        key = f"mcp:{name}"
        with self._logins:
            self._drop(key)
            cancelled = self._cancelled.get(key, 0)
        # the declaration (`mcp remove`, `mcp add`: up to 30 s each) holds no lock: `show`, which the console reads again, takes it
        values = dotenv.values(self._env_local, server.env) if self._env_local is not None else {}
        provider.declare(name, server, values)
        with self._logins:
            if self._cancelled.get(key, 0) != cancelled:
                raise invalid("CANCELLED", f"la connexion de {name} a été interrompue avant son adresse")
            self._drop(key)
            prompt = provider.connect(name)
            login = Login(url=prompt.url, started_at=self._clock(), wants=prompt.wants)
            self._pending[key] = (prompt, login)
            return login

    def cancel(self, name: str, caller: Caller = DIRECTOR) -> None:
        """The login of the MCP server `name` under way, stopped and forgotten (none: nothing)."""
        self._director_only(caller, "interrompt la connexion d'un serveur MCP de", self._main)
        with self._logins:
            self._cancelled[f"mcp:{name}"] = self._cancelled.get(f"mcp:{name}", 0) + 1  # a declaration under way starts no login
            self._drop(f"mcp:{name}")

    def setup(self, caller: Caller = DIRECTOR, harness: str = "") -> Account:
        harness, provider = self._provider(harness)
        self._director_only(caller, "connecte", harness)
        if not isinstance(provider, Setup):
            raise invalid("SETUP", f"{self._name(harness)} n'a pas d'écran de connexion à lancer : utilisez `debussy account login`")
        with self._logins:
            self._drop(harness)
        said = provider.setup()  # the person's terminal for as long as it takes: nothing held meanwhile
        account = self.show(harness)
        if said.code != 0 or not account.logged_in:
            raise invalid(
                "NO_KEY",
                f"{self._name(harness)} n'a rangé aucune clé {provider.about.key} dans le dossier de l'instance (code {said.code}) : "
                "relancez la connexion, ou collez une clé avec --key",
            )
        self._connected(harness)
        return account

    def code(self, code: str, caller: Caller = DIRECTOR, harness: str = "", mcp: str = "") -> Account:
        """The login under way, ended with `code` (Mistral's: the key). An empty code is enough when the login has ended on its own (the
        browser of this machine finished the sign-in); one the CLI refuses ends the login: start another. `mcp`: the login of that MCP server
        (`connect`), ended with the redirect URL its page led to (a connector of the account: with nothing, once the person is done)."""
        harness, _ = self._provider(harness)
        self._director_only(caller, "connecte", harness)
        key = f"mcp:{mcp}" if mcp else harness
        with self._logins:
            if key not in self._pending:
                raise not_found("NO_LOGIN", "aucune connexion en cours : lancez-en une")
            prompt = self._pending[key][0]
            said = prompt.ended()
            if said is None:
                if not code.strip():
                    raise invalid("EMPTY", WAITS[prompt.wants])
                try:
                    said = prompt.answer(code.strip())
                finally:
                    del self._pending[key]
            else:
                del self._pending[key]
        if said.code != 0:
            if prompt.wants == "key":
                raise invalid(
                    "KEY_REFUSED", f"{self._name(harness)} n'a pas pris la clé ({said.last}) : elle n'est pas gardée, relancez la connexion"
                )
            what = "l'adresse" if mcp else "le code"
            raise invalid("CODE", f"{self._name(harness)} n'a pas pris {what} ({said.last}) : relancez la connexion")
        if not mcp:
            self._connected(harness)
        return self.show(harness)

    def logout(self, caller: Caller = DIRECTOR, harness: str = "") -> Account:
        harness, provider = self._provider(harness)
        self._director_only(caller, "déconnecte", harness)
        if running := self._running(harness):
            raise refused("RUNNING", f"{running} session(s) tournent : leur prochain tour échouerait ; attendez-les ou arrêtez-les")
        with self._logins:
            self._drop(harness)
            said = provider.logout()
        if said.code != 0:
            raise not_found(provider.about.code, f"la déconnexion de {self._name(harness)} a échoué : {said.last}")
        return self.show(harness)

    def quota(self, harness: str = "") -> Quota:
        """The quota and the expected account against the one last seen, from the ledger alone: the console reads it again and again."""
        harness, quotas = self._metered(harness)
        if not self._added(harness):
            return Quota()
        q = quotas.read()
        if harness != self._main:
            return q.model_copy(update={"pacing": None})
        with self._lock:
            expected = self._store.expected()
            pacing = self._store.pacing()
        return q.model_copy(update={"expected": expected, "pacing": pacing.model_copy(update={"held": pacing_holds(pacing, q)})})

    def holds(self) -> str:
        """What the pace holds back, the reason ("" nothing): the ledger alone, never the probe, for the pass asks it every 2 s."""
        q = self.quota()
        return quota_holds(q) or (q.pacing.held if q.pacing else "")

    def set_pace(self, mode: str, kind: str, caller: Caller = DIRECTOR) -> Quota:
        """The pace asked of the quota: `mode` (burn, target) on the window `kind` (five_hour, seven_day): the quota as it now is."""
        self._director_only(caller, "règle l'allure du quota de", self._main)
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

    def probe(self, force: bool = False, harness: str = "") -> Quota:
        harness, quotas = self._metered(harness)
        if not self._added(harness):
            return Quota()
        quotas.probe(force)
        if harness != self._main:
            return self.quota(harness)
        expected = self._looked()
        return self.quota().model_copy(update={"expected": expected})

    def history(self, period: str) -> QuotaHistory:
        return self._quotas.history(period)

    def sample(self) -> QuotaSampled:
        """The engine's pass: Claude Code asked who is logged in when it is due (`model.look_due`), and the newest reading kept."""
        self._seed()
        if not self._added(self._main):
            return QuotaSampled()
        self._looked()
        q = self.quota()
        if q.pacing and q.pacing.mode == "target" and probe_due(q, self._clock()) and self._sessions.capacity().waiting:
            self._quotas.probe()  # the pace judges a fresh reading: read it again, once per STALE_S, only for a message that waits
        elif q.closed is not None and not q.closed.until and probe_due(q, self._clock()):
            self._quotas.probe()  # closed with no end known: the only way out is to read it again, once per STALE_S (ADR 0094)
        return self._quotas.sample()

    def _provider(self, harness: str) -> tuple[str, Provider]:
        """The harness a verb names ("": the main one) and the provider of its account."""
        harness = harness or self._main
        try:
            return harness, self._providers[harness]
        except KeyError:
            raise invalid("HARNESS", f"{harness!r} n'a pas de compte : {'|'.join(self._providers)}") from None

    def _metered(self, harness: str) -> tuple[str, Quotas]:
        """The harness a verb names ("": the main one) and its quota's reader: a harness with none has no quota to read."""
        harness = harness or self._main
        try:
            return harness, self._by_harness[harness]
        except KeyError:
            raise invalid("HARNESS", f"{harness!r} n'a pas de quota : {'|'.join(self._by_harness)}") from None

    def _name(self, harness: str) -> str:
        """What a person calls the harness's CLI, as Session says it."""
        return self._names.get(harness, harness)

    def _director_only(self, caller: Caller, verb: str, harness: str) -> None:
        if caller.kind == "session":
            raise refused("DIRECTOR_ONLY", f"seul le Directeur {verb} {self._name(harness)}")

    def _running(self, harness: str) -> int:
        """The sessions of the harness with a live run: its next turn would fail without its login."""
        return sum(1 for s in self._sessions.find(archived=None) if s.status in LIVE and s.harness == harness)

    def _settled(self, harness: str) -> tuple[Login | None, bool]:
        """The login under way; one that has ended on its own is forgotten (the account says how it went): the second is true when it
        ended with the code 0, a connection."""
        under_way = self._pending.get(harness)
        if under_way is not None and (said := under_way[0].ended()) is not None:
            del self._pending[harness]
            return None, said.code == 0
        return (under_way[1] if under_way else None), False

    def _connected(self, harness: str) -> None:
        """A connection that succeeded: what the probe kept of before it is forgotten, its failure above all (it was made while the harness
        was logged out). Called with no lock held: a probe under way, up to 30 s, is waited for."""
        if (quotas := self._by_harness.get(harness)) is not None:
            quotas.forget()
        self._keep(harness)

    def _added(self, harness: str) -> bool:
        """Whether the provider counts as added: all do while the seed is due (the ledger served before providers were kept)."""
        with self._lock:
            return self._store.seed_due() or harness in self._store.providers()

    def _keep(self, harness: str) -> None:
        """The provider's row, kept even while the seed is due: the seed adds the connected ones, never takes one away."""
        with self._lock, self._store.transaction():
            self._store.add(harness, self._clock())

    def _seed(self) -> None:
        """A ledger that had served before the providers: those that are logged in are added, then the mark falls. A provider that does
        not answer (its CLI is absent or broken) counts as not connected: the seed does not wait for it."""
        with self._lock:
            if not self._store.seed_due():
                return
        connected = []
        for harness, provider in self._providers.items():
            try:
                if provider.status().logged_in:
                    connected.append(harness)
            except DomainError:
                continue
        with self._lock, self._store.transaction():
            if not self._store.seed_due():  # a `remove` or another pass came in meanwhile: it has decided
                return
            for harness in connected:
                self._store.add(harness, self._clock())
            self._store.seeded()

    def _saw(self, email: str, said: Status | None = None) -> Expected:
        """Who Claude Code was logged in to just now ("" nobody), kept with all it `said` (None: it did not answer): the expected account
        against it."""
        with self._lock:
            self._store.saw(email, self._clock(), json.dumps(asdict(said)) if said else None)
            return self._store.expected()

    def _looked(self) -> Expected:
        """The expected account against the one last seen; Claude Code is asked again when it is due (`model.look_due`). When it
        does not answer, the last one seen stays, and it is asked again in STALE_S."""
        with self._lock:
            e = self._store.expected()
        if not look_due(e, self._clock()):
            return e
        try:
            said = self._providers[self._main].status()
        except DomainError:
            return self._saw(e.seen)
        return self._saw(said.email if said.logged_in else "", said)

    def _drop(self, harness: str) -> None:
        if (under_way := self._pending.pop(harness, None)) is not None:
            under_way[0].cancel()


def account_of(provider: Provider, s: Status, login: Login | None, expected: Expected) -> Account:
    """The account as its provider says it: a key's (`KeyAccount`: its hint, where it is read from) or an identity's, with its expected one."""
    setup = isinstance(provider, Setup)
    if provider.about.key:
        return KeyAccount(
            harness=provider.about.harness,
            logged_in=s.logged_in,
            method=s.method,
            provider=s.provider,
            email=s.email,
            organization=s.organization,
            plan=s.plan,
            expires_at=s.expires_at,
            hint=s.hint,
            source=s.source,
            login=login,
            setup=setup,
        )
    return Account(
        logged_in=s.logged_in,
        method=s.method,
        provider=s.provider,
        email=s.email,
        organization=s.organization,
        plan=s.plan,
        expires_at=s.expires_at,
        login=login,
        expected=expected,
        setup=setup,
    )
