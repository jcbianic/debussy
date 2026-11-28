"""director: the Director's credentials over HTTP (ADR 0027, `kernel.director`). The gateway answers the Director alone: the console's
browser presents a session of a day, a cookie set here when the door is opened, which carries its end signed with the key (so the
gateway, not the browser, holds when it ends), and which the console relays with every request it makes to the gateway.

GET  /director         {director, asks, instance, language}: whether the request presents a session (the console asks before it draws a page),
                       what opens the door (the Director's login once it is set, else the key), and the instance's id and language, read at
                       each ask in the instance held (a reload applies the language) and told to anyone: the id is no secret, and the console
                       needs both before the door to name the reader's cookie and draw the page (ADR 0082). No instance held: "" and "fr"
POST /director {login, password} | {key}
                       the door opened: by the login once it is set (typed on the console's /login), else by the key (the link
                       `debussy start` prints): a session's cookie is set (204); wrong, 401, after a pause (`PAUSE`). The cookie
                       is `<end>.<login>.<signature of end.login>`: the login names who signs (empty when the key opened the door,
                       the anonymous Director), and `Who` hands it to every route that acts, as the caller (ADR 0102)

GET  /director/persona {login, name, has_avatar}: how the Director is shown in a conversation: their login and its name, else "" and
                       « Directeur », and whether they have an image
GET  /director/avatar  their image (404 while there is none); PUT: the image as the body, its content type given (PNG, JPEG or
                       WebP, 512 KB at most: 422 otherwise); DELETE: removed. Behind the door, as every route but the two above

`opens` is the door `app.py` puts before every route: /health and these two answer anyone, the others whoever presents a session.
It makes it harder for a session to speak to the gateway as the Director, never impossible: the key is a file of the Director's
user, which a session runs as (ADR 0018 D3 holds: no boundary)."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import time
from collections.abc import Callable
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from debussy.kernel.caller import DIRECTOR, Caller, director
from debussy.kernel.director import Credentials
from debussy.kernel.errors import not_found
from debussy.kernel.errors import refused as refusal
from debussy.kernel.instance import Instance, Language
from debussy.kernel.views import View

OPEN = (
    "/health",
    "/director",
    "/cli",
)  # what answers without the key: whether the gateway is up, where the key is given, and the CLI of a run, which keeps its own door (a run token)
AGE = 24 * 3600  # a session lasts a day: then the Director opens the door again
PAUSE = 1.0  # after a wrong try, so that passwords are not tried by the thousand
UNAUTHENTICATED = "la passerelle ne répond qu'au Directeur"
WRONG_KEY = "cette clé n'est pas celle du Directeur"
WRONG_LOGIN = "identifiant ou mot de passe incorrect"
ANONYMOUS = "Directeur"  # how the Director is named while they have set no login


class Director(BaseModel):
    director: bool
    asks: Literal["key", "login"]
    instance: str  # the instance's id ("" when none is held): the console names the reader's language cookie after it
    language: Language  # the instance's language, for a browser with no cookie


IMAGE_BODY = {"requestBody": {"required": True, "content": {"image/*": {"schema": {"type": "string", "format": "binary"}}}}}


class Persona(View):
    login: str  # "" while the Director has set none
    name: str
    has_avatar: bool


class Opening(BaseModel):
    """What opens the door: the login's identifier and password once it is set, else the key."""

    login: str = ""
    password: str = ""
    key: str = ""


def cookie(key: str) -> str:
    """The cookie's name, drawn from the key: two instances on one machine keep theirs apart (a browser does not tell ports apart)."""
    return "debussy-" + hashlib.sha256(key.encode()).hexdigest()[:12]


def same(given: str, key: str) -> bool:
    return hmac.compare_digest(given.encode(), key.encode())


def session(key: str, now: float, login: str = "") -> str:
    """A session given at `now` to `login` ("" for the key's, the anonymous Director): its end, the login and both signed with the key
    (`<end>.<login>.<signature>`), which no one changes without it."""
    end = str(int(now) + AGE)
    return f"{end}.{login}.{_signed(key, f'{end}.{login}')}"


def _signed(key: str, signed: str) -> str:
    return hmac.new(key.encode(), signed.encode(), hashlib.sha256).hexdigest()


def _session(request: Request, key: str) -> str | None:
    """The login the request's session names ("" for the anonymous Director), or None when it carries no session the key signed that is
    not over. A cookie from before the signed login (`<end>.<signature>`) is none."""
    end, _, rest = request.cookies.get(cookie(key), "").partition(".")
    login, _, signature = rest.partition(".")
    if end.isdigit() and int(end) > time.time() and same(signature, _signed(key, f"{end}.{login}")):
        return login
    return None


def presents(request: Request, key: str | None) -> bool:
    """Whether the request carries a session the key signed, not yet over. No key asked (`None`: the tests that speak to the gateway),
    everyone does."""
    return key is None or _session(request, key) is not None


def director_of(request: Request, key: str | None) -> Caller:
    """The Director the request's session names: `director(login)`, or the anonymous Director for a door the key opened, one that is no
    session (`/health`, `/director`) or a gateway with no key to ask (the tests)."""
    login = _session(request, key) if key is not None else None
    return director(login) if login else DIRECTOR


def caller(request: Request) -> Caller:
    """The caller of a route, read where the door put it (`app.py`): the Director that opened the session."""
    return request.state.caller  # type: ignore[no-any-return]


Who = Annotated[Caller, Depends(caller)]  # a route that acts takes it and hands it to the verb: never `DIRECTOR` (ADR 0102)


def opens(request: Request, key: str | None) -> bool:
    return request.url.path in OPEN or presents(request, key)


def refused(code: str, why: str) -> JSONResponse:
    return JSONResponse({"detail": why, "code": code}, status_code=401)


def router(credentials: Credentials | None, held: Callable[[], Instance | None] = lambda: None) -> APIRouter:
    """The door's routes. No credentials (the tests that speak to the gateway): it is open, and asks for the key. `held`: the instance the
    bricks hold, asked at each `GET /director`."""
    r = APIRouter(tags=["director"])
    key = credentials.key() if credentials else None

    @r.get("/director", response_model=Director)
    def director(request: Request) -> Director:
        i = held()
        return Director(
            director=presents(request, key),
            asks="login" if credentials and credentials.login() else "key",
            instance=i.id if i else "",
            language=i.language if i else "fr",
        )

    @r.post("/director", status_code=204, response_class=Response, responses={401: {}})
    async def open_door(body: Opening) -> Response:
        if credentials is None or key is None:
            return Response(status_code=204)
        login = credentials.login()
        right = await asyncio.to_thread(login.opens, body.login, body.password) if login else same(body.key, key)
        if not right:
            await asyncio.sleep(PAUSE)
            return refused("WRONG_LOGIN", WRONG_LOGIN) if login else refused("WRONG_KEY", WRONG_KEY)
        done = Response(status_code=204)
        done.set_cookie(cookie(key), session(key, time.time(), login.login if login else ""), max_age=AGE, httponly=True, samesite="lax")
        return done

    def kept() -> Credentials:
        if credentials is None:
            raise refusal("NO_CREDENTIALS", "cette passerelle n'a pas d'identifiants du Directeur")
        return credentials

    @r.get("/director/persona", response_model=Persona)
    def persona() -> Persona:
        login = credentials.login() if credentials else None
        return Persona(
            login=login.login if login else "",
            name=login.name if login else ANONYMOUS,
            has_avatar=bool(credentials and credentials.avatar()),
        )

    @r.get("/director/avatar", response_class=Response, responses={200: {"content": {"image/*": {}}}})
    def avatar() -> Response:
        image = credentials.avatar() if credentials else None
        if image is None:
            raise not_found("AVATAR", "le Directeur n'a pas d'image")
        return Response(image[0], media_type=image[1], headers={"cache-control": "no-cache", "x-content-type-options": "nosniff"})

    @r.put("/director/avatar", response_model=Persona, openapi_extra=IMAGE_BODY)
    async def set_avatar(request: Request) -> Persona:
        kept().set_avatar(await request.body(), request.headers.get("content-type", ""))
        return persona()

    @r.delete("/director/avatar", response_model=Persona)
    def clear_avatar() -> Persona:
        kept().clear_avatar()
        return persona()

    return r
