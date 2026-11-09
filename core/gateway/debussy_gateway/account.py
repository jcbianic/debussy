"""account: the Account brick over HTTP, the Claude Code account the sessions run under (`debussy.account`). Each route calls
`Debussy.account` and returns its view. The director is the caller.

GET  /account              {logged_in, method, provider, email, organization, plan, expires_at, login: the login under way | null};
                           404 when Claude Code does not answer. It starts a process: the console reads it when it opens the page
                           and after an act, never on a tick
POST /account/login {method: claudeai|console}
                           {url, method, started_at}: `claude auth login` started here, in the gateway, which waits for its code; a
                           login under way is replaced
POST /account/login/code {code}
                           the account once Claude Code has taken the code (empty: the browser of this machine finished the sign-in);
                           404 with no login under way, 422 for an empty code while one is awaited or a code refused
POST /account/logout       the account, logged out; 409 while a session runs
GET  /account/quota        {reading: {seen_at, windows: [{kind, used, resets_at, status, reset}], source: run|probe, session_name} |
                           null, fresh, probed_at, problem}: the ledger and a small file, cheap: the console may read it on a tick
POST /account/quota/probe {force}
                           a person looks: a stale quota is read again by the probe (a tiny run of Claude Code, a few seconds) at most
                           once per 30 min; `force`: now
GET  /account/quota/history?period=24h
                           {period, step, start, end, since, series: [{kind, points: [{at, used, restarted}]}]}: the quota over the
                           period (24h, 7d, 30d), as the engine's pass kept it; 422 for another period"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter
from pydantic import BaseModel

from debussy.account import Account, Login, Method, Quota, QuotaHistory
from debussy.build import Debussy


class StartLogin(BaseModel):
    method: Method = "claudeai"


class Code(BaseModel):
    code: str = ""


class Probe(BaseModel):
    force: bool = False


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(prefix="/account", tags=["account"])

    @r.get("", response_model=Account)
    def show() -> Account:
        return bricks().account.show()

    @r.post("/login", response_model=Login)
    def login(body: StartLogin) -> Login:
        return bricks().account.login(body.method)

    @r.post("/login/code", response_model=Account)
    def code(body: Code) -> Account:
        return bricks().account.code(body.code)

    @r.post("/logout", response_model=Account)
    def logout() -> Account:
        return bricks().account.logout()

    @r.get("/quota", response_model=Quota)
    def quota() -> Quota:
        return bricks().account.quota()

    @r.post("/quota/probe", response_model=Quota)
    def probe(body: Probe) -> Quota:
        return bricks().account.probe(body.force)

    @r.get("/quota/history", response_model=QuotaHistory)
    def quota_history(period: str = "24h") -> QuotaHistory:
        return bricks().account.history(period)

    return r
