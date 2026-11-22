"""account: the Account brick over HTTP, the Claude Code account the sessions run under (`debussy.account`). Each route calls
`Debussy.account` and returns its view. The director is the caller.

GET  /account              {logged_in, method, provider, email, organization, plan, expires_at, login: the login under way | null,
                           expected: {email, seen, seen_at, differs}: the account the instance expects, against this one};
                           404 when Claude Code does not answer. It starts a process: the console reads it when it opens the page
                           and after an act, never on a tick
POST /account/login        {url, started_at}: `claude auth login` started here, in the gateway, which waits for its code; a login
                           under way is replaced
POST /account/login/code {code}
                           the account once Claude Code has taken the code (empty: the browser of this machine finished the sign-in);
                           404 with no login under way, 422 for an empty code while one is awaited or a code refused
POST /account/logout       the account, logged out; 409 while a session runs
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

from debussy.account import Account, Login, Quota, QuotaHistory
from debussy.build import Debussy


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

    @r.get("", response_model=Account)
    def show() -> Account:
        return bricks().account.show()

    @r.post("/login", response_model=Login)
    def login() -> Login:
        return bricks().account.login()

    @r.post("/login/code", response_model=Account)
    def code(body: Code) -> Account:
        return bricks().account.code(body.code)

    @r.post("/logout", response_model=Account)
    def logout() -> Account:
        return bricks().account.logout()

    @r.put("/expected", response_model=Account)
    def expect(body: Expect) -> Account:
        return bricks().account.expect(body.email)

    @r.get("/quota", response_model=Quota)
    def quota() -> Quota:
        return bricks().account.quota()

    @r.post("/quota/probe", response_model=Quota)
    def probe(body: Probe) -> Quota:
        return bricks().account.probe(body.force)

    @r.put("/pace", response_model=Quota)
    def pace(body: Pace) -> Quota:
        return bricks().account.set_pace(body.mode, body.kind)

    @r.get("/quota/history", response_model=QuotaHistory)
    def quota_history(period: str = "24h") -> QuotaHistory:
        return bricks().account.history(period)

    return r
