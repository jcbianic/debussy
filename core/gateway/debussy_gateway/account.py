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
POST /account/mcp/{name}/login
                           {url, started_at, wants}: the login of an MCP server (`claude mcp login`), `wants` the `redirect` URL its page leads to; 404 for a name `mcp.toml` does not
                           define, 422 for a server that starts a command; declared to Claude Code in a folder of the runtime no agent works in
DELETE /account/mcp/{name}/login
                           204: the login of that server stopped (none under way: nothing); 403 from a session
POST /account/mcp/{name}/login/code {code}
                           the account; the redirect URL; 404 with no login under way, 422 for a URL
                           refused or an empty one while one is awaited
POST /account/login/code {code}
                           the account once Claude Code has taken the code (empty: the browser of this machine finished the sign-in);
                           404 with no login under way, 422 for an empty code while one is awaited or a code refused
POST /account/logout       the account, logged out; 409 while a session of that harness runs
POST /account/check        {account, ok, why, at}: the account tried by the smallest run of its CLI, which keeps nothing; a few seconds
PUT  /account/expected {email}
                           the account, the instance now expecting the account of that email ("" none); 422 for one that is not
                           an email
GET  /account/found?harness=  the account this machine already has outside the instance (Claude Code logged in, a Mistral key by its last four
                           characters only; `logged_in` false when nothing): read on demand, kept nowhere (card 463)
POST /account/adopt?harness=  use it: Claude Code's own sign-in opens (the browser concludes it; poll GET /account), Mistral's key is copied and
                           tried; 422 NOTHING_FOUND when the machine has nothing, KEY_REFUSED for a key Vibe refuses
GET  /account/providers    [{harness, name, added, last}]: the harnesses with an account, whether the instance added each (card 463), and the
                           account as Claude Code last said it, which a page is drawn on while `GET /account` asks it again (null: never asked)
PUT  /account/providers/{harness}
                           the provider added; 422 HARNESS for another; 403 from a session
DELETE /account/providers/{harness}
                           204: the provider logged out, its probe forgotten and taken off; 409 RUNNING while a session of it runs
GET  /account/quota?harness=claude|vibe
                           {reading: {seen_at, windows: [{kind, used, resets_at, status, reset, level, beyond}],
                           source: run|probe|provider, session_name, blank} | null, fresh, probed_at, problem, expected, pacing}
                           (Mistral Vibe: one `month` window, `pacing` null; `blank` billed|denied when it has none; 422 HARNESS): the ledger and a small file, cheap: the console may read it on
                           a tick (Claude Code is asked who is logged in at most once per 30 min, and only when an account is
                           expected)
POST /account/quota/probe?harness= {force}
                           a person looks (Mistral Vibe: a GET to Mistral, no run, nothing spent): a stale quota is read again by the probe (a tiny run of Claude Code, a few seconds) at most
                           once per 30 min; `force`: now
PUT  /account/pace {mode, kind}
                           the quota, with the pace now asked of it (`pacing`): mode burn|target, on the window five_hour|seven_day;
                           422 for any other value
GET  /account/quota/history?period=24h
                           {period, step, start, end, since, series: [{kind, points: [{at, used, restarted}]}]}: the quota over the
                           period (24h, 7d, 30d), as the engine's pass kept it; 422 for another period"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter, Response
from pydantic import BaseModel

from debussy.account import Account, AccountCheck, AccountProvider, KeyAccount, Login, Quota, QuotaHistory
from debussy.build import Debussy
from debussy_gateway.director import Who
from debussy_gateway.lanes import Route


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
    r = APIRouter(route_class=Route, prefix="/account", tags=["account"])

    @r.get("", response_model=Account | KeyAccount)
    def show(harness: str = "") -> Account:
        return bricks().account.show(harness)

    @r.post("/check", response_model=AccountCheck)
    def check(harness: str = "") -> AccountCheck:
        return bricks().account.check(harness)

    @r.post("/login", response_model=Login)
    def login(who: Who, harness: str = "") -> Login:
        return bricks().account.login(harness=harness, caller=who)

    @r.post("/mcp/{name}/login", response_model=Login)
    def mcp_login(name: str, who: Who) -> Login:
        return bricks().account.connect(name, who)

    @r.delete("/mcp/{name}/login", status_code=204, response_class=Response)
    def mcp_cancel(name: str, who: Who) -> None:
        bricks().account.cancel(name, who)

    @r.post("/mcp/{name}/login/code", response_model=Account | KeyAccount)
    def mcp_code(name: str, body: Code, who: Who) -> Account:
        return bricks().account.code(body.code, who, mcp=name)

    @r.post("/login/code", response_model=Account | KeyAccount)
    def code(body: Code, who: Who, harness: str = "") -> Account:
        return bricks().account.code(body.code, harness=harness, caller=who)

    @r.post("/logout", response_model=Account | KeyAccount)
    def logout(who: Who, harness: str = "") -> Account:
        return bricks().account.logout(harness=harness, caller=who)

    @r.put("/expected", response_model=Account)
    def expect(body: Expect, who: Who) -> Account:
        return bricks().account.expect(body.email, caller=who)

    @r.get("/found", response_model=Account | KeyAccount)
    def found(harness: str = "") -> Account | KeyAccount:
        return bricks().account.found(harness)

    @r.post("/adopt", response_model=Account | KeyAccount)
    def adopt(who: Who, harness: str = "") -> Account | KeyAccount:
        return bricks().account.adopt(who, harness)

    @r.get("/providers", response_model=list[AccountProvider])
    def providers() -> list[AccountProvider]:
        return bricks().account.providers()

    @r.put("/providers/{harness}", response_model=AccountProvider)
    def add_provider(harness: str, who: Who) -> AccountProvider:
        return bricks().account.add(harness, who)

    @r.delete("/providers/{harness}", status_code=204, response_class=Response)
    def remove_provider(harness: str, who: Who) -> None:
        bricks().account.remove(harness, who)

    @r.get("/quota", response_model=Quota)
    def quota(harness: str = "") -> Quota:
        return bricks().account.quota(harness)

    @r.post("/quota/probe", response_model=Quota)
    def probe(body: Probe, harness: str = "") -> Quota:
        return bricks().account.probe(body.force, harness)

    @r.put("/pace", response_model=Quota)
    def pace(body: Pace, who: Who) -> Quota:
        return bricks().account.set_pace(body.mode, body.kind, caller=who)

    @r.get("/quota/history", response_model=QuotaHistory)
    def quota_history(period: str = "24h") -> QuotaHistory:
        return bricks().account.history(period)

    return r
