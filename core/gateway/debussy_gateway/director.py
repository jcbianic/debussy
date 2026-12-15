"""director: the Directors' door over HTTP (ADR 0027, 0107, `kernel.director`). The gateway answers a Director alone: the console's
browser presents a **badge**, a cookie set here when the door is opened, which carries a login, a generation and an end signed with the
key (so the gateway, not the browser, holds when it ends, and a reset or a revocation closes it at once), and which the console relays
with every request it makes to the gateway. The cookie is named after the key as it is at each request. The key opens no session: while
no login exists it founds the first one, which renews it (card 413).

GET  /director         {director, login, asks, instance, language}: whether the request presents a badge (the console asks before it draws a
                       page) and as which login ("" when none), what the door shows ("found" while no login exists and the hub is not
                       exposed, else "login"), and the instance's id and language, read at each ask in the instance held (a reload
                       applies the language) and told to anyone: the id is no secret, and the console needs both before the door to name
                       the reader's cookie and draw the page (ADR 0082). No instance held: "" and "fr"
POST /director {login, password}
                       the door opened by a login (typed on the console's /login): the cookie is set (204); wrong, 401, after a pause
                       (`PAUSE`); the key is no body of it (422)
POST /director/found {key, login, name, password}
                       the first login founded (the link `debussy start` prints carries the key): the badge's cookie is set, named by the
                       renewed key (204). Once a login exists, or on an exposed hub: 409 EXISTS, the key not even compared; a wrong key,
                       401 WRONG_KEY after the pause; a login, a name or a password that will not do: 422 LOGIN, NAME, PASSWORD
POST /director/welcome {secret, password}
                       the password set from an invitation (the link `debussy director invite` prints), which is spent: the badge's
                       cookie is set (204); an invitation spent or over, 401; a password under 12 characters, 422

GET  /director/logins  {logins: [{login, name, state}], manages, you}: the logins and their state (invited, active, revoked), the same as
                       `debussy director list`; `manages` is the console's fact that the browser is at the hub's machine (the header
                       `x-debussy-at-hub: 1`, set by the console on every request it relays and overwritten when a browser sends it;
                       without it, no), false too without directors; `you` the login of the badge (card 449)
POST /director/logins/{login}/invite {name}
                       {login, secret}: an invitation, from the hub's machine alone (else 409 NOT_AT_HUB): a new login, or an invited one
                       whose link is made again. An active login is refused (409 ACTIVE: its password is reset at the terminal), a revoked
                       one too (409 REVOKED), a login or a name that will not do 422. The console composes the link from the secret (card 449)
POST /director/logins/{login}/revoke
                       the logins as GET gives them, the login revoked: its badges are refused at the next request. From the hub's machine
                       alone (else 409 NOT_AT_HUB); the last active login is refused (409 LAST_LOGIN: it is reset instead), an unknown one 404
GET  /director/persona {name, has_avatar}: how the badge's Director is shown in a conversation: their name, else « Directeur », and
                       whether they have an image
GET  /director/avatar  their image (404 while there is none); PUT: the image as the body, its content type given (PNG, JPEG or
                       WebP, 512 KB at most: 422 otherwise); DELETE: removed. Behind the door, as every route but the four above

`caller` is who the door says is asking: the request's `state.caller`, `director(login)` for a badge, the anonymous Director
for a gateway with no directors. Each route is handed it (`Who`): the gateway names no Director of
its own (`test_the_gateway_names_no_anonymous_director`), and every verb it calls that takes a caller is given this one
(`test_the_gateway_passes_its_caller_to_every_verb_that_takes_one`).

Wrong tries are serialized: one login's tries go one after another, each followed by its `PAUSE` held inside its lock (one lock per
known login, one shared by every unknown one, so invented names grow nothing), and at most `SCRYPTS` password checks run at once (each
costs 32 MiB): so the pause holds against tries made in parallel, on a network (ADR 0107).

`opens` is the door `app.py` puts before every route: /health and these four answer anyone, the others whoever presents a badge. It
is a boundary against a machine of the network that holds no secret, and against nothing else: the key is a file of the Directors'
user, which a session of the hub runs as, and signs a badge for any login (ADR 0018 D3, ADR 0107)."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
from collections.abc import Callable
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from debussy.kernel.caller import DIRECTOR, Caller, director
from debussy.kernel.director import Directors
from debussy.kernel.errors import DomainError, not_found
from debussy.kernel.errors import refused as refusal
from debussy.kernel.instance import Instance, Language
from debussy.kernel.views import View
from debussy_gateway.lanes import Route

OPEN = (
    "/health",
    "/director",
    "/director/welcome",
    "/director/found",
    "/cli",
)  # what answers without a badge: whether the gateway is up, where one is given, and the CLI of a run, which keeps its own door (a run token)
OPEN_UNDER = "/runners/"  # what is under it answers a runner's token, or a Director's login at its `join` (runners.py); `GET /runners` is the Director's
AGE = 24 * 3600  # a badge lasts a day: then the Director opens the door again
PAUSE = 1.0  # after a wrong try, so that passwords are not tried by the thousand
SCRYPTS = 2  # password checks at once, at most: each takes 32 MiB
UNAUTHENTICATED = "la passerelle ne répond qu'au Directeur"
WRONG_KEY = "cette clé n'est pas celle du Directeur"
WRONG_LOGIN = "login ou mot de passe incorrect"
ANONYMOUS = "Directeur"  # how a Director is named when the gateway has no directors (the tests that speak to it)


class Director(BaseModel):
    director: bool
    login: str  # who the badge opens for; "" while none does
    asks: Literal["found", "login"]  # what the door shows: the first login to found (the key proves it), or the login to give
    instance: str  # the instance's id ("" when none is held): the console names the reader's language cookie after it
    language: Language  # the instance's language, for a browser with no cookie


IMAGE_BODY = {"requestBody": {"required": True, "content": {"image/*": {"schema": {"type": "string", "format": "binary"}}}}}


class Persona(View):
    name: str
    has_avatar: bool


class LoginLine(View):
    login: str
    name: str
    state: Literal["invited", "active", "revoked"]  # the same words `debussy director list` prints
    last: bool  # the only active login, which is never revoked (`LAST_LOGIN`): the domain says it, the console shows it


class Logins(View):
    logins: list[LoginLine]
    manages: bool  # whether the browser is at the hub's machine: the console's fact (`at_hub`), the only place logins are managed from
    you: str  # the login of the badge


class Invited(BaseModel):
    login: str
    secret: str  # the invitation's secret: the console composes `location.origin + "/welcome#" + secret`


class Invitation(BaseModel):
    name: str = ""  # the display name (the login shows when empty)


class Opening(BaseModel):
    """What opens the door: a login and its password."""

    login: str
    password: str


class Founding(BaseModel):
    """The first login: the key proves it, then a login, its display name (the login shows when empty) and its password."""

    key: str
    login: str
    name: str = ""
    password: str


class Welcome(BaseModel):
    """The invitation's secret and the password the Director chooses."""

    secret: str
    password: str


class Tries:
    """The wrong tries of the door, held back: a lock for each known login and one for all the others, and the bound on password checks."""

    def __init__(self, directors: Directors) -> None:
        self._directors = directors
        self._locks: dict[str, asyncio.Lock] = {}
        self._unknown = asyncio.Lock()
        self._checks = asyncio.Semaphore(SCRYPTS)

    def lock(self, login: str) -> asyncio.Lock:
        """The lock whose holder tries `login`: its own if the login is known, else the one every unknown login shares."""
        if not any(x.login == login for x in self._directors.logins()):
            return self._unknown
        return self._locks.setdefault(login, asyncio.Lock())

    async def check[T](self, check: Callable[..., T], *args: str) -> T:
        """A password check (scrypt), in a thread, with at most `SCRYPTS` of them under way."""
        async with self._checks:
            return await asyncio.to_thread(check, *args)


def cookie(key: str) -> str:
    """The cookie's name, drawn from the key: two instances on one machine keep theirs apart (a browser does not tell ports apart)."""
    return "debussy-" + hashlib.sha256(key.encode()).hexdigest()[:12]


def same(given: str, key: str) -> bool:
    return hmac.compare_digest(given.encode(), key.encode())


AT_HUB = "x-debussy-at-hub"  # the console sets it on every request it relays: `1` when the browser is at the hub's machine, else `0`


def at_hub(request: Request) -> bool:
    """Whether the console says the browser is at the hub's machine. Without the header: no (refused by default)."""
    return request.headers.get(AT_HUB) == "1"


def _who(request: Request, directors: Directors) -> str | None:
    """The login a badge opens for; None for none. The cookie is named by the key as it is now (founding renews it), and the badge is
    checked against that same key: the key read once, the logins once."""
    key = directors.key()
    return directors.reads(request.cookies.get(cookie(key)), key)


def opens(request: Request, directors: Directors | None) -> bool:
    """The door: whether the request may go on, whoever presents a badge not yet over (no directors, the tests that speak to the gateway:
    everyone does). It also says who is asking (`request.state.caller`), read once, by the badge, and whether it knows them
    (`request.state.known`: a badge, or no directors), which an open route answered without a badge is not."""
    login = _who(request, directors) if directors else None
    request.state.caller = director(login) if login else DIRECTOR  # the anonymous Director: no directors at all
    request.state.known = directors is None or login is not None
    path = request.url.path
    return path in OPEN or path.startswith(OPEN_UNDER) or directors is None or login is not None


async def caller(request: Request) -> Caller:  # a coroutine: FastAPI would hop to a thread for a plain def, to read an attribute
    """The Director the door let in, for a route to act as (`Who`)."""
    called: Caller | None = getattr(request.state, "caller", None)
    if called is None:  # the door always runs first: a route reached without it has no one to act as
        raise RuntimeError("the door did not say who asks")
    return called


Who = Annotated[Caller, Depends(caller)]


def refused(code: str, why: str) -> JSONResponse:
    return JSONResponse({"detail": why, "code": code}, status_code=401)


def router(directors: Directors | None, held: Callable[[], Instance | None] = lambda: None) -> APIRouter:
    """The door's routes. No directors (the tests that speak to the gateway): it is open, and asks for the key. `held`: the instance
    the bricks hold, asked at each `GET /director`."""
    r = APIRouter(route_class=Route, tags=["director"])
    tries = Tries(directors) if directors else None

    def cookied(badge: str) -> Response:
        assert directors is not None
        done = Response(status_code=204)
        done.set_cookie(cookie(directors.key()), badge, max_age=AGE, httponly=True, samesite="lax")
        return done

    @r.get("/director", response_model=Director)
    def director(request: Request) -> Director:
        i, login = held(), _who(request, directors) if directors else None
        return Director(
            director=directors is None or login is not None,
            login=login or "",
            asks=directors.asks() if directors else "login",
            instance=i.id if i else "",
            language=i.language if i else "fr",
        )

    @r.post("/director", status_code=204, response_class=Response, responses={401: {}})
    async def open_door(body: Opening) -> Response:
        if directors is None:
            return Response(status_code=204)
        assert tries
        async with tries.lock(body.login):  # a wrong try's pause is held in it: the next try of this login waits it out
            try:
                badge = await tries.check(directors.opens, body.login, body.password)
            except DomainError as e:  # a right password, too short to open: it says to reset
                await asyncio.sleep(PAUSE)
                return refused(e.code, e.why)
            if badge is None:
                await asyncio.sleep(PAUSE)
                return refused("WRONG_LOGIN", WRONG_LOGIN)
        return cookied(badge)

    @r.post("/director/found", status_code=204, response_class=Response, responses={401: {}, 409: {}, 422: {}})
    async def found(body: Founding) -> Response:
        if directors is None:
            raise refusal("NO_DIRECTORS", "cette passerelle n'a pas de login de Directeur")
        if directors.asks() != "found":  # before the key is compared: it is no oracle
            raise refusal("EXISTS", "un login existe déjà, ou ce hub écoute hors de la boucle locale : la clé ne fonde rien")
        if not same(body.key, directors.key()):
            await asyncio.sleep(PAUSE)
            if await asyncio.to_thread(directors.asks, settled=True) != "found":  # a founding that was another's renewed the key meanwhile
                raise refusal("EXISTS", "un login existe déjà, ou ce hub écoute hors de la boucle locale : la clé ne fonde rien")
            return refused("WRONG_KEY", WRONG_KEY)
        assert tries
        badge = await tries.check(directors.found, body.login, body.name, body.password)
        return cookied(badge)  # named by the new key

    @r.post("/director/welcome", status_code=204, response_class=Response, responses={401: {}})
    async def welcome(body: Welcome) -> Response:
        if directors is None:
            raise refusal("NO_DIRECTORS", "cette passerelle n'a pas de login de Directeur")
        try:
            assert tries
            badge = await tries.check(directors.welcome, body.secret, body.password)
        except DomainError as e:
            if e.code != "INVITATION":
                raise
            await asyncio.sleep(PAUSE)
            return refused(e.code, e.why)
        return cookied(badge)

    def login_of(request: Request) -> str:
        """The login the request's badge opens for: refused while there is none (no login yet, or no directors at all)."""
        if directors is None:
            raise refusal("NO_DIRECTORS", "cette passerelle n'a pas de login de Directeur")
        if not (login := _who(request, directors)):
            raise refusal("NO_LOGIN", "aucun login n'est connecté : ouvrez la porte de la console")  # the door lets only a badge in
        return login

    @r.get("/director/persona", response_model=Persona)
    def persona(request: Request) -> Persona:
        login = _who(request, directors) if directors else None
        shown = next((x for x in directors.logins() if x.login == login), None) if directors and login else None
        return Persona(name=shown.name if shown else ANONYMOUS, has_avatar=bool(shown and shown.has_avatar))

    @r.get("/director/avatar", response_class=Response, responses={200: {"content": {"image/*": {}}}})
    def avatar(request: Request) -> Response:
        login = _who(request, directors) if directors else None
        image = directors.avatar(login) if directors and login else None
        if image is None:
            raise not_found("AVATAR", "le Directeur n'a pas d'image")
        return Response(image[0], media_type=image[1], headers={"cache-control": "no-cache", "x-content-type-options": "nosniff"})

    @r.put("/director/avatar", response_model=Persona, openapi_extra=IMAGE_BODY)
    async def set_avatar(request: Request) -> Persona:
        login = login_of(request)
        assert directors
        directors.set_avatar(login, await request.body(), request.headers.get("content-type", ""))
        return persona(request)

    @r.delete("/director/avatar", response_model=Persona)
    def clear_avatar(request: Request) -> Persona:
        login = login_of(request)
        assert directors
        directors.clear_avatar(login)
        return persona(request)

    @r.get("/director/logins", response_model=Logins)
    def logins(request: Request) -> Logins:
        """The logins and their state, as `debussy director list` gives them, whoever the badge: the console reads them to draw the region."""
        you = _who(request, directors) if directors else None
        lines = [LoginLine.model_validate(x) for x in directors.logins()] if directors else []
        return Logins(logins=lines, manages=bool(directors) and at_hub(request), you=you or "")

    @r.post("/director/logins/{login}/invite", response_model=Invited, responses={409: {}, 422: {}})
    def invite(login: str, body: Invitation, request: Request) -> Invited:
        """An invitation from the hub's machine alone. The console never resets an active login (`reset=False`): that stays at the terminal."""
        if not directors or not at_hub(request):
            raise refusal("NOT_AT_HUB", "les logins se gèrent depuis le poste du siège")
        return Invited(login=login, secret=directors.invite(login, body.name, reset=False))

    @r.post("/director/logins/{login}/revoke", response_model=Logins, responses={404: {}, 409: {}})
    def revoke(login: str, request: Request) -> Logins:
        """A revocation from the hub's machine alone; the last active login is refused (409 LAST_LOGIN), here as at the terminal."""
        if not directors or not at_hub(request):
            raise refusal("NOT_AT_HUB", "les logins se gèrent depuis le poste du siège")
        directors.revoke(login)
        return logins(request)

    return r
