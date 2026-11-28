"""account: the Account brick over HTTP, the Claude Code account the sessions run under (`debussy.account`). Each route calls
`Debussy.account` and returns its view. The director is the caller.

Each of the first routes takes `?harness=claude|vibe` (default claude): Mistral Vibe's account is the key in its folder (ADR 0020 D12).
Its account is {harness: "vibe", logged_in, method, hint: the key's last four characters, source, login, …}, its `expected` always empty; its login
is {url: the console's address, started_at, wants: "key"}, and the key goes in the body of `/login/code` as `code`: it never comes back.
422 HARNESS for another harness, KEY_REFUSED for a key Vibe refuses (it is not kept).

GET  /account              {logged_in, method, provider, email, organization, plan, expires_at, login: the login under way | null,
                           expected: {email, seen, seen_at, differs}: the account the instance expects, against this one};
                           404 when Claude Code does not answer. It starts a process: the console reads it when it opens the page
                           and after an act, never on a tick
POST /account/login        {url, started_at}: `claude auth login` started here, in the gateway, which waits for its code; a login
                           under way is replaced
POST /account/login/code {code}
                           the account once Claude Code has taken the code (empty: the browser of this machine finished the sign-in);
                           404 with no login under way, 422 for an empty code while one is awaited or a code refused
POST /account/logout       the account, logged out; 409 while a session of that harness runs
POST /account/check        {account, ok, why, at}: the account tried by the smallest run of its CLI, which keeps nothing; a few seconds
PUT  /account/expected {email}
                           the account, the instance now expecting the account of that email ("" none); 422 for one that is not
                           an email
GET  /account/quota        {reading: {seen_at, windows: [{kind, used, resets_at, status, reset}], source: run|probe, session_name} |
                           null, fresh, probed_at, problem, expected}: the ledger and a small file, cheap: the console may read it on
                           a tick (Claude Code is asked who is logged in at most once per 30 min, and only when an account is
                           expected)
POST /account/quota/probe {force}
                           a person looks: a stale quota is read again by the probe (a tiny run of Claude Code, a few seconds) at most
                           once per 30 min; `force`: now
PUT  /account/pace {mode, kind}
                           the quota, with the pace now asked of it (`pacing`): mode burn|target, on the window five_hour|seven_day;
                           422 for any other value
GET  /account/quota/history?period=24h
                           {period, step, start, end, since, series: [{kind, points: [{at, used, restarted}]}]}: the quota over the
                           period (24h, 7d, 30d), as the engine's pass kept it; 422 for another period"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter
from pydantic import BaseModel

from debussy.account import Account, AccountCheck, KeyAccount, Login, Quota, QuotaHistory
from debussy.build import Debussy
from debussy_gateway.director import Directed


class Code(BaseModel):
    code: str = ""


class Expect(BaseModel):
    email: str = ""


class Pace(BaseModel):
    mode: str
    kind: str


class Probe(BaseModel):
    force: bool = False


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(prefix="/account", tags=["account"])

    @r.get("", response_model=Account | KeyAccount)
    def show(harness: str = "claude") -> Account:
        return bricks().account.show(harness)

    @r.post("/check", response_model=AccountCheck)
    def check(harness: str = "claude") -> AccountCheck:
        return bricks().account.check(harness)

    @r.post("/login", response_model=Login)
    def login(caller: Directed, harness: str = "claude") -> Login:
        return bricks().account.login(caller, harness=harness)

    @r.post("/login/code", response_model=Account | KeyAccount)
    def code(body: Code, caller: Directed, harness: str = "claude") -> Account:
        return bricks().account.code(body.code, caller, harness=harness)

    @r.post("/logout", response_model=Account | KeyAccount)
    def logout(caller: Directed, harness: str = "claude") -> Account:
        return bricks().account.logout(caller, harness=harness)

    @r.put("/expected", response_model=Account)
    def expect(body: Expect, caller: Directed) -> Account:
        return bricks().account.expect(body.email, caller)

    @r.get("/quota", response_model=Quota)
    def quota() -> Quota:
        return bricks().account.quota()

    @r.post("/quota/probe", response_model=Quota)
    def probe(body: Probe) -> Quota:
        return bricks().account.probe(body.force)

    @r.put("/pace", response_model=Quota)
    def pace(body: Pace, caller: Directed) -> Quota:
        return bricks().account.set_pace(body.mode, body.kind, caller)

    @r.get("/quota/history", response_model=QuotaHistory)
    def quota_history(period: str = "24h") -> QuotaHistory:
        return bricks().account.history(period)

    return r
